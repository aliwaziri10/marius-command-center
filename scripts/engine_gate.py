"""
Marius Command Center - engine gate (2026-12-15).

PURPOSE: "Agnes first, Kaggle as the free backup, ONE engine per video."
Every video (scripts row) is made start to finish by one engine, never a mix.
Two columns on the scripts table hold the state:
  video_engine        NULL (nobody has started it) | 'agnes' | 'kaggle'
  agnes_last_clip_at  time Agnes last saved a clip (any script)

RULES
  - Agnes (agnes_runner.py) takes only scripts that are NULL or 'agnes'.
  - Kaggle (kaggle_runner.py) takes only scripts that are NULL or 'kaggle'.
  - Kaggle starts NOTHING new while Agnes saved a clip in the last
    AGNES_ACTIVE_HOURS hours. A video Kaggle already started still finishes
    on Kaggle (so no video is ever split across two engines).
  - A claim is a PATCH that only matches an unclaimed row, so two engines can
    never both win the same video.
"""
import time
import requests

from llm_client import SUPABASE_URL, HEADERS

AGNES_ACTIVE_HOURS = 3
CANDIDATE_SCAN = 80


def _iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def narration_ok(url):
    """True only if the narration file really downloads (HTTP 200)."""
    if not url:
        return False
    try:
        r = requests.get(url, stream=True, timeout=20)
        ok = r.status_code == 200
        r.close()
        return ok
    except Exception:
        return False


def agnes_candidates(limit):
    """Scripts Agnes may work on: ready, narration file really exists,
    and not already claimed by Kaggle. Most progress first, then oldest."""
    resp = requests.get(
        f"{SUPABASE_URL}/rest/v1/scripts?status=eq.images_generated&narration_url=not.is.null"
        f"&or=(video_engine.is.null,video_engine.eq.agnes)"
        f"&order=video_next_index.desc.nullslast,created_at.asc&limit={CANDIDATE_SCAN}",
        headers=HEADERS,
        timeout=30,
    )
    resp.raise_for_status()
    good = []
    for s in resp.json():
        if narration_ok(s.get("narration_url")):
            good.append(s)
        if len(good) >= limit:
            break
    return good


def agnes_recently_active():
    """True if Agnes saved a clip recently. If Supabase cannot be read, answer True
    (when in doubt, Kaggle does not start anything new)."""
    cutoff = _iso(time.time() - AGNES_ACTIVE_HOURS * 3600)
    try:
        r = requests.get(
            f"{SUPABASE_URL}/rest/v1/scripts?agnes_last_clip_at=gte.{cutoff}&select=id&limit=1",
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        return len(r.json()) > 0
    except Exception as e:
        print(f"Could not check whether Agnes is active ({e}); treating Agnes as active.")
        return True


def _claim(script_id, engine, extra=None, allowed_filter="video_engine=is.null"):
    body = {"video_engine": engine}
    if extra:
        body.update(extra)
    try:
        r = requests.patch(
            f"{SUPABASE_URL}/rest/v1/scripts?id=eq.{script_id}&{allowed_filter}",
            headers={**HEADERS, "Prefer": "return=representation"},
            json=body,
            timeout=30,
        )
        r.raise_for_status()
        return len(r.json()) > 0
    except Exception as e:
        print(f"Engine claim ({engine}) for script {script_id} failed (non-fatal): {e}")
        return False


def mark_agnes_clip(script_id):
    """Called every time Agnes saves a clip: claims the video for Agnes (if unclaimed
    or already Agnes) and stamps the 'Agnes is generating' time."""
    ok = _claim(
        script_id,
        "agnes",
        extra={"agnes_last_clip_at": _iso(time.time())},
        allowed_filter="or=(video_engine.is.null,video_engine.eq.agnes)",
    )
    if not ok:
        print(f"WARNING: script {script_id} belongs to another engine; Agnes clip saved but not claimed.")
    return ok


def claim_kaggle(script_id):
    """Atomic claim of an unclaimed video for Kaggle. False if someone else won."""
    return _claim(script_id, "kaggle", allowed_filter="video_engine=is.null")
