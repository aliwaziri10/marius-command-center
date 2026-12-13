"""
Runs in GitHub Actions. Pushes scripts/kaggle_video_test/kernel_3way.py to Kaggle as a private GPU notebook,
waits for it, downloads the clips + report.json into ./kaggle_out and builds side-by-side comparison videos
into ./compare (one per shot: LTX | Wan | Hunyuan, labelled).
Needs env KAGGLE_USERNAME and (KAGGLE_KEY or KAGGLE_API_TOKEN). Test only: the Marius pipeline is not touched.
Set env COLLECT_ONLY=1 to skip the push and only download the output of an already finished run.
"""
import os
import sys
import json
import time
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SLUG = "marius-3way-test"
MAX_WAIT_MIN = int(os.environ.get("KAGGLE_TEST_MAX_MINUTES", "335"))
MODELS = [("ltx", "LTX 2B (old)"), ("wan", "Wan 2.2 5B"), ("hunyuan", "HunyuanVideo 1.5")]
SHOT_IDS = ["s1_ministry", "s2_greta_table", "s3_brush_drop", "s4_streetcar"]


def sh(cmd, check=False):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    out = (p.stdout or "") + (p.stderr or "")
    print(f"$ {cmd}\n{out.strip()}\n", flush=True)
    if check and p.returncode != 0:
        sys.exit(f"command failed: {cmd}")
    return p.returncode, out


def push(user, ref):
    work = os.path.join(HERE, "_push3")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    shutil.copy(os.path.join(HERE, "kernel_3way.py"), os.path.join(work, "kernel.py"))
    meta = {"id": ref, "title": SLUG, "code_file": "kernel.py", "language": "python", "kernel_type": "script",
            "is_private": "true", "enable_gpu": "true", "enable_internet": "true",
            "dataset_sources": [], "competition_sources": [], "kernel_sources": []}
    with open(os.path.join(work, "kernel-metadata.json"), "w") as f:
        json.dump(meta, f, indent=2)
    code, out = sh(f"kaggle kernels push -p {work}")
    if code != 0 or "error" in out.lower():
        sys.exit("Kaggle refused the push (see output above). Common causes: wrong username, bad key, "
                 "or the Kaggle account is not phone-verified (needed for GPU + internet).")


def wait(ref):
    deadline = time.time() + MAX_WAIT_MIN * 60
    while time.time() < deadline:
        time.sleep(60)
        _, out = sh(f"kaggle kernels status {ref}")
        low = out.lower()
        if "complete" in low:
            return "complete"
        if "error" in low or "cancel" in low or "failed" in low:
            return "error"
    return "timeout"


def compare(out_dir):
    cdir = os.path.join(os.getcwd(), "compare")
    shutil.rmtree(cdir, ignore_errors=True)
    os.makedirs(cdir)
    clips = os.path.join(out_dir, "clips")
    if not os.path.isdir(clips):
        clips = out_dir
    for sid in SHOT_IDS:
        parts = [(m, lab) for m, lab in MODELS if os.path.exists(os.path.join(clips, f"{m}__{sid}.mp4"))]
        if not parts:
            continue
        inputs, filt, labels = [], [], []
        for i, (m, lab) in enumerate(parts):
            inputs += ["-i", os.path.join(clips, f"{m}__{sid}.mp4")]
            filt.append(f"[{i}:v]fps=24,scale=640:360:force_original_aspect_ratio=decrease,"
                        f"pad=640:360:(ow-iw)/2:(oh-ih)/2,setsar=1,"
                        f"drawtext=text='{lab}':x=12:y=12:fontsize=28:fontcolor=white:box=1:boxcolor=black@0.6[v{i}]")
            labels.append(f"[v{i}]")
        fc = ";".join(filt) + ";" + "".join(labels) + f"hstack=inputs={len(parts)}[out]"
        cmd = ("ffmpeg -y -v error " + " ".join(f"'{x}'" for x in inputs) +
               f" -filter_complex \"{fc}\" -map '[out]' -an -c:v libx264 -pix_fmt yuv420p -crf 23 "
               f"'{os.path.join(cdir, 'compare_' + sid + '.mp4')}'")
        sh(cmd)
    print("COMPARE FILES:", sorted(os.listdir(cdir)) or "none")


def main():
    user = os.environ.get("KAGGLE_USERNAME", "").strip()
    if not user:
        sys.exit("KAGGLE_USERNAME is missing. Add it as a repository secret.")
    if not (os.environ.get("KAGGLE_KEY") or os.environ.get("KAGGLE_API_TOKEN")):
        sys.exit("Neither KAGGLE_KEY nor KAGGLE_API_TOKEN is set. Add the Kaggle key as a repository secret.")
    ref = f"{user}/{SLUG}"
    sh("kaggle --version")
    if os.environ.get("COLLECT_ONLY") != "1":
        push(user, ref)
        print("FINAL STATUS:", wait(ref))
    out_dir = os.path.join(os.getcwd(), "kaggle_out")
    shutil.rmtree(out_dir, ignore_errors=True)
    os.makedirs(out_dir)
    sh(f"kaggle kernels output {ref} -p {out_dir}")
    rp = os.path.join(out_dir, "report.json")
    if os.path.exists(rp):
        rep = json.load(open(rp))
        print("GPU:", rep.get("gpu"), "| versions:", rep.get("versions"))
        for row in rep.get("summary", []):
            print(row)
    else:
        print("No report.json came back. Read the Kaggle log above.")
    compare(out_dir)
    n = sum(1 for r, _, fs in os.walk(out_dir) for x in fs if x.endswith(".mp4"))
    print("CLIPS:", n)
    if not n:
        sys.exit("No test clip came back. Read the report/log above.")


if __name__ == "__main__":
    main()
