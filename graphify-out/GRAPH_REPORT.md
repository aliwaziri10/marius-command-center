# Graph Report - marius-command-center  (2026-12-13)

## Corpus Check
- 53 files · ~77,335 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 665 nodes · 1523 edges · 28 communities (26 shown, 2 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 30 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f71d330a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- llm_client.py
- time
- kaggle_clips.py
- kernel.py
- shot_breakdown_stage.py
- stock_fallback.py
- build_agnes_prompt
- os
- narration.py
- requests
- 17fc73b3_shot_review.md
- HANDOFF 2026-10-18: Free backup video generator (Agnes queue full)
- thumbnail_generation.py
- storage_b2.py
- Marius / Erased - Continuation Notes (2026-11-11 PART 6, NARRATION ORDER + NARRATION STORAGE + THROUGHPUT)
- Marius Command Center — Handoff Doc
- Marius Playbook (rarely changes — read alongside STATUS.md)
- HANDOFF 2026-10-25: Kaggle video fallback for Tiny Lawn Tales (repo adrian001234/upgraded-journey)
- Kaggle free-GPU video test: decision notes
- Debugging Methodology — Mandatory for Every AI Agent Working on Atlas Frame Pipelines
- Marius Command Center — AI Operating Standards
- REPO ACCESS RULE (set by Zia, 2026-10-25). READ THIS BEFORE ANY GITHUB ACTION.
- STATUS.md
- re
- generate_codemap.py
- HANDOFF 2026-11-10 (end of session): Kaggle AI clips for Marius
- assembly_stage.py
- HANDOFF 2026-11-11 (Marius only): Kaggle clips, where it stands

## God Nodes (most connected - your core abstractions)
1. `process_script()` - 27 edges
2. `retryable_request()` - 23 edges
3. `validate_and_normalize_shot_response()` - 21 edges
4. `generate_shot_clip()` - 20 edges
5. `make_stock_clip()` - 19 edges
6. `extract_json()` - 17 edges
7. `call_llm()` - 15 edges
8. `main()` - 15 edges
9. `run()` - 14 edges
10. `push_batch()` - 13 edges

## Surprising Connections (you probably didn't know these)
- `Next steps` --references--> `AgnesOverloadedError`  [INFERRED]
  docs/kaggle-video-test-notes.md → scripts/agnes_client.py
- `2026-09-21 — Agnes create-task ReadTimeout crash fixed; declutter` --references--> `create_agnes_task()`  [INFERRED]
  docs/marius-handoff.md → scripts/agnes_client.py
- `NOT verified (PART 6)` --references--> `recently_errored()`  [INFERRED]
  CONTINUATION.md → scripts/kaggle_clips.py
- `TODO, in this order` --references--> `protagonist_name()`  [INFERRED]
  CONTINUATION.md → scripts/prompt_focus.py
- `NOT verified (check first, live)` --references--> `process_script()`  [INFERRED]
  HANDOFF_2026-11-10_KAGGLE_CLIPS.md → scripts/video_generation.py

## Import Cycles
- None detected.

## Communities (28 total, 2 thin omitted)

### Community 0 - "llm_client.py"
Cohesion: 0.07
Nodes (29): call_llm(), DailyQuotaExhausted, extract_json(), InfraFailure, _quote_unquoted_keys(), sanitize_json_control_chars(), _strip_trailing_commas(), build_narration_continuation_prompt() (+21 more)

### Community 1 - "time"
Cohesion: 0.08
Nodes (41): What was learned this session, AgnesBadRequestError, AgnesOverloadedError, ContentPolicyRejection, create_agnes_task(), extract_video_url(), poll_agnes_task(), round_to_valid_frames() (+33 more)

### Community 2 - "kaggle_clips.py"
Cohesion: 0.07
Nodes (41): History this session, apply_beat_to_shot(), author_chain_beats(), _build_prompt(), _call_gemini_once(), _validate_beats(), _generate_one_segment(), check_clip() (+33 more)

### Community 3 - "kernel.py"
Cohesion: 0.11
Nodes (18): call(), free(), load(), make_shot(), save(), seg_frames(), add_sound(), call() (+10 more)

### Community 4 - "shot_breakdown_stage.py"
Cohesion: 0.06
Nodes (41): anchor_declares_no_protagonist(), anchor_problem(), auto_repair_ambience(), auto_repair_dominant_subject(), auto_repair_excessive_consecutive_subject(), auto_repair_face_closeups(), auto_repair_location_change_without_establishing(), auto_repair_missing_onscreen_text() (+33 more)

### Community 5 - "stock_fallback.py"
Cohesion: 0.11
Nodes (21): _derive_seed(), _concat(), configure_agnes_wait(), _download(), _ffmpeg(), _generic_queries(), is_enabled(), _keywords() (+13 more)

### Community 6 - "build_agnes_prompt"
Cohesion: 0.13
Nodes (14): 1. Done today (verified by commit), 2. Problems Zia reported on 2026-10-08 (all still OPEN), 3. Evidence gathered (Marius only), 4.1 Plan check: protagonist cap (planning stage), 4.2 Prompt fix: only describe the protagonist when the shot is about them, 4.3 Clip check: morphing and waxy-face detector (after each clip, before upload to B2), 4.4 Measure, 4. Build list (in this order) (+6 more)

### Community 7 - "os"
Cohesion: 0.07
Nodes (31): extract_url(), finish(), run(), main(), probe(), list_all_objects(), main(), check_generation_failed_backlog() (+23 more)

### Community 8 - "narration.py"
Cohesion: 0.16
Nodes (10): _assign_shots_to_sentences(), main(), _max_plausible_duration(), _merge_short_segments(), narrate_one_script(), split_into_segments(), _synthesize_edge(), synthesize_per_sentence_with_shot_durations() (+2 more)

### Community 9 - "requests"
Cohesion: 0.14
Nodes (18): _fetch_script_ids(), _gb(), sweep(), fetch_top_articles(), main(), save_signal(), build_description(), delete_source_from_storage() (+10 more)

### Community 11 - "HANDOFF 2026-10-18: Free backup video generator (Agnes queue full)"
Cohesion: 0.29
Nodes (6): Chosen plan, HANDOFF 2026-10-18: Free backup video generator (Agnes queue full), Read this first (how to work with Zia), Research findings (searches only, limits not tested by us), Status / next steps, The problem

### Community 12 - "thumbnail_generation.py"
Cohesion: 0.14
Nodes (11): derive_hook_text(), download_video_frame(), fit_text_to_frame(), fits(), _line_bbox(), main(), overlay_hook_text(), push_thumbnail_to_youtube() (+3 more)

### Community 13 - "storage_b2.py"
Cohesion: 0.09
Nodes (17): fetch_script_ids(), gb(), list_bucket(), main(), _client_config(), download_to_file(), _ffmpeg_exe(), _get_client() (+9 more)

### Community 14 - "Marius / Erased - Continuation Notes (2026-11-11 PART 6, NARRATION ORDER + NARRATION STORAGE + THROUGHPUT)"
Cohesion: 0.12
Nodes (15): Confirmed live (2026-11-11, about 21:10), Decisions waiting for Zia (free options only), Decisions Zia stated (2026-11-12), Do not, How Zia works, Marius / Erased - Continuation Notes (2026-11-11 PART 6, NARRATION ORDER + NARRATION STORAGE + THROUGHPUT), Marius / Erased - Continuation Notes (2026-11-18 PART 7, FIRST KAGGLE VIDEO REJECTED, FIXES MADE, TWO WORKFLOWS PAUSED, read this section FIRST), NEXT PROFILE START HERE (+7 more)

### Community 15 - "Marius Command Center — Handoff Doc"
Cohesion: 0.17
Nodes (11): 2026-09-18/19 — Video generation stall, three independent root causes, 2026-09-19 — Trend grounding was completely dead since creation, 2026-09-21 — Agnes create-task ReadTimeout crash fixed; declutter, Current `scripts/` files (2026-09-21, confirmed live via a clone of `main`), Marius Command Center — Handoff Doc, Older history (pre-2026-09-18, unverified against current live state —, Pipeline, Session log (most recent first — keep this section, don't delete old (+3 more)

### Community 16 - "Marius Playbook (rarely changes — read alongside STATUS.md)"
Cohesion: 0.20
Nodes (9): Database (Supabase table "scripts"), Database (Supabase table "topics"), GitHub Actions secrets currently set, Known gotchas already solved - do not rediscover these, Marius Playbook (rarely changes — read alongside STATUS.md), Pipeline order, Remaining stages to build, Standing communication rules (+1 more)

### Community 17 - "HANDOFF 2026-10-25: Kaggle video fallback for Tiny Lawn Tales (repo adrian001234/upgraded-journey)"
Cohesion: 0.29
Nodes (6): Decision (Zia, 2026-10-25), HANDOFF 2026-10-25: Kaggle video fallback for Tiny Lawn Tales (repo adrian001234/upgraded-journey), Next steps (one at a time), Plan, Secrets, Verified live on 2026-10-25

### Community 18 - "Kaggle free-GPU video test: decision notes"
Cohesion: 0.29
Nodes (6): Decision, Kaggle free-GPU video test: decision notes, Next steps, Requirements and open points, Results, Where things are

### Community 19 - "Debugging Methodology — Mandatory for Every AI Agent Working on Atlas Frame Pipelines"
Cohesion: 0.33
Nodes (5): Debugging Methodology — Mandatory for Every AI Agent Working on Atlas Frame Pipelines, Standing priority, The process, in order, every time, The rule, stated plainly, What this looked like in practice (2026-08-18 Nova case study)

### Community 20 - "Marius Command Center — AI Operating Standards"
Cohesion: 0.40
Nodes (4): Before ending any session, Marius Command Center — AI Operating Standards, Standing behavioral rules, The three living docs in this repo — know the difference

### Community 21 - "REPO ACCESS RULE (set by Zia, 2026-10-25). READ THIS BEFORE ANY GITHUB ACTION."
Cohesion: 0.29
Nodes (6): Never touch these, for any reason, REPO ACCESS RULE (set by Zia, 2026-10-25). READ THIS BEFORE ANY GITHUB ACTION., Use only these repos, Voice-dictation garbles Zia uses, What this changes in practice, Why (verified against the GitHub API on 2026-10-25)

### Community 23 - "re"
Cohesion: 0.11
Nodes (17): split_narration_into_chunks(), _ask_gemini_for_titles(), lint(), optimize_title(), _words(), check_b2_key_alive(), check_stalled_scripts(), check_url_alive() (+9 more)

### Community 24 - "generate_codemap.py"
Cohesion: 0.24
Nodes (8): build_codemap(), CallCollector, extract_env_vars(), extract_tables(), find_py_files(), get_docstring_first_line(), main(), process_file()

### Community 25 - "HANDOFF 2026-11-10 (end of session): Kaggle AI clips for Marius"
Cohesion: 0.33
Nodes (5): Files (all on main, compile-checked), HANDOFF 2026-11-10 (end of session): Kaggle AI clips for Marius, Next steps, in order, NOT verified (check first, live), Secrets (names only, Claude cannot read them)

### Community 26 - "assembly_stage.py"
Cohesion: 0.12
Nodes (18): apply_safety_limiter(), assemble_final_video(), build_audio_mix(), build_caption_clip(), build_caption_clips(), compute_shot_start_times(), compute_target_bitrate(), download_file() (+10 more)

### Community 28 - "HANDOFF 2026-11-11 (Marius only): Kaggle clips, where it stands"
Cohesion: 0.25
Nodes (7): Fix in progress (this session), HANDOFF 2026-11-11 (Marius only): Kaggle clips, where it stands, Rules, State of repo (verified by direct read), Still open, What fails (live data, 2026-11-11), What works (proven)

## Knowledge Gaps
- **68 isolated node(s):** `NEXT PROFILE START HERE`, `What happened 2026-11-10 to 2026-11-12 (verified live unless marked)`, `Why the first video was bad (measured on the live data)`, `Decisions Zia stated (2026-11-12)`, `What changed in PART 6` (+63 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 245 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `process_script()` connect `time` to `kaggle_clips.py`, `os`, `storage_b2.py`, `HANDOFF 2026-11-10 (end of session): Kaggle AI clips for Marius`, `assembly_stage.py`, `HANDOFF 2026-11-11 (Marius only): Kaggle clips, where it stands`?**
  _High betweenness centrality (0.047) - this node is a cross-community bridge._
- **What connects `NEXT PROFILE START HERE`, `What happened 2026-11-10 to 2026-11-12 (verified live unless marked)`, `Why the first video was bad (measured on the live data)` to the rest of the system?**
  _68 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `llm_client.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06954887218045112 - nodes in this community are weakly interconnected._
- **Why does `build_agnes_prompt()` connect `build_agnes_prompt` to `time`, `kaggle_clips.py`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._
- **Should `time` be split into smaller, more focused modules?**
  _Cohesion score 0.07834101382488479 - nodes in this community are weakly interconnected._
- **Why does `retryable_request()` connect `time` to `llm_client.py`, `requests`, `kaggle_clips.py`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Should `kaggle_clips.py` be split into smaller, more focused modules?**
  _Cohesion score 0.06810035842293907 - nodes in this community are weakly interconnected._