"""
Marius Command Center - Agnes runner (2026-12-15, rev 3).

Runs the existing Agnes video code (video_generation.py) unchanged, with these
additions from engine_gate.py:
  1. Agnes only picks scripts that are unclaimed or already Agnes (never a Kaggle video),
     and only scripts whose narration file really exists.
  2. Every saved clip claims the video for Agnes and stamps "Agnes is generating now".
  3. REV 3 - PATIENCE WHEN AGNES IS BUSY: Agnes's free queue is often full for 10+ minutes
     (HTTP 503 video_queue_full, nothing is consumed). Rev 1 gave up after 3 minutes, which
     almost never catches a free moment. Now it keeps trying for about an hour per shot
     (55 tries, 65 s apart, the same setting the Lawn Tales pipeline uses). The Actions time is
     free because the repository is public. If Agnes is still full after that, the run ends
     quietly and the next run tries again.
  4. NO HALF-MADE SHOT LOST AT THE TIME LIMIT: a long shot is built from several pieces that
     only exist inside one run until the whole shot is saved. Once the run has been going for
     AGNES_NEW_SHOT_DEADLINE_MINUTES (default 270), no NEW shot is started; the run finishes
     the shot it is on and ends cleanly. The next run resumes from the last saved shot (the
     existing code already skips every saved, verified clip, so nothing is generated twice).
  5. REV 4 (2026-12-25) - PIECES SURVIVE BETWEEN RUNS: each piece of a long shot is stored
     in B2 (<script>/parts/) as soon as it is made. If the run is stopped (job time limit,
     busy Agnes), the next run reuses it. A busy Agnes in the middle of a shot now ends the
     run instead of stretching the footage made so far over the missing seconds.
  6. REV 4 - MORE PER RUN: up to 40 shots per run (was 8), and a full queue is retried
     every 40 s (was 65 s), still about an hour per piece.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import agnes_client
import clip_generation as cg
import storage_b2
import video_generation as vg
import engine_gate as gate

START_TIME = time.time()
NEW_SHOT_DEADLINE_MINUTES = int(os.environ.get("AGNES_NEW_SHOT_DEADLINE_MINUTES", "270"))

agnes_client.AGNES_QUEUE_FULL_MAX_ATTEMPTS = int(os.environ.get("AGNES_QUEUE_FULL_MAX_ATTEMPTS", "90"))
agnes_client.AGNES_QUEUE_FULL_WAIT_SECONDS = int(os.environ.get("AGNES_QUEUE_FULL_WAIT_SECONDS", "40"))

vg.get_ready_scripts = gate.agnes_candidates
vg.CLIP_BATCH_LIMIT = int(os.environ.get("AGNES_CLIP_BATCH_LIMIT", "40"))

_shot = {"script_id": None, "index": None, "part_keys": []}


class _BusyMidShot(BaseException):
    """BaseException on purpose: it must pass the 'except Exception' around chain
    pieces in clip_generation.py, which would otherwise retry and then stretch."""


_orig_segment = cg._generate_one_segment


def _segment(shot, segment_duration, out_path, *args, **kwargs):
    if not _shot["script_id"]:
        return _orig_segment(shot, segment_duration, out_path, *args, **kwargs)
    name = os.path.splitext(os.path.basename(out_path))[0]
    key = f"{_shot['script_id']}/parts/{name}_{segment_duration:.1f}s.mp4"
    if storage_b2.object_exists(key):
        try:
            storage_b2.download_to_file(key, out_path)
            _shot["part_keys"].append(key)
            print(f"Reusing piece made in an earlier run: {key}")
            return out_path
        except Exception as e:
            print(f"Could not reuse {key}, generating it again: {e}")
    try:
        _orig_segment(shot, segment_duration, out_path, *args, **kwargs)
    except agnes_client.AgnesOverloadedError as e:
        if "_chain" in name:
            raise _BusyMidShot(str(e))
        raise
    try:
        storage_b2.upload_file(key, out_path, content_type="video/mp4")
        _shot["part_keys"].append(key)
    except Exception as e:
        print(f"Could not store piece {key} (non-fatal): {e}")
    return out_path


cg._generate_one_segment = _segment

_orig_save_progress = vg.save_progress


def _save_progress(script_id, video_urls, next_index):
    _orig_save_progress(script_id, video_urls, next_index)
    if video_urls:
        gate.mark_agnes_clip(script_id)
    # The whole shot is saved now, so its pieces are no longer needed.
    if _shot["script_id"] == script_id and next_index == (_shot["index"] or 0) + 1:
        for key in _shot["part_keys"]:
            storage_b2.delete_object(key)
        _shot["part_keys"] = []


vg.save_progress = _save_progress

_orig_generate_shot_clip = vg.generate_shot_clip


def _generate_shot_clip(*args, **kwargs):
    elapsed = (time.time() - START_TIME) / 60
    if elapsed > NEW_SHOT_DEADLINE_MINUTES:
        # process_script already handles this exception safely: if shots were saved this
        # run it stops quietly and the next run resumes exactly from the next shot.
        raise vg.AgnesOverloadedError(
            f"Run has used {elapsed:.0f} min (limit {NEW_SHOT_DEADLINE_MINUTES}); not starting a new "
            f"shot so no half-made shot is lost at the workflow time limit. Next run continues."
        )
    _shot.update(script_id=kwargs.get("script_id"), index=kwargs.get("shot_index"), part_keys=[])
    try:
        return _orig_generate_shot_clip(*args, **kwargs)
    except _BusyMidShot as e:
        raise vg.AgnesOverloadedError(str(e))


vg.generate_shot_clip = _generate_shot_clip

if __name__ == "__main__":
    vg.main()
