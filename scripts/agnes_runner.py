"""
Marius Command Center - Agnes runner (2026-12-15, rev 2).

Runs the existing Agnes video code (video_generation.py) unchanged, with these
additions from engine_gate.py:
  1. Agnes only picks scripts that are unclaimed or already Agnes (never a Kaggle video),
     and only scripts whose narration file really exists.
  2. Every saved clip claims the video for Agnes and stamps "Agnes is generating now".
  3. When Agnes's free queue is full it gives up after 3 short tries (about 3 minutes).
  4. REV 2 - NO HALF-MADE SHOT LOST AT THE TIME LIMIT: a long shot is built from several
     pieces that only exist inside one run until the whole shot is saved. If the run were
     killed by the workflow time limit in the middle of a shot, that shot would restart from
     zero. So once the run has been going for AGNES_NEW_SHOT_DEADLINE_MINUTES (default 270),
     no NEW shot is started; the run finishes the shot it is on and ends cleanly. The next
     run resumes from the last saved shot (the existing code already skips every saved,
     verified clip, so nothing is ever generated twice).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import agnes_client
import video_generation as vg
import engine_gate as gate

START_TIME = time.time()
NEW_SHOT_DEADLINE_MINUTES = int(os.environ.get("AGNES_NEW_SHOT_DEADLINE_MINUTES", "270"))

agnes_client.AGNES_QUEUE_FULL_MAX_ATTEMPTS = 3
agnes_client.AGNES_QUEUE_FULL_WAIT_SECONDS = 60

vg.get_ready_scripts = gate.agnes_candidates

_orig_save_progress = vg.save_progress


def _save_progress(script_id, video_urls, next_index):
    _orig_save_progress(script_id, video_urls, next_index)
    if video_urls:
        gate.mark_agnes_clip(script_id)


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
    return _orig_generate_shot_clip(*args, **kwargs)


vg.generate_shot_clip = _generate_shot_clip

if __name__ == "__main__":
    vg.main()
