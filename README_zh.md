# KT Copilot — 模型与工作流解说

> 杀手级调整曲(KT)卡组**先攻 T1 展开规划系统**。基于 kt_split **593 局真实对局**模仿学习，
> 把"看牌→展开→建场→收尾"形式化为可运行的决策模型。本文是整套系统的导读。

---

## 1. 系统目标

输入一手 5 张先攻开手，输出一条**可解释的展开规划**：识别牌性 → 规划启动 → 做中枢 → 建终端 → 收尾，
并在每一步给出**风险评估、检索决策、见招拆招对策**。核心追求:**保底再混音手(韧性) + 锁缚龙否定，尽量做大**。

---

## 2. 整体架构(三层 + 知识书)

| 层 | 用什么 | 负责 |
|---|---|---|
| 宏观 | **状态机 FSM** | 5 步阶段转移(0→1→2→3→4) |
| 阶段内·判断 | **决策树 DT** | check「目标有哪几条路可达」+ 抗干扰标签 |
| 阶段内·执行 | **行为树 BT** | 目标导向达成(从终点倒推)，被打断 fallback |
| 数据 | **知识书** | combo 库 / 卡效果 / 咒文速度 检索(decklist.md、ygo_rules.md) |

```
FSM(0→1→2→3→4) → DT(算可达+风险) → BT(从终点倒推落子) → 检索知识书(选具体 combo)
```

---

## 3. 五步状态机(0-1-2-3-4)

| Stage | 职责 | 工具 | 关键点 |
|---|---|---|---|
| **0 手牌识别** | 认清每张牌性质 → hand_profile | recognize() | engine(starter/support/brick) + non-engine(手坑/护航/泛用/解场) + density + dual_use |
| **1 启动规划** | 规划到做出 OTM、选首动、care 手坑 | 决策树 + 风险评估 + 行为树 | 首动选高分 starter；路径 A~F 可达性；提前 care 手坑 |
| **2 转入中枢** | 同调召唤 OTM + ①检索 | 行为树 + 以终为始检索 | **⚠️ 非必经**：检索被封(小丑/灰流否搜)→OTM 无价值→**绕过中枢直接 Stage3** |
| **3 构建终端** | 见招拆招做终端 | 行为树 + 决策树(见招拆招) | **必含再混音手**，按资源深度尽量做大；中枢后不公式化 |
| **4 最后收尾** | set 护航、留守手坑、检查终盘 | stage4_closing() | 对方回合资源**只数 SS2/SS3** |

---

## 4. 核心模块

### 4.1 Stage 0 手牌识别
- **engine**：starter(能启动，按 593 局首动率打分:同调超车0.95>唱片师0.85>旋钮手0.80>提示员0.78>混音手0.70>KT同调0.65) / support(削波手·点唱机) / brick(复数同名NS冲突等)。
- **non-engine**：handtrap / protection / generic_support / board_breaker。
- **dual_use**：灰流丽/幽鬼兔/屋敷童/效果遮蒙者/调和/PSY-γ — 既手坑又可作系统外素材。

### 4.2 决策树 — OTM 可达路径(A~F)
| 路径 | 素材 | 特点 |
|---|---|---|
| A | 3星KT + 旋钮手(1) | 主流，不碰卡组 |
| B | starter①搜素材 | 碰卡组(吃灰流丽) |
| C | 2星 + 2星(混音手+削波手) | — |
| E | 3星KT + 手卡Lv1调整(HAND_SYNCHRO) | 过坑线，仅作 backup |
| F | 旋钮手①召唤手卡系统外Lv3(屋敷童等) | 不碰卡组、不需 bridge |
| D | 提示员 bridge 拉系统外 | 唯一能从卡组调度系统外 |

### 4.3 风险评估器(三因子)
```
Risk = Exposure(暴露度) × Lethality(致命度) × (1 − Recoverability(可恢复性))
```
- Exposure = 动作类型暴露率 × 阶段系数 × 机制射程(391 局命中手坑数据)。
- Lethality 分层:启动层効果遮蒙者最致命(0.78)、灰流丽 0.38；终端层 KT 韧性强(~0.2)。
- Recoverability = HAND_SYNCHRO 手卡调整 +0.4 / 提示员 bridge +0.2 / 护航盖牌 +0.3 / PSY +0.3。
- 输出 🟢低/🟡中/🔴高 + 主要威胁手坑 + 过坑手段。

### 4.4 行为树 + 以终为始检索
- **从终点思考**：先定终端(保底再混音手 + 做大锁缚龙/红印鉴)，**倒推**每个检索点(OTM①/旋钮手②/点唱机③/KT同调①)拿什么。
- OTM① 只能拿 1 张 → 优先拿**无替代检索源**的缺件(混音手可由同调超车补 → OTM①改拿提示员配锁缚龙)。
- 素材分配明确:提示员配 OTM 做锁缚龙、唱片师配混音手做再混音手。

### 4.5 咒文速度(对方回合约束)
| 速度 | 例 | 对方回合 |
|---|---|---|
| SS1 | 旋钮手①召唤、各①入场搜、OTM①、KT魔法 | ✗ 仅自己回合 |
| SS2 | 削波手①、再混音手②、锁缚龙②、红印鉴③、手坑、速攻魔法 | ✓ |
| SS3 | 神宣/神警/神密告/神通告 | ✓ |
- **对方回合追加同调，唯一靠削波手①(SS2)**；旋钮手①NS 是慢速、对方回合不可用。

---

## 5. 工作流：如何模拟一局(必守)

1. **先读知识书**(decklist.md 卡效果/combo + ygo_rules.md 速度)。
2. **严格按状态机 0→1→2→3→4 分步**，不跳步、不快进；每 Stage 讲清「目标/决策/动作/小结」。
3. **每个动作、每一跳检索链都明确**：谁触发→检索/SS 到哪张具体卡→为什么；标注速度、通召权、HAND_SYNCHRO 来源。
   - 例:旋钮手②→KT同调→提示员→唱片师→混音手，逐跳点名。
4. **行为树从终点倒推**：先定终端，再决定检索与素材分配。
5. **Stage2 先评估 OTM 价值**：检索被封(小丑/灰流否搜)→绕过中枢直接做再混音手。
6. **对方回合规划只用 SS2/SS3**；见招拆招按对方实际出招应对(护航/否定/转线)。

---

## 6. 文件清单

| 文件 | 类型 | 内容 |
|---|---|---|
| `README.md` | 导读 | 本文 |
| `decklist.md` | 知识书 | 卡表+效果速查 + Combo知识书(一卡/二卡/上限+标准模板) + 速度小节 |
| `ygo_rules.md` | 规则 | 咒文速度 SS1/2/3 + 效果类型 + 召唤 + 连锁 + KT卡速度表 |
| `stage0_hand_recognition_design.md` | 设计 | Stage0 四步流水线 + 模仿学习打分 |
| `hand_profile_schema.yaml` | schema | Stage0 输出结构 |
| `hand_recognition_rules.yaml` | 规则 | Stage0 卡分类表 + 流水线规则 |
| `stage1_startup_planning_design.md` | 设计 | Stage1 状态机 + S1.3 打断对策留空 |
| `risk_evaluator_design.md` | 设计 | 风险评估器三因子 + 数据基线 |
| `kt_otm_planner.py` | 代码·引擎 | Stage0-4 全部函数 + 速度表 |
| `kt_copilot.py` | 代码·主脚本 | 完整流程整合 + 格式化输出 + CLI |
| `backtest_30.py` | 代码·回测 | N 局批量回测对照真实 |
| `kt_ocgcore_env/` | 代码·训练环境 | OCGCore 可重置 KT mirror 环境 + legal action + 状态快照 |
| `alphakt_kb/` | **机器知识书** | 给 alphaKT(SL policy / RL / MCTS)消费的 9 个模块 JSON(cards/action_space/synchro_recipes/reward_spec/search_priors/handtrap_model/combo_priors/stages/index)+ `load_kb.py` 加载器 |
| `build_alphakt_kb.py` | 代码·生成器 | 集中汇编 alphakt_kb/ 的所有 JSON(修订知识只改此脚本→重跑) |
| `PROJECT_FILES.md` | 索引 | 本地训练项目文件地图 |

---

## 7. 数据基线(关键数字)

- 模仿学习样本:**593 局**先攻标注(无干扰 + 有干扰)；其中 **391 局确有命中手坑**。
- 核心终场三件套:**再混音手(102) + OTM(54) + 锁缚龙(49)**；最高胜率主线 OTM→锁缚龙→再混音手(**100%**)。
- 开手 starter 数→胜率:0张43% / **1张82%** / 2张60% / 3+张81% → KT 是**一卡卡组**。
- 阶段暴露率:pre_hub 49% / init 36% / hub_active 21% / **terminal_built 11%**(中枢后交互少)。
- 回测(30局):OTM 可达判定 87%、首动吻合 62%、无干扰局终端数误差 1.14、再混音手保底 78%。

---

## 8. 方法论(贯穿原则)

1. **先模仿学习、后理解**:任何规则先用真实数据统计出分布，再解读玩家行为，最后抽象成模型。
2. **打断后对策留空、case-by-case**:S1.3 等节点只给数据倾向 + 可回退框架，不写死 if-else。
3. **以终为始**:检索/素材由终端目标反推。
4. **效果记准**:模拟前必读 decklist；raw 数据的 search/target 卡名是噪声、不可信。

---

## 9. 运行

```bash
python3 kt_copilot.py                       # 内置示例
python3 kt_copilot.py 卡1 卡2 卡3 卡4 卡5    # 指定开手
python3 backtest_30.py                      # 30 局批量回测
```

OCGCore 训练环境 smoke:

```bash
python3 build_alphakt_kb.py
python3 -m alphakt_kb.load_kb --check
python3 -m kt_ocgcore_env.smoke_test --seed 1 --steps 2 --actions --state
python3 -m kt_ocgcore_env.episode_logger --seed 1 --episodes 1 --steps 3 --policy safe --out training_runs/state_query_smoke.jsonl
python3 -m kt_ocgcore_env.episode_logger --seed 2 --episodes 1 --steps 20 --policy random --out training_runs/random_seed2_smoke.jsonl
python3 -m kt_ocgcore_env.action_semantics training_runs/random_seed2_smoke.jsonl --out training_runs/random_seed2_semantic.jsonl
python3 -m kt_ocgcore_env.log_report training_runs/random_seed2_smoke.jsonl
python3 -m kt_ocgcore_env.reward_model training_runs/random_seed2_semantic.jsonl --out training_runs/random_seed2_semantic_scored.jsonl
```

---

## 10. 已知局限

- 模型给"无干扰理想线"，**不预测干扰崩盘**(干扰局真实终端会更少)。
- 不算抽卡运气(壶类续航)。
- 检索链精确分配为启发式(以终为始优先级)，非完整搜索求解。
- 数据噪声:raw 事件的 `draw`/target 卡名不可信，效果以 cards.cdb + decklist 为准。

---

*维护:卡机制/状态机/速度/方法论均已固化进 Claude 记忆(kt-* 与 ygo-spell-speed-rules、feedback-kt-* 系列)。*
