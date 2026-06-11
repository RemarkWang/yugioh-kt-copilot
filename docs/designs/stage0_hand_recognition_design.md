# KT Copilot — Stage 0：手牌识别状态机设计

> **职责边界**：Stage 0 只识别**手牌结构**，输出 `hand_profile`。
> **不做**：① 不推荐展开路线　② 不判断最终终场　③ 不处理对方手坑　④ 不做隐藏信息推断。
> 路线决策交给 Stage 1+。

本设计基于 kt_split 中 **593 个已标注先攻对局**（无干扰 + 有干扰）的模仿学习。

---

## 0. 状态机总览

Stage 0 是一个**纯函数式四步流水线**，输入 5 张开手，输出结构化 `hand_profile`：

```
开手 (5 cards)
   │
   ├─[Step 1] engine / non-engine 分类       ── 每张牌二分
   │
   ├─[Step 2] engine 内部分类                 ── starter / support / brick
   │            └─ starter 模仿学习打分
   │
   ├─[Step 3] non-engine 内部分类             ── handtrap / protection / generic_support / board_breaker
   │
   └─[Step 4] 生成 hand_profile               ── 汇总计数 + 结构描述符 + 标志位
```

每步只读手牌本身（外加静态卡表），**不读对局后续事件、不看对方场面**。

---

## 1. Step 1 — engine / non-engine 分类

按卡是否属于 **KT 引擎体系**（推进 KT 展开链的本家卡 + 必需启动魔法）二分。

- **engine**：KT 本家怪兽（旋钮手/混音手/削波手/唱片师/提示员）、KT 启动魔法（同调超车/杀手级调整曲同调/点唱机酒吧/播放列表）、OTM 等额外卡组本家（开手不会有，仅作分类完整性）。
- **non-engine**：手坑、护航、泛用、解场牌、以及 KT 体系外的同调素材怪（灰流丽/幽鬼兔/屋敷童/调和之天救龙/效果遮蒙者）。

> **双用牌（dual_use）标记**：灰流丽/幽鬼兔/屋敷童/调和之天救龙/效果遮蒙者/PSY-γ 既是 non-engine（手坑/护航），又可经 **提示员① bridge** 当系统外 Lv3/Lv2 调整素材。Step 1 归入 non-engine，但在 `hand_profile.flags.dual_use_cards` 标记，供 Stage 1 调用。

---

## 2. Step 2 — engine 内部分类

| 子类 | 定义 | 判定 |
|---|---|---|
| **starter** | 能独立启动展开的牌 | 模仿学习首动率 ≥ 0.20，且能单卡接通 OTM 中枢 |
| **support** | 帮助展开但通常不是第一动 | 首动率 < 0.20，或纯素材/追加资源（削波手/点唱机酒吧/播放列表） |
| **brick** | 当前手牌结构下暂时无法发挥的牌 | 见下方 brick 判定 |

### 2.1 starter 模仿学习打分

`starter_score` 主要来自 **首动率** = P(该卡是本局首动 | 该卡在手)，辅以**在手时平均终端数**。来自 593 局统计：

| 卡 | 首动率 | 在手时avg终端 | tier | starter_score |
|---|---|---|---|---|
| 同调超车 | 69.7% | 2.39 | S | 0.95 |
| 杀手级调整曲·唱片师 | 50.7% | 2.35 | A | 0.85 |
| 杀手级调整曲·旋钮手 | 46.5% | 2.29 | A | 0.80 |
| 杀手级调整曲·提示员 | 40.1% | 2.26 | A | 0.78 |
| 杀手级调整曲·混音手 | 31.5% | 2.35 | B | 0.70 |
| 杀手级调整曲同调 | 23.4% | 2.35 | B | 0.65 |
| 杀手级调整曲播放列表 | 14.3%* | 3.00 | B | 0.60 |

\* 播放列表样本量小（n=7），置信度低。

> 打分用途仅限**描述手牌中启动牌的质量分布**，不等于"用哪张先手"——那是 Stage 1 的事。

### 2.2 support 牌

| 卡 | 首动率 | 在手时avg终端 | 角色 |
|---|---|---|---|
| 点唱机酒吧"杀手级调整曲" | 12.5% | **2.67**（最高） | 追加通召 + 素材置换，强力放大器但少首动 |
| 杀手级调整曲·削波手 | 0.0% | 2.11 | 纯素材 + GY 除外干扰，从不首动 |

### 2.3 brick 判定（结构性，非绝对）

brick = **在当前 5 张手牌的组合下**暂时无法有效激活的牌。判定依据：

1. **复数同名 NS 点冲突**：手中有 2+ 张需要通常召唤的怪，而无追加通召源（点唱机酒吧/旋钮手效果）→ 第 2 张起标记 brick（首动率统计中 同调超车/唱片师/同调 等同名 2+ 出现 19~28 局，是常见冗余）。
2. **孤立素材**：手中只有 support/素材怪（如单 削波手）而无任何 starter → 该 support 标记 brick（无法独立启动）。
3. **无 bridge 的系统外素材**：手中有系统外调整（屋敷童等）但**无提示员**且无其它召唤手段 → 该调整在 engine 维度无法转化（但仍可能作为 non-engine 手坑发挥，故只标 engine-brick）。

> brick 是**相对当前手牌**的判断，会随手牌组合变化；Stage 0 给出原因，不下"这局是石头手"的最终结论。

---

## 3. Step 3 — non-engine 内部分类

| 子类 | 定义 | 代表卡（按开手频次） |
|---|---|---|
| **handtrap** | 干扰对方的手坑 | 效果遮蒙者(191)、调和之天救龙(168)、灰流丽(137)、幽鬼兔(114)、屋敷童(145)、增殖的G(77)、无限泡影(70)、小丑与锁鸟(30)、欢聚友伴·茸茸(25)/抖抖(9)、PSY骨架装备·γ(24)、朔夜时雨(4) |
| **protection** | 保护展开/反制对方干扰 | 神之宣告(69)、墓穴的指名者(55)、神之警告(53)、神之密告(30)、禁止令(11)、神之通告(3)、抹杀之指名者、次元障壁(5)、落胤与圣女(93) |
| **generic_support** | 泛用增值（抽卡/检索壶） | 强欲而贪欲之壶(27)、金满而谦虚之壶(14)、三战之才(9)、伍世坏净心(35) |
| **board_breaker** | 后手解场牌，先攻 T1 价值低 | 圣王的粉碎(12)、深渊之兽 玛格巨龙(9)、雷击坏兽 雷鸣龙王、拮抗勝負、守墓的监视者(3) |

说明：
- **双用 handtrap**：灰流丽/幽鬼兔/屋敷童/调和之天救龙/效果遮蒙者 归 handtrap，但 `dual_use=true`（可经提示员当素材）。
- **PSY 系**：PSY-γ 归 handtrap（对方主阶段 negate）；PSY 驱动者/δ 归 generic_support（γ 路线桥接件），无 γ 时近 brick。
- **board_breaker** 在先攻 T1 标记 `low_value_first=true`，但 Stage 0 **不据此判断弃用**——只描述。

---

## 4. Step 4 — 生成 hand_profile

汇总前三步，产出结构化 `hand_profile`（schema 见 `hand_profile_schema.yaml`），至少包含：

- **原始手牌** `raw_hand`
- **engine 分类结果**：`starters[]`（含 score/tier）、`supports[]`、`bricks[]`（含 reason）
- **non-engine 分类结果**：`handtraps[]`、`protections[]`、`generic_supports[]`、`board_breakers[]`
- **计数**：`engine_count` / `non_engine_count` / `starter_count` / `support_count` / `brick_count` / `handtrap_count`
- **标志位**：
  - `has_extra_ns_source`（点唱机酒吧 或 旋钮手 在手）
  - `has_bridge`（提示员 在手）
  - `dual_use_cards[]`（双用牌清单）
  - `duplicate_cards[]`（复数同名）
- **结构描述符** `starter_density`（**纯结构标签，非强弱评级、非路线建议**）：
  - `rich`：starter_count ≥ 3
  - `normal`：starter_count = 2
  - `thin`：starter_count = 1
  - `starterless`：starter_count = 0（engine 仅有 support/brick）

> `starter_density` 描述"手里有几个能启动的点"，**不**回答"能不能展开成功""该走哪条线""能不能过手坑"。

---

## 5. 与后续 Stage 的接口

```
hand_profile  ──►  Stage 1 启动规划（选首动 starter、决定是否留通召权…）
   flags.has_bridge      ─► Stage 2 系统外素材接入
   flags.has_extra_ns_source ─► Stage 1/2 多次通召规划
   dual_use_cards        ─► Stage 4 手坑 vs 素材的取舍
```

Stage 0 是**只读、无副作用、可单测**的识别层，保证下游 Stage 拿到干净的手牌结构视图。

---

*数据来源：kt_split 593 局先攻标注（`annotated_clean_actions.jsonl` + `annotated_interrupted_actions.jsonl`）+ `KT对局数据集.csv` 的 `player0_opening_hand`。卡片机制依据见 `KT_Copilot.md` §4 及记忆 `kt-card-mechanics`。*
