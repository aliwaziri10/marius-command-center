"""
Marius Command Center - clip generation (split from video_generation.py,
2026-09-06, same pattern as the 2026-08-18 script_writing.py split).

Everything that produces an actual shot clip: the character-reference
image (dormant continuity feature, kept for a possible future
single-protagonist format), the continuity-anchor lookup, single-segment
generation against Agnes (with the 3-tier content-policy fallback), the
chain-extension logic for shots longer than one Agnes generation can
produce, and the fit-to-duration fallback. Imports the Agnes
HTTP contract from agnes_client.py and the prompt-building logic from
prompt_builder.py rather than owning either.

CHAIN BEATS (2026-09-19): chain-extension segments used to repeat the exact
same prompt/camera as segment 1, so long shots looped the same moment.
generate_shot_clip now asks beat_director.py (fail-soft Gemini call, one per
shot that actually needs chaining) for a distinct action/camera/shot_type
per chain segment. If beat_director returns None for any reason, behavior
is identical to the pre-2026-09-19 code.

ANCHOR-URL FIX (2026-09-20): extract_last_frame_url used to return the raw
B2 object key from upload_reference_image (storage_b2.upload_file/
upload_bytes explicitly documents that it returns the key unchanged, never
a URL) and hand that key straight to Agnes as the "image" field. Agnes/
ComfyUI cannot fetch a bare object key, so every shot that used a real
continuity anchor (shot 2 onward on every script, since continuity was
re-enabled 2026-09-10) failed with an identical, non-transient
"ComfyUI /prompt failed: 400 Bad Request" on every attempt. Fixed by
wrapping the key in storage_b2.presigned_url() before returning it, the
same way _upload_local_image_for_anchor already did for chain-extension
segments.
"""

import os
import math
import time
import hashlib
import requests
from PIL import Image
from moviepy import VideoFileClip, concatenate_videoclips

import storage_b2
from agnes_client import (
    AGNES_HEADERS,
    AGNES_IMAGE_URL,
    AGNES_RETRYABLE_CODES,
    AGNES_IMAGE_MAX_RETRIES,
    AGNES_MAX_RETRIES,
    WIDTH,
    HEIGHT,
    FRAME_RATE,
    MIN_FRAMES,
    MAX_FRAMES,
    MAX_CLIP_SECONDS,
    ContentPolicyRejection,
    AgnesOverloadedError,
    round_to_valid_frames,
    create_agnes_task,
    poll_agnes_task,
)
from prompt_builder import build_agnes_prompt, build_character_reference_prompt, NEGATIVE_PROMPT
from prompt_focus import focus_anchor, no_people_clause  # PROTAGONIST-EVERYWHERE FIX (2026-10-09)
import clip_qa  # CLIP QA (2026-10-09)
from beat_director import author_chain_beats, apply_beat_to_shot
import stock_fallback  # STOCK FALLBACK (2026-10-18)

stock_fallback.configure_agnes_wait()  # no-op unless PIXABAY_API_KEY is set

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_SECRET_KEY"]

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}

MAX_CHAIN_SEGMENTS = 6


def _derive_seed(script_id, shot_index, variant=0):
    if script_id is None or shot_index is None:
        return None
    digest = hashlib.md5(f"{script_id}:{shot_index}:{variant}".encode()).hexdigest()
    return int(digest[:8], 16)


def download_file(url, out_path):
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(r.content)
    return out_path


def upload_reference_image(script_id, file_name, local_path):
    dest = f"{script_id}/refs/{file_name}"
    try:
        return storage_b2.upload_file(dest, local_path, content_type="image/png")
    except Exception as e:
        print(f"Reference frame upload failed: {e}")
        return None


def generate_character_reference(script):
    script_id = script["id"]
    existing = script.get("character_reference_url")
    if existing:
        return existing

    anchor = (script.get("setting_and_characters") or "").strip()
    if not anchor:
        print("No setting_and_characters text on this script - skipping character reference image.")
        return None

    prompt = build_character_reference_prompt(anchor)
    last_error_text = None

    for attempt in range(AGNES_IMAGE_MAX_RETRIES):
        try:
            resp = requests.post(
                AGNES_IMAGE_URL,
                headers=AGNES_HEADERS,
                json={
                    "model": "agnes-image-2.1-flash",
                    "prompt": prompt,
                    "size": f"{WIDTH}x{HEIGHT}",
                    "extra_body": {"response_format": "url"},
                },
                timeout=60,
            )
        except requests.RequestException as e:
            last_error_text = str(e)
            print(f"Character reference image request raised an exception (attempt {attempt + 1}/{AGNES_IMAGE_MAX_RETRIES}): {e}")
            time.sleep(10 * (attempt + 1))
            continue

        if resp.status_code in AGNES_RETRYABLE_CODES:
            last_error_text = resp.text
            print(f"Character reference image transient error {resp.status_code} (attempt {attempt + 1}/{AGNES_IMAGE_MAX_RETRIES}): {resp.text}")
            time.sleep(10 * (attempt + 1))
            continue

        if resp.status_code >= 400:
            print(f"Character reference image generation failed permanently ({resp.status_code}): {resp.text} - continuing without a reference image.")
            return None

        data = resp.json()
        image_url = None
        for entry in data.get("data", []):
            if isinstance(entry, dict) and entry.get("url"):
                image_url = entry["url"]
                break
        if not image_url:
            image_url = data.get("url")

        if not image_url:
            print(f"Character reference image response had no usable URL: {data} - continuing without a reference image.")
            return None

        resp2 = requests.patch(
            f"{SUPABASE_URL}/rest/v1/scripts?id=eq.{script_id}",
            headers=HEADERS,
            json={"character_reference_url": image_url},
            timeout=30,
        )
        resp2.raise_for_status()
        print(f"Character reference image generated and saved for script {script_id}.")
        return image_url

    print(f"Character reference image generation exhausted all retries ({last_error_text}) - continuing without one.")
    return None


def extract_last_frame_url(script_id, shot_index, local_video_path):
    try:
        clip = VideoFileClip(local_video_path)
        frame = clip.get_frame(max(clip.duration - 1 / FRAME_RATE, 0))
        clip.close()
        img = Image.fromarray(frame)
        png_path = local_video_path.replace(".mp4", "_lastframe.png")
        img.save(png_path)
        key = upload_reference_image(script_id, f"shot_{shot_index:03d}_lastframe.png", png_path)
        os.remove(png_path)
        if not key:
            return None
        return storage_b2.presigned_url(key)
    except Exception as e:
        print(f"Could not extract/upload last frame for shot {shot_index}, continuing without a continuity anchor for the next shot: {e}")
        return None


def get_continuity_anchor(script, video_urls):
    if video_urls:
        try:
            tmp_path = "/tmp/_anchor_source.mp4"
            storage_b2.download_to_file(video_urls[-1], tmp_path)
            url = extract_last_frame_url(script["id"], len(video_urls) - 1, tmp_path)
            os.remove(tmp_path)
            if url:
                return url
        except Exception as e:
            print(f"Could not rebuild continuity anchor from the last completed clip, falling back to character reference: {e}")

    return generate_character_reference(script)


def _generate_one_segment_raw(shot, segment_duration, out_path, setting_and_characters="", anchor_image_url=None, seed=None, extra_prompt=""):
    raw_frames = int(segment_duration * FRAME_RATE)
    raw_frames = max(MIN_FRAMES, min(MAX_FRAMES, raw_frames))
    num_frames = round_to_valid_frames(raw_frames)
    num_frames = max(MIN_FRAMES, min(MAX_FRAMES, num_frames))

    prompt = build_agnes_prompt(shot, setting_and_characters, fallback_level=0)
    if extra_prompt:
        prompt = f"{prompt}, {extra_prompt}"
    try:
        video_id = create_agnes_task(prompt, num_frames, image_url=anchor_image_url, negative_prompt=NEGATIVE_PROMPT, seed=seed)
    except ContentPolicyRejection:
        print("Content policy rejection on primary prompt - retrying with sanitized-anchor fallback "
              "(tier 1, image anchor also dropped this attempt)...")
        try:
            fallback_prompt = build_agnes_prompt(shot, setting_and_characters, fallback_level=1)
            video_id = create_agnes_task(fallback_prompt, num_frames, image_url=None, negative_prompt=NEGATIVE_PROMPT, seed=seed)
        except ContentPolicyRejection:
            print("Sanitized-anchor fallback ALSO rejected - retrying once more with a fully generic, "
                  "anchor-free prompt AND no image anchor (tier 2, last resort before giving up on this shot)...")
            ultra_prompt = build_agnes_prompt(shot, setting_and_characters, fallback_level=2)
            video_id = create_agnes_task(ultra_prompt, num_frames, image_url=None, negative_prompt=NEGATIVE_PROMPT, seed=seed)

    video_url = poll_agnes_task(video_id)
    download_file(video_url, out_path)
    return out_path


def _generate_one_segment(shot, segment_duration, out_path, setting_and_characters="", anchor_image_url=None, seed=None):
    """PROTAGONIST-EVERYWHERE FIX + CLIP QA (2026-10-09), Zia's report:
    protagonist in ~95% of shots, faces morphing into other people, waxy
    skin. (1) The protagonist's description is only sent with shots that
    actually feature them (prompt_focus.py) and shots with no people say so.
    (2) After each clip is generated, clip_qa.py samples 4 frames and asks
    Gemini vision whether a face changed into another person, bodies
    melted/merged, or skin looks waxy; a failing clip is regenerated with a
    different seed, up to CLIP_QA_MAX_REDO times (default 1 - every redo
    spends Agnes credits). The last attempt is always accepted so an episode
    can never be blocked by the checker. Fails open on any QA error."""
    focused_anchor = focus_anchor(shot, setting_and_characters)
    extra_prompt = no_people_clause(shot, setting_and_characters)
    redo_budget = clip_qa.max_redo()

    for qa_attempt in range(redo_budget + 1):
        attempt_seed = seed
        if isinstance(seed, int) and qa_attempt > 0:
            attempt_seed = seed + 7919 * qa_attempt
        _generate_one_segment_raw(shot, segment_duration, out_path, focused_anchor,
                                  anchor_image_url=anchor_image_url, seed=attempt_seed,
                                  extra_prompt=extra_prompt)
        verdict = clip_qa.check_clip(out_path, shot, setting_and_characters)
        if verdict["ok"]:
            return out_path
        if qa_attempt < redo_budget:
            print(f"[clip_qa] clip rejected ({verdict['reason']}) - regenerating with a different seed "
                  f"(redo {qa_attempt + 1}/{redo_budget}).")
        else:
            print(f"[clip_qa] clip still flagged after {redo_budget} redo(s) ({verdict['reason']}) - "
                  f"accepting the last attempt rather than blocking the episode.")
    return out_path


def _extract_last_frame_local(video_path):
    clip = VideoFileClip(video_path)
    frame = clip.get_frame(max(clip.duration - 1 / FRAME_RATE, 0))
    clip.close()
    png_path = video_path.replace(".mp4", "_lastframe.png")
    Image.fromarray(frame).save(png_path)
    return png_path


def _upload_local_image_for_anchor(script_id, tag, png_path):
    key = upload_reference_image(script_id, tag, png_path)
    os.remove(png_path)
    if not key:
        return None
    return storage_b2.presigned_url(key)


def generate_shot_clip(shot, target_duration, out_path, setting_and_characters="", anchor_image_url=None, script_id=None, shot_index=None):
    # STOCK FALLBACK (2026-10-18): Agnes has had a full queue since ~2026-10-10.
    # Agnes is always tried first. Only if its queue stays full does this
    # shot (and then the rest of the same video) use a real stock clip.
    # With no PIXABAY_API_KEY this code runs exactly as before.
    # STOCK-ONLY RULE (2026-10-18): once a video has started on stock footage,
    # every remaining shot of that video is stock too - Agnes is never mixed
    # back in mid-video, even across runs.
    if stock_fallback.is_enabled() and stock_fallback.script_is_stock(script_id):
        try:
            return stock_fallback.require_stock_clip(shot, target_duration, out_path, script_id, shot_index)
        except stock_fallback.StockOnlyError as e:
            print(f"[stock_fallback] {e}")
            raise AgnesOverloadedError(str(e))  # reuse the existing graceful stop-and-resume handling

    capped_duration = min(target_duration, MAX_CLIP_SECONDS)
    main_seed = _derive_seed(script_id, shot_index, variant=0)
    try:
        _generate_one_segment(shot, capped_duration, out_path, setting_and_characters, anchor_image_url=anchor_image_url, seed=main_seed)
    except AgnesOverloadedError:
        if stock_fallback.is_enabled() and stock_fallback.make_stock_clip(shot, target_duration, out_path, script_id, shot_index):
            stock_fallback.mark_script_stock(script_id)
            return out_path
        raise

    if target_duration <= MAX_CLIP_SECONDS:
        return out_path

    remaining = target_duration - capped_duration
    segment_paths = [out_path]
    current_anchor_path = out_path
    chain_used = 0

    print(f"Shot needs {target_duration:.1f}s (over the ~{MAX_CLIP_SECONDS:.1f}s per-generation cap) - "
          f"chaining real continuation clips for the remaining {remaining:.1f}s.")

    # CHAIN BEATS (2026-09-19): one fail-soft LLM call per chained shot. None
    # means "use the old repeated-prompt behavior" - see beat_director.py.
    chain_needed = min(MAX_CHAIN_SEGMENTS, math.ceil((remaining - 0.05) / MAX_CLIP_SECONDS))
    beats = author_chain_beats(shot, setting_and_characters, chain_needed) if chain_needed > 0 else None

    while remaining > 0.05 and chain_used < MAX_CHAIN_SEGMENTS:
        seg_duration = min(remaining, MAX_CLIP_SECONDS)
        seg_out_path = out_path.replace(".mp4", f"_chain{chain_used + 1}.mp4")
        chain_shot = apply_beat_to_shot(shot, beats[chain_used]) if beats and chain_used < len(beats) else shot

        segment_ok = False
        last_chain_error = None
        for chain_attempt in range(3):
            try:
                local_frame_path = _extract_last_frame_local(current_anchor_path)
                chain_anchor_url = _upload_local_image_for_anchor(
                    script_id or "unknown", f"chain_{os.path.basename(seg_out_path)}", local_frame_path
                )
                chain_seed = _derive_seed(script_id, shot_index, variant=f"chain{chain_used + 1}-{chain_attempt}")
                _generate_one_segment(chain_shot, seg_duration, seg_out_path, setting_and_characters, anchor_image_url=chain_anchor_url, seed=chain_seed)
                segment_ok = True
                break
            except (ContentPolicyRejection, AgnesOverloadedError, Exception) as e:
                last_chain_error = e
                if chain_attempt < 2:
                    print(f"Chain-extension segment {chain_used + 1} failed on attempt "
                          f"{chain_attempt + 1}/3 ({e}) - retrying.")
                    time.sleep(6)

        if not segment_ok:
            print(f"Chain-extension segment {chain_used + 1} failed after retry ({last_chain_error}) - "
                  f"stretching the existing footage over the remaining {remaining:.1f}s instead of losing the whole shot.")
            break

        segment_paths.append(seg_out_path)
        current_anchor_path = seg_out_path
        remaining -= seg_duration
        chain_used += 1

    clips = [VideoFileClip(p) for p in segment_paths]
    combined = concatenate_videoclips(clips, method="compose")

    if remaining > 0.05:
        combined = fit_clip_to_duration(combined, combined.duration + remaining)

    tmp_path = out_path.replace(".mp4", "_extended.mp4")
    combined.write_videofile(tmp_path, fps=FRAME_RATE, codec="libx264", audio=False, threads=2, logger=None)
    for c in clips:
        c.close()
    for p in segment_paths[1:]:
        if os.path.exists(p):
            os.remove(p)
    os.replace(tmp_path, out_path)

    return out_path


def fit_clip_to_duration(clip, target):
    """NO-FREEZE FIX (2026-12-25): a short clip used to hold its last frame
    while narration kept playing. Now the footage keeps moving: slowed down
    (never below half speed), then replayed from the start if still short.
    Forward-only, so ffmpeg reading stays fast."""
    if clip.duration >= target:
        return clip.subclipped(0, target)

    speed = max(clip.duration / target, 0.5)
    span = max(clip.duration - 1 / FRAME_RATE, 1 / FRAME_RATE)
    out = clip.without_audio().time_transform(lambda t: (t * speed) % span).with_duration(target)
    if clip.audio is not None:
        out = out.with_audio(clip.audio)
    return out
