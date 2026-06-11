# KT Project File Map

This folder is the working home for the KT copilot and OCGCore training work.

Project root:

```text
/Users/remark/Documents/游戏王/KT
```

## Status Documents

- `PROGRESS_SUMMARY.md`: current progress, completed work, known gaps, verification results, and next-step direction.
- `SL_POLICY_V1_REPORT.md`: first supervised semantic policy training report and metrics.
- `COMBO_DUEL_V1_REPORT.md`: combo-first executable policy report and mirror-duel results.
- `REPLAY_TAPE_V1_REPORT.md`: lossless replay-tape report for reproducing OCGCore self-play duels before YRP2/YRP3D export.
- `PROJECT_FILES.md`: this file map.
- `kt_ocgcore_env/README.md`: runnable commands and scope for the OCGCore training environment.
- `README.md`: original project notes.
- `KT_Copilot.md`: early copilot planning notes.

## Current Core Environment

- `kt_ocgcore_env/core.py`: ctypes OCGCore bridge; loads the card database and Lua scripts from MyCardLibrary.
- `kt_ocgcore_env/env.py`: resettable duel environment with field counts, observations, and safe fallback responses.
- `kt_ocgcore_env/legal_action_mapper.py`: parses OCGCore selector packets into stable legal actions.
- `kt_ocgcore_env/state_query.py`: queries visible hand/field/grave/removed/extra snapshots.
- `kt_ocgcore_env/constants.py`: OCGCore constants used by the environment.
- `kt_ocgcore_env/deck.py`: legacy hand-written KT deck constants kept for older smoke tests.
- `kt_ocgcore_env/ydk_loader.py`: loads local `.ydk` deck files and builds fixed opening-hand deck orders.
- `kt_ocgcore_env/fixed_scenario.py`: runs fixed KT mirror handtrap scenarios from the YGOPro2 `杀手.ydk` deck.
- `kt_ocgcore_env/combo_duel.py`: combo-first mirror duel runner; both players draw five and play until `MSG_WIN` or step cap.
- `kt_ocgcore_env/replay_tape.py`: records exact OCGCore init state and response tape, then verifies deterministic replay.
- `kt_ocgcore_env/smoke_test.py`: quick environment smoke checks.

## Knowledge And Semantics

- `build_alphakt_kb.py`: single source generator for machine-readable alphaKT knowledge.
- `build_trajectory_corpus.py`: builds the trajectory corpus for supervised policy training.
- `alphakt_kb/`: generated JSON knowledge modules for cards, rewards, handtraps, priors, examples, and selector semantics.
- `alphakt_kb/trajectory_corpus.jsonl`: 588 trajectory corpus records used for SL policy data.
- `alphakt_kb/trajectory_corpus_meta.json`: corpus summary metadata.
- `alphakt_kb/load_kb.py`: validates the generated knowledge modules.
- `kt_ocgcore_env/alphakt_knowledge.py`: adapter that loads `alphakt_kb/` for training env semantics and rewards.
- `kt_ocgcore_env/card_taxonomy.py`: KT card roles and tags shared by semantic labels and rewards.
- `kt_ocgcore_env/action_semantics.py`: adds action family, intent, risk, and interaction labels to JSONL logs.
- `kt_ocgcore_env/reward_model.py`: adds a first inspectable reward sketch to episode logs.

## Logging And Reports

- `kt_ocgcore_env/episode_logger.py`: writes JSONL transitions for training data.
- `kt_ocgcore_env/log_report.py`: summarizes selector/action coverage for JSONL logs.
- `training_runs/fixed_killer_handtrap.jsonl`: fixed mirror handtrap scenario, raw transitions.
- `training_runs/fixed_killer_handtrap_semantic.jsonl`: semantic labels for the fixed scenario.
- `training_runs/fixed_killer_handtrap_semantic_scored.jsonl`: semantic reward output for the fixed scenario.
- `training_runs/full_duel_killer_handtrap.jsonl`: full-duel attempt with the current scripted policy; reached the step cap without a winner.
- `training_runs/combo_duel_seed*.jsonl`: combo-first random-opening mirror duel logs.
- `training_runs/combo_duel_seed42.replay_tape.json`: verified replay tape for reproducing the seed 42 combo duel.
- `training_runs/random_seed*_*.jsonl`, `training_runs/safe_seed1_selectors.jsonl`, `training_runs/smoke_seed1*.jsonl`, `training_runs/state_query_smoke.jsonl`: earlier smoke/random policy logs.

## SL Policy v1

- `sl_policy/`: stdlib-only semantic SL policy package.
- `sl_policy/dataset.py`: expands trajectory records into step-level training samples and features.
- `sl_policy/model.py`: dependency-free Multinomial Naive Bayes policy.
- `sl_policy/train.py`: training/evaluation CLI.
- `sl_policy/predict.py`: prediction inspection CLI.
- `sl_policy/README.md`: usage notes for the semantic policy.
- `sl_policy_runs/v1_p0_win/semantic_nb_policy.json`: first trained policy model.
- `sl_policy_runs/v1_p0_win/report.json`: machine-readable metrics.
- `sl_policy_runs/v1_p0_win/expanded_samples.jsonl`: expanded step-level samples for inspection.

## Replay And Imported References

- `KT_raw_files/`: raw YGO replay files.
- `KT_raw_files.zip`: archive copy of the raw replay files.
- `tools/yrp3d_parser.py`: local YRP3D decoder copy.
- `tools/extract_yrp2_from_yrp3d_prx.py`: extracts embedded `yrp2` duels from `YRP3DPRX` `.yrp3d.raw` files.
- `tools/export_replay_tape_to_yrp.py`: exports a verified replay tape to `.yrp2` and optional `YRP3DPRX` `.yrp3d.raw`.
- `tools/convert_yrp2_to_yrp1.py`: converts `.yrp2` blobs to old-style `yrp1` `.yrp` files by preserving the compressed duel payload and writing the single-seed field.
- `tools/verify_yrp2_exact.py`: exact OCGCore verifier for exported synthetic `.yrp` / `.yrp2` files.
- `tools/render_replay_action_flow.py`: renders replay tape plus replay log into full action-flow Markdown and CSV files.
- `tools/yrp_engine.py`: ctypes OCGCore replay runner reference.
- `tools/yrp_replay_log.py`: detailed replay logger and SELECT packet parsing reference.
- `sample_replays/yrp3d_v1/`: sampled raw `.yrp3d.raw` files plus extracted `yrp2` duels and manifest.

The original helper copies under `/Users/remark/` were left untouched.

## Structured Replay Data

- `kt_split/`: exported action streams, interruption labels, state-machine drafts, route summaries, and knowledge datasets.
- `kt_structured/`: structured replay feature tables such as expansion lines, interrupt logs, and turn-one sequences.
- `模仿学习.Rmd`: early imitation-learning notebook/work notes.

Important source data inside `kt_split/` includes:

- `先攻_无干扰.csv`
- `先攻_有干扰.csv`
- `后攻_胜.csv`
- `后攻_负.csv`
- `interruption_case_dataset.jsonl`
- `kt_final_kb.json`
- `kt_copilot_kb.json`
- `kt_decision_state_machine.yaml`

## Earlier Planner And Design Files

- `kt_copilot.py`: early copilot prototype.
- `kt_otm_planner.py`: early opening/route planner prototype.
- `counterfactual_route_evaluator.py`: early counterfactual route evaluator.
- `backtest_30.py`: early backtest helper.
- `benchmark_full.py`: early benchmark helper.
- `stage0_hand_recognition_design.md`: hand-recognition design.
- `stage1_startup_planning_design.md`: startup planning design.
- `risk_evaluator_design.md`: risk evaluator design.
- `ygo_rules.md`: local rules notes.
- `hand_profile_schema.yaml`: hand profile schema.
- `hand_recognition_rules.yaml`: hand recognition rules.
- `decklist.md`: early card list reference. Current fixed simulation uses the YGOPro2 `杀手.ydk` file instead.

## External Runtime Inputs

These files are not copied into the project folder but are read by the environment:

- `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/deck/杀手.ydk`
- `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/cdb/cards.cdb`
- `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/script`
- `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/expansions/script`
- `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/YGOPro2.app/Contents/PlugIns/libocgcore.bundle`
- `/Users/remark/ygopro-core/build/libocgcore.dylib`

## Generated Or Disposable Files

- `alphakt_kb/*.json`: generated from `build_alphakt_kb.py`; regenerate after changing the knowledge source.
- `training_runs/*.jsonl`: generated experiment logs; keep the fixed scenario logs as reference baselines.
- `__pycache__/` and `.DS_Store`: disposable local cache/OS files, not project source.
