# KT Copilot — Stage 1：启动规划状态机设计

> **职责边界**：从 Stage 0 的 `hand_profile` 出发，**规划并执行到做出 OTM 为止**。
> **不做**：① 不做中枢内延展（Stage 2 职责）　② 不碰终端构建（Stage 3）　③ 不替代对方决策。
> 本设计基于 kt_split **593 局先攻标注**的模仿学习。

---

## 0. 模仿学习数据基线

| 维度 | 发现 |
|---|---|
| 首动性质 | 499/593 局首动 = STARTER_ACTIVATION |
| 首动选卡 | 同调超车 > 唱片师 > 旋钮手 > 提示员 > 混音手 > KT同调 |
| 启动序列 | `STARTER → SEARCH关键素材 → OTM`（中位 6 步、众数 5 步做出 OTM） |
| OTM 素材 | **3星KT怪 + 旋钮手(1星)=4星** 绝对主流；备选 2+2（削波手+混音手） |
| 干扰时点 | **75% 有干扰局在 OTM 前吃干扰** |
| 干扰类型 | passive 915（欢聚/増G/小丑锁鸟）≫ hard_stop 389（灰流丽/泡影/幽鬼兔） |
| 吃干扰应对 | 多数继续展开（RECOVER+SEARCH+STARTER），少量止步/反制 |

**行为意义解读**：
1. 首动选"魔法/可续航且不怕单点否定"的点（同调超车），把抗性低的关键怪留后 = 提前 care 阻抗。
2. 旋钮手是"补星枢纽"——几乎所有线靠它把 3 星主体补成 4 星 OTM。
3. passive 手坑是"滚雪球代价"非"硬否定"，故 KT 多选硬过；仅 hard_stop 才考虑转线/反制。

---

## 1. 状态机总览

```
hand_profile (来自 Stage 0)
   │
   ▼
[S1.0 SCAN]         检查手中展开相关卡片，列出可用 starter / 补星素材
   │
   ▼
[S1.1 PLAN_OTM]     规划 OTM 素材组合 + 选定第一张要用的卡（含 care 阻抗）
   │
   ▼
[S1.2 FIRST_ACTION] 落地首动（执行选定 starter）
   │
   ▼
[S1.3 CHECK_INTERRUPT]  初动落地后 check 对方阻抗
   │
   ├─ clear（无干扰）──────────────┐
   ├─ passive（増G/欢聚）─ 多数硬过 ┤
   └─ hard_stop（灰流丽/泡影）─ 转线/反制/止步
                                    │
   ▼                                ▼
[S1.4 ASSEMBLE_OTM]  凑齐合计四星的两只调整 → 同调召唤 OTM
   │
   ▼
移交 Stage 2（转入中枢）
```

---

## 2. 状态定义

### S1.0 SCAN — 检查展开相关卡片
- **输入**：`hand_profile`（Stage 0 输出）。
- **动作**：从 `engine.starters` / `engine.supports` 中筛出本阶段可用的：
  - **启动点**：starters 列表（按 starter_score 排序）。
  - **补星素材**：旋钮手（Lv1，补星枢纽）、混音手/削波手（Lv2）、系统外 3 星（仅当 `has_bridge`）。
  - **追加通召源**：`flags.has_extra_ns_source`。
- **输出**：候选启动点集合 + 可达的 OTM 素材池。
- **失败转移**：若 `starter_density == starterless` → 标记 `no_engine_start`，移交异常处理（非本状态机职责）。

### S1.1 PLAN_OTM — 规划 OTM 并选首动
- **目标**：找到一组**合计 4 星**的两只调整怪做 OTM，并据此倒推第一张要用的卡。
- **OTM 素材组合优先级**（模仿学习频次）：
  1. `3星KT怪(唱片师/提示员) + 旋钮手(1)` ← 主流
  2. `系统外3星(屋敷童/灰流丽/幽鬼兔) + 旋钮手(1)` ← 需 bridge
  3. `削波手(2) + 混音手(2)`
  4. 其它合计 4 星组合
- **首动选择规则**（care 阻抗）：
  - 优先**魔法类/可续航点**（同调超车 > KT同调）：抗性高、被针对损失小。
  - 次选高分 starter（唱片师/旋钮手/提示员）。
  - **延后投入**：贵重/抗性低的关键怪、双用手坑（灰流丽等），尽量不作首动暴露。
- **输出**：`first_action` + `planned_otm_materials`（计划，非承诺，可被干扰改写）。

### S1.2 FIRST_ACTION — 落地首动
- **动作**：执行 `first_action`。
- **route_stage**：`init`。
- **标注映射**：STARTER_ACTIVATION（对应 annotator R05a/R05b）。

### S1.3 CHECK_INTERRUPT — 初动落地后 check 对方阻抗
- **观测**：本方动作后是否有 `opponent_action`。
- **分支**：
  | 干扰类型 | 代表卡 | 默认应对（模仿学习） |
  |---|---|---|
  | `clear` | 无 | 直接进 S1.4 |
  | `passive` | 増G/欢聚/小丑锁鸟 | **多数硬过**：继续按计划凑 OTM（少数对増G止步） |
  | `hard_stop` | 灰流丽/无限泡影/幽鬼兔 | 评估：转线（换素材）/ 反制（自身手坑）/ 止步 |
- **注意**：本状态只**识别并分支**，不替用户决定是否硬过——给出数据倾向供 Stage 决策。
- **标注映射**：继续→RECOVER_AFTER_INTERRUPT；止步→TACTICAL_STOP；反制→COUNTER_HANDTRAP。

#### ⚠️ S1.3 的「被打断后续对策」= 留空 / 数据驱动 / 具体情况具体分析

被打断后的转线**不写死成固定规则**——这是刻意留出的空间，须按「手牌剩余素材 + 当前场况 + 已消耗的打断卡」临场分析。理由是真实数据显示过坑率与转线方式高度分化：

**被 hard_stop 打断后「仍做出 OTM」的比例（模仿学习，OTM 前打断）：**
| 打断卡 | 仍做出 OTM | 解读 |
|---|---|---|
| 调和之天救龙 | 87% | 打的多是后续，影响小 |
| 金云兽-马龙 | 72% | — |
| 灰流丽 | 62% | 靠 HAND_SYNCHRO/手卡素材绕过 |
| 幽鬼兔 | 61% | — |
| 无限泡影 | 57% | — |
| **效果遮蒙者** | **22%** | 针对性否定**场上怪效果**，比灰流丽更致命 |

**被打断后下一动作转线方向**（以灰流丽为例）：RECOVER / EXTEND / SEARCH / PROTECT 分布很散 → **无单一最优对策**。

**对策分析的可复用思路**（非穷举规则，是分析框架）：
1. 看清打断卡的**否定范围与一次性**：灰流丽只挡"从卡组"且 1 回合 1 次 → 用**手卡调整 + HAND_SYNCHRO** 绕过；效果遮蒙者挡场上怪效果 → 需换不依赖该怪效果的线。
2. 盘点**未暴露的过坑素材**（手卡 Lv1/Lv2 调整、点唱机额外通召、PSY-γ/δ 等）。
3. 优先**不碰卡组、不依赖被否效果**的转线；其次才依赖卡组（注意对方可能有第二张同名手坑）。
4. 评估"接通中枢的价值 vs 牺牲手坑/续航的代价"——被 hard_stop 时通常前者更高。

> 该小节后续随更多数据持续细化；当前只给框架与数据基线，**不固化为 if-else**。

### S1.4 ASSEMBLE_OTM — 凑四星做 OTM
- **前置**：场上/手牌可凑出合计 4 星的两只调整（含 HAND_SYNCHRO 从手牌补素材）。
- **动作**：同调召唤 音轨制作人（OTM, Lv4）。
- **route_stage**：`init → hub_active`。
- **标注映射**：SUMMON_HUB（annotator R02，conf 1.0）。
- **输出**：OTM 在场 → **移交 Stage 2**。

---

## 3. 状态转移表

| 当前状态 | 条件 | 下一状态 |
|---|---|---|
| S1.0 SCAN | 有可用 starter | S1.1 PLAN_OTM |
| S1.0 SCAN | starterless | `no_engine_start`（异常出口） |
| S1.1 PLAN_OTM | 选定首动+素材计划 | S1.2 FIRST_ACTION |
| S1.2 FIRST_ACTION | 首动完成 | S1.3 CHECK_INTERRUPT |
| S1.3 | clear / passive-硬过 | S1.4 ASSEMBLE_OTM |
| S1.3 | hard_stop-转线 | S1.1 PLAN_OTM（重规划素材） |
| S1.3 | hard_stop-止步 | `tactical_stop`（出口） |
| S1.4 ASSEMBLE_OTM | OTM 出场 | **Stage 2** |
| S1.4 | 素材不足 | S1.1 PLAN_OTM（补素材） |

> 干扰可使 S1.3 回退到 S1.1 重规划——体现"吃干扰后转线"的真实玩家行为。

---

## 4. 与相邻 Stage 的接口

```
Stage 0 hand_profile
   ├ engine.starters        ─► S1.0/S1.1 选首动
   ├ flags.has_bridge       ─► S1.1 是否能用系统外3星做素材
   ├ flags.has_extra_ns_source ─► S1.1/S1.4 多次通召凑素材
   └ flags.dual_use_cards   ─► S1.1 手坑 vs 素材取舍
        │
        ▼
   S1.4 输出：OTM 在场 ─► Stage 2（转入中枢，OTM① 延展）
```

---

## 5. 边界约束（硬性）

- Stage 1 **只规划到做出 OTM**，不做 OTM 之后的延展（Stage 2）。
- 不构建终端（Stage 3）、不规划最终终场。
- S1.3 只**识别+给数据倾向**，不替用户做"是否硬过"的最终博弈决策。
- 所有"计划"（首动、素材）均可被干扰改写——状态机允许回退重规划。

---

*数据来源：kt_split 593 局先攻标注 + 原始 KT动作流.csv 的 OTM 素材提取。卡片机制见 `KT_Copilot.md` §4、记忆 `kt-card-mechanics`；手牌结构输入见 `stage0_hand_recognition_design.md`。*
