"""
Marius Command Center - Agnes runner (2026-12-15).

Runs the existing Agnes video code (video_generation.py) unchanged, with three
additions from engine_gate.py:
  1. Agnes only picks scripts that are unclaimed or already Agnes (never a Kaggle video),
     and only scripts whose narration file really exists.
  2. Every saved clip claims the video for Agnes and stamps "Agnes is generating now",
     which tells the Kaggle runner to stay idle.
  3. When Agnes's free queue is full it gives up after 3 short tries (about 3 minutes)
     instead of waiting 16 minutes, so the run ends quickly and the next run retries.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import agnes_client
import video_generation as vg
import engine_gate as gate

agnes_client.AGNES_QUEUE_FULL_MAX_ATTEMPTS = 3
agnes_client.AGNES_QUEUE_FULL_WAIT_SECONDS = 60

vg.get_ready_scripts = gate.agnes_candidates

_orig_save_progress = vg.save_progress


def _save_progress(script_id, video_urls, next_index):
    _orig_save_progress(script_id, video_urls, next_index)
    if video_urls:
        gate.mark_agnes_clip(script_id)


vg.save_progress = _save_progress

if __name__ == "__main__":
    vg.main()
