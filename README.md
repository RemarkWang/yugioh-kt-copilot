# yugioh-kt-copilot

> A play-decision Copilot for the Yu-Gi-Oh! **Killer Tune (KT)** archetype — a hybrid AI agent that combines **finite-state machines**, **decision trees**, **behavior trees** and **retrieval-augmented knowledge** to plan Turn-1 openings, evaluate routes, and execute combos under uncertainty.

Built on 593 real-match imitation-learning data. Architecturally inspired by AlphaGo — but applied to a card game where the state space is **deeper, less symmetric, and dense with adversarial reads**.

## Why this exists

Yu-Gi-Oh! is famously information-dense. A first-turn KT opening involves:

- A hand of 5 cards from a 40-card deck → ~658,000 possible hands
- Per-card decision: starter / support / brick / dual-use / handtrap
- Multi-path combo routes (A→F) with different terminal boards
- Adversarial opponent handtraps that must be played around *in advance*

LLMs by themselves do poorly on this — too much hidden structure, not enough natural-language signal, and the wrong inductive bias. The system here treats the problem as it actually is: **a structured planning problem with retrieval**.

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  FSM (5 stages)  0 → 1 → 2 → 3 → 4                           │
│  ┌──────────────────────────────────────────────────────────┐│
│  │  Per-stage:                                              ││
│  │    • Decision Tree   → enumerate reachable goals + risks ││
│  │    • Behavior Tree   → goal-directed action selection    ││
│  │    • Risk Evaluator  → which handtraps to pre-empt       ││
│  └──────────────────────────────────────────────────────────┘│
│                          ↕                                   │
│  Knowledge Base (retrieval):                                 │
│    • decklist.md    — card-by-card effects                   │
│    • ygo_rules.md   — Spell Speed, chains, timings           │
│    • RAG corpus     — 593 first-turn opening cases           │
└──────────────────────────────────────────────────────────────┘
```

### The 5-stage state machine

| Stage | Role | Key idea |
|---|---|---|
| **0 Hand Recognition** | Classify each of the 5 cards | `engine` (starter / support / brick) + `non-engine` (handtraps / generic / board-breakers) + dual-use detection |
| **1 Startup Planning** | Plan a path to OTM (One-Turn Match) | Decision tree (paths A-F reachability) + risk evaluator (which handtraps to play around) |
| **2 Hub Transit** | Synthesis → first search | ⚠️ **Conditionally skipped** if hub negation (灰流) makes hub valueless — system reroutes directly to Stage 3 |
| **3 Terminal Build** | Construct end-board | Behavior tree, terminals scaled by remaining resources, must include 再混音手 protection |
| **4 Closing** | Set protection, hold handtraps | Opponent-turn resource accounting counts only SS2/SS3 |

This isn't just a flowchart — every transition has **fallback handling** for opponent interruptions, and every "execute" step is backed by a retrieved combo from the knowledge base.

## What's in this repo

| Path | What it is |
|---|---|
| [src/kt_copilot.py](src/kt_copilot.py) | Main entry point — runs the full 5-stage pipeline |
| [src/kt_otm_planner.py](src/kt_otm_planner.py) | Stage 1-2 planner: DT + BT + risk evaluator combined |
| [src/build_alphakt_kb.py](src/build_alphakt_kb.py) | Build the AlphaKT knowledge base from match traces |
| [src/build_trajectory_corpus.py](src/build_trajectory_corpus.py) | Turn raw replays into structured trajectory corpora |
| [src/backtest_30.py](src/backtest_30.py) | Backtest framework: rerun decisions over historical matches |
| [src/benchmark_full.py](src/benchmark_full.py) | Full benchmark suite for action-level accuracy |
| [src/counterfactual_route_evaluator.py](src/counterfactual_route_evaluator.py) | "What if we'd taken route X instead" evaluator |
| [rag/](rag/) | RAG corpus builders for first-turn openings, route cases, sixth-draw reconstruction |
| [config/](config/) | Hand-recognition rules + hand-profile schema (YAML) |
| [docs/designs/](docs/designs/) | Full design documents for Stage 0, Stage 1, risk evaluator |
| [docs/cards_and_rules/](docs/cards_and_rules/) | Card-effect dictionary, YGO rules, KT-specific knowledge book |
| [docs/reports/](docs/reports/) | Progress reports across milestones (Combo Duel v1, SL Policy v1, etc.) |

## Quick start

The system depends on a YGOPro engine and the user's own match data, neither of which are shipped here (see "Data and dependencies" below).

```bash
# Run the Copilot on the built-in example hand
python3 src/kt_copilot.py

# Run on a specific hand
python3 src/kt_copilot.py 唱片师 旋钮手 灰流丽 削波手 混音手

# Use as a library
from src.kt_copilot import run
result = run(["唱片师", "旋钮手", "灰流丽", "削波手", "混音手"])
```

## Reading the design

If you only have 10 minutes, read in this order:

1. [docs/overview.md](docs/overview.md) — the project map
2. [docs/designs/stage0_hand_recognition_design.md](docs/designs/stage0_hand_recognition_design.md) — how a hand becomes a structured profile
3. [docs/designs/stage1_startup_planning_design.md](docs/designs/stage1_startup_planning_design.md) — the planner architecture
4. [docs/designs/risk_evaluator_design.md](docs/designs/risk_evaluator_design.md) — adversarial reasoning
5. [docs/reports/progress_summary.md](docs/reports/progress_summary.md) — current status & next steps

## Data and dependencies

This repo contains **code and design documents**. It does **not** ship:

| Dependency | Source |
|---|---|
| Card database (`cards.cdb`) | [YGOPro / MyCardLibrary](https://github.com/mycard) |
| OCG core engine | [Fluorohydride/ygopro-core](https://github.com/Fluorohydride/ygopro-core) |
| Replay parsers (`yrp` / `yrp3d`) | [RemarkWang/yrp-parser](https://github.com/RemarkWang/yrp-parser) |
| Training data | Personal 593+ match corpus (not distributed) |
| SL policy weights | Trained locally, not distributed |

Scripts contain hard-coded paths to my local data layout (`~/Downloads/kt_split/`). To run elsewhere, edit the path constants near the top of each script, or set them via environment variables.

## Project status

Actively developed. Current milestones:

- ✅ State-machine + decision tree + behavior tree (Stage 0-4) end-to-end runnable
- ✅ Knowledge base retrieval over 593-match corpus
- ✅ SL policy v1 trained — see `docs/reports/sl_policy_v1.md`
- ✅ Combo Duel v1: bot-vs-bot mirror matches under OCGCore rules
- 🔄 Replay tape v1: full trajectory replay + rendering
- 🔄 AlphaGo-style self-play training loop (in progress)

## Related repositories

- [RemarkWang/yrp-parser](https://github.com/RemarkWang/yrp-parser) — Replay file format parsers; the data infrastructure layer this project sits on

## License

[MIT](LICENSE) — Tairan Wang, 2026.

Card names, card effects and game rules belong to Konami. This project does not redistribute any copyrighted card data or game-engine code.
