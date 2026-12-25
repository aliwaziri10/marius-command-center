"""
Marius Command Center - Kaggle runner (2026-12-15, rev 2).

Runs the existing Kaggle video code (kaggle_clips.py) unchanged, with the
"Agnes first, one engine per video" rules from engine_gate.py:
  1. Kaggle only sees scripts that are unclaimed or already Kaggle (never an Agnes video).
  2. Kaggle starts NO new batch while Agnes saved a clip in the last 3 hours.
     (Collecting finished clips and assembling still happen.)
  3. Before the first batch of an unclaimed video, Kaggle claims it atomically so
     Agnes can never also work on it.
  4. REV 2 - KAGGLE IS OFF BY DEFAULT: Zia's rule (2026-12-15) is that Kaggle may only be a
     fallback once its picture quality is good (the first Kaggle video, 17fc73b3, was judged
     unacceptable). Until KAGGLE_FALLBACK_ENABLED=1 is set in kaggle_clips.yml, Kaggle starts
     no new batch at all. Collecting and assembling anything already on Kaggle still works.
A video Kaggle already started keeps going on Kaggle until it is finished.

2026-12-25 PAUSED (Zia's instruction): Kaggle starts, then sits idle and holds up Agnes.
This script now exits at once, so it does no collecting, assembling or new batches.
To resume, set KAGGLE_PAUSED = False below.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kaggle_clips as kc
import engine_gate as gate

_orig_get_candidates = kc.get_candidates
_orig_push_batch = kc.push_batch


def get_candidates():
    return [s for s in _orig_get_candidates() if (s.get("video_engine") or "kaggle") == "kaggle"]


def push_batch(script, start):
    script_id = script["id"]
    if os.environ.get("KAGGLE_FALLBACK_ENABLED", "0").strip() != "1":
        kc.say("Kaggle fallback is switched off (its picture quality has not been approved yet); "
               "no new Kaggle batch is started.")
        return False
    if script.get("video_engine") != "kaggle":
        if gate.agnes_recently_active():
            kc.say("Agnes is generating videos right now, so Kaggle starts nothing new this run.")
            return False
        if not gate.claim_kaggle(script_id):
            kc.say(f"Script {script_id} was taken by another engine first; Kaggle leaves it alone.")
            return False
        kc.say(f"Agnes has been idle, so Kaggle claimed script {script_id}.")
    return _orig_push_batch(script, start)


kc.get_candidates = get_candidates
kc.push_batch = push_batch

KAGGLE_PAUSED = True

if __name__ == "__main__":
    if KAGGLE_PAUSED:
        kc.say("Kaggle is paused. Nothing to do.")
        sys.exit(0)
    kc.main()
