"""
Runs ON KAGGLE (free GPU T4 x2, 16 GB each, no native bf16, 29 GB RAM).
3-WAY SAMPLE TEST for Marius / Erased: the SAME 4 real shots (from script 17fc73b3) on
  1. LTX-Video 2B 0.9.8 distilled  (the model Zia rejected: baseline)
  2. Wan 2.2 TI2V-5B               (Apache 2.0)
  3. HunyuanVideo 1.5 480p         (CFG-distilled, 8.3B)
Each model runs in its OWN subprocess (a crash or out-of-memory in one cannot kill the others) and
tries its variants in order (e.g. fp16 then bf16, or full precision then 4-bit) until one gives a valid clip.
Output: /kaggle/working/clips/<model>__<shot>.mp4 and /kaggle/working/report.json
Nothing here touches Marius data, Supabase or Backblaze.
"""
import os
import sys
import json
import time
import shutil
import subprocess
import collections

OUT = "/kaggle/working"
CLIPS = os.path.join(OUT, "clips")
HF = "/tmp/hf_cache"
os.makedirs(CLIPS, exist_ok=True)

TOTAL_BUDGET_MIN = 285  # stop starting new work after this (GitHub job limit is 6 h)
FPS = 24
FRAMES = 97  # 4 s at 24 fps, 4k+1 as every model needs
SEED = 1234
TAIL = "documentary film look, muted natural colors, realistic, sharp focus"

SHOTS = [
    ("s1_ministry",
     "Wide establishing shot of the austere concrete facade of the Ministry for State Security in East Berlin, "
     "1974, under a heavy overcast sky, slow camera pan to the left, cold gray light, " + TAIL),
    ("s2_greta_table",
     "Greta Muller, a 38-year-old woman with her hair pinned in a practical bun, wearing a gray wool cardigan, "
     "sits at a wooden sorting table in a dim basement room, holding a fine camel-hair brush motionless over a "
     "strip of paper, subtle natural movement, East Berlin 1974, static camera, " + TAIL),
    ("s3_brush_drop",
     "Close-up of a woman's hand holding a thin camel-hair brush above a wooden desk, a single clear drop of "
     "starch paste trembles at the tip of the brush and then falls straight down onto the desk, 1970s, "
     "shallow depth of field, static camera, " + TAIL),
    ("s4_streetcar",
     "An aging streetcar clanks along a wide street past rows of massive concrete housing blocks in East Berlin, "
     "1974, heavy smog-filled sky, its front window glowing yellow, evening fog, camera tracking alongside, " + TAIL),
]

NEG = ("blurry, distorted, deformed face, extra fingers, morphing, melting, text, watermark, subtitles, "
       "modern objects, low quality, static image")

MODELS = {
    "ltx": {"w": 704, "h": 480, "steps": 8, "budget_min": 45, "variants": ["bf16"],
            "extra": {"guidance_scale": 1.0, "decode_timestep": 0.05, "decode_noise_scale": 0.025}},
    "wan": {"w": 832, "h": 480, "steps": 30, "budget_min": 120, "variants": ["fp16", "bf16"],
            "extra": {"guidance_scale": 5.0, "negative_prompt": NEG}},
    "hunyuan": {"w": 848, "h": 480, "steps": 30, "budget_min": 150, "variants": ["fp16", "nf4"], "extra": {}},
}
ORDER = ["ltx", "wan", "hunyuan"]

WORKER = r'''
import os, sys, gc, json, time, inspect, traceback
cfg = json.load(open("/kaggle/working/config.json"))
model, variant = sys.argv[1], sys.argv[2]
M = cfg["models"][model]
OUT, CLIPS = cfg["out"], cfg["clips"]
import numpy as np
import torch
from diffusers.utils import export_to_video

rep = {"model": model, "variant": variant, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "clips": [], "ok": False,
       "settings": {"width": M["w"], "height": M["h"], "steps": M["steps"], "frames": cfg["frames"], "fps": cfg["fps"]}}
REPORT = os.path.join(OUT, "worker_%s_%s.json" % (model, variant))

def save():
    json.dump(rep, open(REPORT, "w"), indent=2)

def valid(frames):
    try:
        a = np.asarray(frames[len(frames) // 2], dtype=np.float32)
        return bool(np.isfinite(a).all() and a.std() > (3.0 if a.max() > 1.5 else 0.012))
    except Exception:
        return False

DT = torch.bfloat16 if variant == "bf16" else torch.float16

def load_ltx():
    from diffusers import LTXPipeline, LTXVideoTransformer3DModel, AutoencoderKLLTXVideo
    ckpt = "https://huggingface.co/Lightricks/LTX-Video/ltxv-2b-0.9.8-distilled.safetensors"
    tr = LTXVideoTransformer3DModel.from_single_file(ckpt, torch_dtype=DT)
    vae = AutoencoderKLLTXVideo.from_single_file(ckpt, torch_dtype=DT)
    p = LTXPipeline.from_pretrained("Lightricks/LTX-Video", transformer=tr, vae=vae, torch_dtype=DT)
    try:
        p.vae.enable_tiling()
    except Exception:
        pass
    p.enable_sequential_cpu_offload()
    return p

def load_wan():
    from diffusers import WanPipeline, AutoencoderKLWan
    rid = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
    vae = AutoencoderKLWan.from_pretrained(rid, subfolder="vae", torch_dtype=torch.float32)
    p = WanPipeline.from_pretrained(rid, vae=vae, torch_dtype=DT)
    p.enable_model_cpu_offload()
    return p

def load_hunyuan():
    from diffusers import HunyuanVideo15Pipeline
    rid = "hunyuanvideo-community/HunyuanVideo-1.5-Diffusers-480p_t2v_distilled"
    kw = {"torch_dtype": DT}
    if variant == "nf4":
        from diffusers.quantizers import PipelineQuantizationConfig
        kw["quantization_config"] = PipelineQuantizationConfig(
            quant_backend="bitsandbytes_4bit",
            quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4", "bnb_4bit_compute_dtype": torch.float16},
            components_to_quantize=["transformer", "text_encoder"])
    p = HunyuanVideo15Pipeline.from_pretrained(rid, **kw)
    p.vae.enable_tiling()
    p.enable_model_cpu_offload()
    return p

def gen(pipe, prompt, seed):
    kw = dict(prompt=prompt, height=M["h"], width=M["w"], num_frames=cfg["frames"],
              num_inference_steps=M["steps"], generator=torch.Generator().manual_seed(seed))
    kw.update(M.get("extra", {}))
    allowed = set(inspect.signature(pipe.__call__).parameters)
    dropped = [k for k in kw if k not in allowed]
    kw = {k: v for k, v in kw.items() if k in allowed}
    return pipe(**kw).frames[0], dropped

t0 = time.time()
try:
    pipe = {"ltx": load_ltx, "wan": load_wan, "hunyuan": load_hunyuan}[model]()
    rep["load_seconds"] = round(time.time() - t0, 1)
except BaseException as e:
    rep["error"] = "load failed: " + (type(e).__name__ + ": " + str(e))[:600]
    rep["trace"] = traceback.format_exc()[-1200:]
    save()
    sys.exit(0)
save()

start = time.time()
for i, (sid, prompt) in enumerate(cfg["shots"]):
    if i > 0 and (time.time() - start) / 60.0 > M["budget_min"]:
        rep["clips"].append({"shot": sid, "skipped": "model time budget used up"})
        continue
    rec = {"shot": sid}
    torch.cuda.reset_peak_memory_stats()
    t = time.time()
    try:
        frames, dropped = gen(pipe, prompt, cfg["seed"] + i)
        rec["generate_seconds"] = round(time.time() - t, 1)
        rec["dropped_args"] = dropped
        rec["peak_vram_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 2)
        rec["valid_picture"] = valid(frames)
        path = os.path.join(CLIPS, "%s__%s.mp4" % (model, sid))
        export_to_video(frames, path, fps=cfg["fps"])
        rec["file"] = os.path.basename(path)
        rec["frames"] = len(frames)
        if rec["valid_picture"]:
            rep["ok"] = True
    except BaseException as e:
        rec["error"] = (type(e).__name__ + ": " + str(e))[:600]
        rec["trace"] = traceback.format_exc()[-1000:]
    rep["clips"].append(rec)
    save()
    print(json.dumps(rec), flush=True)
    gc.collect()
    torch.cuda.empty_cache()
    if i == 0 and not rep["ok"]:
        rep["error"] = rep.get("error") or "first clip failed or was black/NaN"
        break
rep["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
save()
'''

REPORT = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "test": "marius-3way-ltx-wan-hunyuan", "workers": []}
T0 = time.time()


def save():
    with open(os.path.join(OUT, "report.json"), "w") as f:
        json.dump(REPORT, f, indent=2)


def run(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


REPORT["gpu"] = run("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader").stdout.strip()
REPORT["ram_gb"] = run("free -g | awk '/Mem:/ {print $2}'").stdout.strip()
r = run("pip install -q -U diffusers transformers accelerate ftfy imageio imageio-ffmpeg sentencepiece "
        "protobuf pillow bitsandbytes")
REPORT["pip_returncode"] = r.returncode
run("pip uninstall -y torchao")
REPORT["versions"] = run("pip list 2>/dev/null | grep -iE '^(torch|diffusers|transformers|accelerate|bitsandbytes) '").stdout.strip()
save()

with open(os.path.join(OUT, "config.json"), "w") as f:
    json.dump({"out": OUT, "clips": CLIPS, "fps": FPS, "frames": FRAMES, "seed": SEED,
               "shots": SHOTS, "models": MODELS}, f)
with open(os.path.join(OUT, "worker.py"), "w") as f:
    f.write(WORKER)


def run_worker(model, variant, limit_s):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="0", HF_HOME=HF, PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True",
               TOKENIZERS_PARALLELISM="false")
    p = subprocess.Popen([sys.executable, os.path.join(OUT, "worker.py"), model, variant], env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    tail = collections.deque(maxlen=40)
    start = time.time()
    killed = False
    for line in p.stdout:
        line = line.rstrip()
        tail.append(line[-400:])
        print("[%s/%s] %s" % (model, variant, line), flush=True)
        if time.time() - start > limit_s:
            p.kill()
            killed = True
            break
    p.wait()
    return p.returncode, killed, list(tail)


for model in ORDER:
    for variant in MODELS[model]["variants"]:
        left_s = TOTAL_BUDGET_MIN * 60 - (time.time() - T0)
        if left_s < 600:
            REPORT["workers"].append({"model": model, "variant": variant, "skipped": "total time budget used up"})
            save()
            continue
        limit = min(left_s, (MODELS[model]["budget_min"] + 40) * 60)
        t = time.time()
        code, killed, tail = run_worker(model, variant, limit)
        wr = {}
        wp = os.path.join(OUT, "worker_%s_%s.json" % (model, variant))
        if os.path.exists(wp):
            wr = json.load(open(wp))
        wr.update({"returncode": code, "killed_by_timeout": killed, "wall_seconds": round(time.time() - t, 1)})
        if not wr.get("ok"):
            wr["log_tail"] = tail[-15:]
        REPORT["workers"].append(wr)
        save()
        if wr.get("ok"):
            break  # this model works with this variant, no need to try the next
    shutil.rmtree(HF, ignore_errors=True)

rows = []
for w in REPORT["workers"]:
    for c in w.get("clips", []):
        rows.append({"model": w.get("model"), "variant": w.get("variant"), "shot": c.get("shot"),
                     "seconds": c.get("generate_seconds"), "vram_gb": c.get("peak_vram_gb"),
                     "valid": c.get("valid_picture"), "error": c.get("error") or c.get("skipped")})
REPORT["summary"] = rows
REPORT["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
REPORT["total_minutes"] = round((time.time() - T0) / 60, 1)
save()
print(json.dumps(rows, indent=2))
print("DONE")
