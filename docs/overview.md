# KT 目录说明书

KT/ 是 **杀手级调整曲（KT）卡组先攻 T1 展开规划系统** 的工作目录。系统的理论与工作流见 [README.md](README.md)，本文专门讲**每个子目录放什么、怎么用**。

## 顶层一览

| 目录 | 一句话 |
|---|---|
| [README.md](README.md) | 系统理论导读：状态机 + 决策树 + 行为树 + 知识书 |
| [说明书.md](说明书.md) | 本文，目录功能索引 |
| [文档/](文档/) | 所有 Markdown 设计文档（规则书、设计方案、进度报告） |
| [脚本/](脚本/) | 主入口脚本：copilot 运行、回测、知识书生成 |
| [配置/](配置/) | Stage 0 手牌识别用的 YAML（卡分类表、输出 schema） |
| [数据/](数据/) | 数据中台：原始 → 结构化 → 知识库 → 可视化 |
| [RAG/](RAG/) | 检索增强：把对局数据切成 case，给 LLM/SL 模型消费 |
| [训练/](训练/) | SL policy 模型 + 训练运行日志 |
| [环境/](环境/) | OCGCore 训练环境（可重置 KT mirror、legal action、状态快照） |
| [工具/](工具/) | 解析 / 转换 / 渲染 yrp 录像的离线工具 |
| [样本/](样本/) | 解析工具的测试样本（小批 yrp3d） |

---

## 三条 AI 学习路径地图

KT 的 AI 学习目前同时推进三条路径，所有目录都可以按这三条路径重新聚合查看。

### 路径 1：状态机 + 行为树

**当前主线**，已跑通可直接调用。

| 角色 | 位置 |
|---|---|
| FSM / DT / BT / 风险评估引擎 | [脚本/kt_otm_planner.py](脚本/kt_otm_planner.py)（`recognize`、`decision_tree`、`assess_risk`、`behavior_tree`、`build_terminals`、`stage4_closing`、`plan_searches`） |
| 主入口（Stage 0→4 串接） | [脚本/kt_copilot.py](脚本/kt_copilot.py) |
| 回测与对照 | [脚本/backtest_30.py](脚本/backtest_30.py)、[benchmark_full.py](脚本/benchmark_full.py)、[counterfactual_route_evaluator.py](脚本/counterfactual_route_evaluator.py) |
| Stage 0 分类规则（外置可改） | [配置/hand_recognition_rules.yaml](配置/hand_recognition_rules.yaml)、[hand_profile_schema.yaml](配置/hand_profile_schema.yaml) |
| 设计文档 | [文档/设计方案/](文档/设计方案/)（stage0/stage1/risk_evaluator） |
| 人类知识书（行为树检索时引用） | [文档/卡组与规则/decklist.md](文档/卡组与规则/decklist.md)、[ygo_rules.md](文档/卡组与规则/ygo_rules.md) |

### 路径 2：模仿学习 + 强化学习

SL 已有 v1 baseline；RL 在 OCGCore 环境层搭脚手架阶段。

**SL（模仿学习）**

| 角色 | 位置 |
|---|---|
| 模型代码 | [训练/sl_policy/](训练/sl_policy/)（`dataset.py`、`model.py`、`train.py`、`predict.py`，MultinomialNB baseline，预测 `action.type \| card \| meaning \| target` 语义标签） |
| 训练语料生成 | [脚本/build_trajectory_corpus.py](脚本/build_trajectory_corpus.py) → `数据/知识库/alphakt_kb/trajectory_corpus.jsonl` |
| 原始数据集 | [数据/结构化/kt_split/](数据/结构化/)（593 局先攻样本） |
| 训练 checkpoint | [训练/sl_policy_runs/v1_p0_win/](训练/sl_policy_runs/) |
| 训练运行日志 | [训练/training_runs/](训练/training_runs/) |
| 报告 | [文档/报告与进度/SL_POLICY_V1_REPORT.md](文档/报告与进度/SL_POLICY_V1_REPORT.md)、[SL_TRAINING_MATERIALS.md](文档/报告与进度/SL_TRAINING_MATERIALS.md) |

**RL（强化学习环境）**

| 角色 | 位置 |
|---|---|
| 环境总包 | [环境/kt_ocgcore_env/](环境/kt_ocgcore_env/) |
| 核心环境 | `env.py`、`core.py`（加载 libocgcore、可重置 KT mirror） |
| 动作空间 | `legal_action_mapper.py`、`action_semantics.py`、`card_taxonomy.py` |
| 状态接口 | `state_query.py`、`episode_logger.py`、`log_report.py` |
| 奖励 | `reward_model.py` |
| 自对弈 | `combo_duel.py`、`replay_tape.py`、`fixed_scenario.py` |
| 烟雾测试 | `smoke_test.py` |
| 机器知识书（SL/RL/MCTS 共用） | [数据/知识库/alphakt_kb/](数据/知识库/) — 9 个 JSON 模块 |
| 知识书生成器 | [脚本/build_alphakt_kb.py](脚本/build_alphakt_kb.py) |
| 报告 | [文档/报告与进度/COMBO_DUEL_V1_REPORT.md](文档/报告与进度/COMBO_DUEL_V1_REPORT.md)、[REPLAY_TAPE_V1_REPORT.md](文档/报告与进度/REPLAY_TAPE_V1_REPORT.md) |

### 路径 3：RAG（检索增强）

全部集中在 [RAG/](RAG/) 一个目录，按 case 类型组织。

| case 类型 | 构建脚本 | 产物 | 报告 |
|---|---|---|---|
| 先攻 T1 手牌状态 | `build_first_own_turn_hand_state.py` | `first_own_turn_hand_state.jsonl` | `first_own_turn_hand_state_report.md` |
| 先攻 T1 路径 case | `build_first_own_turn_route_cases.py` | `first_own_turn_route_cases.jsonl` + `first_own_turn_route_embedding_chunks.jsonl` | `first_own_turn_route_cases_report.md` |
| 整局 case（迭代至 v0.3） | `build_whole_game_cases.py` | `whole_game_cases.jsonl`、`whole_game_cases_v0_2.jsonl`、`whole_game_cases_v0_3.jsonl` + 三份 embedding chunks | `whole_game_cases_report.md` |
| 规则检索路径样本 | `rule_search_route_cases.py` | 多份 `rule_search_*_sample.jsonl/md`（先攻 / 后攻 / 强样本 / win route） | `rule_search_validation_report.md` |
| 第 6 抽重建 | `reconstruct_sixth_draws.py` | `sixth_draw_reconstruction.jsonl` | `sixth_draw_reconstruction_report.md` |

### 三条路径的依赖关系

```
路径1 (FSM+BT)  ← 由人类知识书 decklist.md / ygo_rules.md 驱动
                  ↓
路径2 (SL+RL)   ← 训练数据来自 数据/结构化/kt_split/（即路径1 模仿学习的原始 593 局）
                ← 机器知识书 alphakt_kb/ 是 SL / RL / MCTS 共用的 ground truth
                  ↓
路径3 (RAG)     ← case 全部来自 数据/结构化/ 的对局，给 LLM 检索 / 给 SL 当辅助 prior
```

底层数据是同一份（[数据/结构化/](数据/结构化/)），三条路径都在上层消费它，所以底层数据改动会同时影响三条路径。

---

## 文档/

设计与说明，分三类：

- **卡组与规则/** — 知识书层
  - `decklist.md`：KT 卡表 + 完整效果速查 + Combo 库
  - `ygo_rules.md`：咒文速度 SS1/2/3、效果类型、连锁、KT 卡速度表
  - `KT_Copilot.md`、`KT知识书.md`：系统对外说明
- **设计方案/** — 各 stage 的设计稿
  - `stage0_hand_recognition_design.md`：Stage 0 四步流水线 + 打分
  - `stage1_startup_planning_design.md`：Stage 1 状态机 + S1.3 留空说明
  - `risk_evaluator_design.md`：风险评估三因子（暴露 × 致命 × 不可恢复）
- **报告与进度/** — 阶段性产出
  - `PROGRESS_SUMMARY.md`：项目进度
  - `PROJECT_FILES.md`：旧版项目文件地图
  - `SL_TRAINING_MATERIALS.md` / `SL_POLICY_V1_REPORT.md`：SL policy 训练 & 评测
  - `COMBO_DUEL_V1_REPORT.md`：combo duel 评测
  - `REPLAY_TAPE_V1_REPORT.md`：replay tape 实验

## 脚本/

**主入口都在这里**：

| 文件 | 用途 |
|---|---|
| `kt_copilot.py` | **主脚本**：跑全流程 Stage 0→4，CLI 接受 5 张开手 |
| `kt_otm_planner.py` | OTM 规划引擎：Stage 0–4 所有函数 + 速度表 |
| `backtest_30.py` | 30 局批量回测，对照真实样本 |
| `benchmark_full.py` | 全量基准测试 |
| `build_alphakt_kb.py` | 重新生成 `数据/知识库/alphakt_kb/` 下所有 JSON |
| `build_back_attack_corpus.py` | 后攻样本语料构建 |
| `build_trajectory_corpus.py` | 轨迹语料构建（喂训练用） |
| `counterfactual_route_evaluator.py` | 反事实路径评估 |
| `模仿学习.Rmd` | 早期模仿学习的 R 笔记本 |

运行示例：

```bash
python3 脚本/kt_copilot.py                       # 内置示例
python3 脚本/kt_copilot.py 卡1 卡2 卡3 卡4 卡5    # 指定开手
python3 脚本/backtest_30.py                      # 30 局批量回测
python3 脚本/build_alphakt_kb.py                 # 重建机器知识书
```

## 配置/

Stage 0（手牌识别）用的两份 YAML：

- `hand_profile_schema.yaml`：Stage 0 输出结构（hand_profile 的字段约定）
- `hand_recognition_rules.yaml`：卡分类表 + 流水线规则（哪些卡算 starter / handtrap / dual_use 等）

修改这两份文件就能调整识别行为，无需改代码。

## 数据/

数据管线，从原始到可消费：

| 子目录 | 内容 |
|---|---|
| **原始/** | `KT_raw_files/` + zip：未处理的 yrp 录像 |
| **csv处理后/** | 解析录像后的 csv：`KT动作流.csv`、`KT对局数据集.csv`、`KT_enriched_500.csv` 等 |
| **结构化/** | `kt_split/`（593 局先攻样本，模仿学习核心数据集）、`kt_structured/`（标准化中间产物） |
| **知识库/** | `alphakt_kb/` — 给 alphaKT（SL policy / RL / MCTS）消费的 9 个模块 JSON：cards / action_space / synchro_recipes / reward_spec / search_priors / handtrap_model / combo_priors / stages / index + `load_kb.py` |
| **可视化/** | 静态图表（如 `KT后攻手坑胜率.png`） |

> 修订机器知识：只改 [脚本/build_alphakt_kb.py](脚本/build_alphakt_kb.py)，重跑即可重建 `数据/知识库/alphakt_kb/` 全部 JSON。

## RAG/

把对局数据切成结构化 case，喂给 LLM 检索或 SL 训练。

**case 构建脚本**：
- `build_first_own_turn_hand_state.py` → `first_own_turn_hand_state.jsonl` + report
- `build_first_own_turn_route_cases.py` → `first_own_turn_route_cases.jsonl` + embedding chunks
- `build_whole_game_cases.py` → `whole_game_cases.jsonl`（含 v0_2 / v0_3 迭代版）+ embedding chunks
- `rule_search_route_cases.py` → 多份 `rule_search_*_sample.jsonl/md`（先攻样本、后攻样本、强样本、win route 样本）
- `reconstruct_sixth_draws.py` → `sixth_draw_reconstruction.jsonl`（第 6 抽重建）

**报告**：
- `rule_search_validation_report.md`、`whole_game_cases_report.md`、`first_own_turn_route_cases_report.md` 等

## 训练/

SL policy（监督学习策略）模型：

| 子目录 | 内容 |
|---|---|
| `sl_policy/` | 模型代码：`dataset.py`、`model.py`、`train.py`、`predict.py` + README |
| `sl_policy_runs/` | 训练产物：`v1_p0_win/`（v1 模型 p0_win 任务的 checkpoint） |
| `training_runs/` | 训练/评测运行日志：40 个 `combo_duel_seed*.jsonl`、`random_seed*_semantic_scored.jsonl` 等 |

## 环境/

`kt_ocgcore_env/` — 基于 OCGCore 的 **KT mirror 训练环境**（KT vs KT 自我对弈用）：

- `env.py` / `core.py` — 环境主类，可 reset
- `legal_action_mapper.py` — 合法动作映射
- `state_query.py` — 状态快照接口
- `episode_logger.py` — 对局日志记录
- `action_semantics.py` — 动作语义化
- `reward_model.py` — 奖励函数
- `combo_duel.py` — combo duel 模式
- `replay_tape.py` — replay 录制/回放
- `fixed_scenario.py` — 固定场景测试
- `card_taxonomy.py` / `deck.py` / `ydk_loader.py` — 卡组加载
- `smoke_test.py` — 烟雾测试

烟雾测试：

```bash
python3 -m 环境.kt_ocgcore_env.smoke_test --seed 1 --steps 2 --actions --state
python3 -m 环境.kt_ocgcore_env.episode_logger --seed 1 --episodes 1 --steps 3 --policy safe --out 训练/training_runs/state_query_smoke.jsonl
```

## 工具/

离线工具，处理 yrp 录像格式：

| 文件 | 用途 |
|---|---|
| `yrp_engine.py` | 跑 yrp，得到胜负 |
| `yrp_replay_log.py` | 生成完整回合日志 |
| `yrp3d_parser.py` | 解析 yrp3d 观战流（spectator） |
| `extract_yrp2_from_yrp3d_prx.py` | 从 yrp3d 抽取嵌入的 yrp2 |
| `convert_yrp2_to_yrp1.py` | yrp2 → yrp1 转换 |
| `verify_yrp2_exact.py` | yrp2 文件精确校验 |
| `export_replay_tape_to_yrp.py` | replay tape 导出回 yrp |
| `render_replay_action_flow.py` | 把对局动作流渲染成可读格式 |

## 样本/

`yrp3d_v1/` — yrp3d 解析工具的小批测试样本：

- `manifest.json` — 样本清单
- `sample01_0517_125934.yrp3d.raw` 等 .raw 原始数据
- `extracted_yrp2/` — 抽取后的 yrp2 文件
- `README.md` — 样本来源说明
