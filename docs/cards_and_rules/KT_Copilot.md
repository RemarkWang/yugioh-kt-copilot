# KT Copilot — 杀手级调整曲 对局分析系统总览

> 截至 2026-05-28 的构建总结。覆盖从原始录像解码 → 对局数据集 → 动作流提取 → 战术语义标注 → 展开状态机的完整管线。

---

## 1. 系统目标

对 **杀手级调整曲（KT）** 卡组的 YGOPro2 录像进行端到端解析，产出可用于战术分析的结构化数据：

1. 从 `.yrp3d` 旁观录像解码出每局的玩家、牌组、胜负。
2. 提取 P0（KT 方）先攻 T1 的**动作流**（召唤/发动/检索/同调）。
3. 对每个主动动作打上**战术语义标签**（启动/检索/中枢/终端/护航/反制…）。
4. 用 **5 步状态机**组织展开路线，支撑展开模拟与决策建议。

---

## 2. 数据管线

```
.yrp3d 旁观录像
   │  yrp3d_parser.py  (解码 + MSG_WIN 提取胜负, 100% 准确)
   ▼
KT对局数据集.csv         ← 每局元数据：玩家/牌组/先后攻/胜者/胜因
KT动作流.csv             ← 逐事件流（召唤/发动/移动/连锁），P0+P1
   │  action_annotator.py
   ▼
annotated_clean_actions.jsonl        ← 先攻无干扰 标注
annotated_interrupted_actions.jsonl  ← 先攻有干扰 标注
action_meaning_summary.md            ← 标注统计摘要
```

### 数据集规模（按对局分类）

| 分类 | 局数 |
|---|---|
| 先攻 · 无干扰 | 13,584 |
| 先攻 · 有干扰 | 34,800 |
| 后攻 · 胜 | 14,496 |
| 后攻 · 负 | 32,873 |

> 当前已逐动作标注的对局：**593 局**（无干扰 + 有干扰子集）。

---

## 3. 标注产出（当前质量）

| 指标 | 先攻无干扰 | 先攻有干扰 |
|---|---|---|
| 总动作数 | 3,986 | 9,521 |
| 平均置信度 | 0.788 | 0.785 |
| **UNKNOWN** | **0** | **0** |
| 低置信度 (<0.5) | 2.2% | 2.2% |

### 语义标签分布（先攻无干扰）

| 标签 | 数量 | 含义 |
|---|---|---|
| EXTEND_RESOURCE | 1,959 | 延展资源（OTM/搜卡/备料） |
| PROTECT_EXPANSION | 525 | 护航（盖牌/negate 对方手坑） |
| SEARCH_KEY_PIECE | 428 | 检索关键素材 |
| SUMMON_TERMINAL | 428 | 制作终端怪兽 |
| STARTER_ACTIVATION | 278 | 启动初动 |
| SUMMON_HUB | 182 | 进入中枢（召唤 OTM） |
| COUNTER_HANDTRAP | 96 | 手坑反制对方 |
| RECOVER_AFTER_INTERRUPT | 73 | 被打断后恢复 |
| TACTICAL_STOP | 17 | 战术止损 |

---

## 4. 核心卡片机制（标注硬规则）

> 这些机制无法靠 raw 事件流推断（事件里的 search/target 卡名**不可信**），由逐局人工复核确认。

### 4.1 KT search 只能拿本家卡
**同調 / 混音手① / 唱片师① / OTM①** 的检索效果 **只能拿 KT 本家怪/卡**（旋钮手/唱片师/混音手/提示员/削波手/KT 魔法）。
**不能**检索系统外卡：PSY 系、效果遮蒙者、灰流丽、屋敷童、调和之天救龙。

### 4.2 系统外 bridge 唯一 = 提示员①
系统外调整（灰流丽/幽鬼兔/屋敷童）登场的**唯一途径 = 提示员① 的 SS 效果**（从卡组 SS 任意调整，非自身）。
终端有 **再混音手** 时，可从墓地回收该怪。

### 4.3 削波手② = 除外（banish）干扰
削波手② 墓地效果（被用作 KT 同调素材时触发）= **除外对方卡**（如对方额外卡组怪兽）的干扰效果，**不是抽卡**。

### 4.4 旋钮手① / 点唱机酒吧① = 追加通召
- **旋钮手①**：发动后授予 1 次**追加通召权**，**不**消耗一回合一次的正规通召权。
- **点唱机酒吧①**：持续效果，对调整怪兽授予额外通召（`EFFECT_EXTRA_SUMMON_COUNT`）。

### 4.5 KT 卡星级与同调线（数据库确认）

| 卡 | 星级 | 角色 |
|---|---|---|
| 旋钮手 | 1 | 调整 / OTM 必需 Lv1 素材 |
| 混音手 | 2 | 调整 / 入场搜本家 |
| 削波手 | 2 | 调整 / GY 除外干扰 |
| 唱片师 | 3 | 调整 / 入场搜本家 |
| 提示员 | 3 | 调整 / **系统外 bridge** |
| 音轨制作人 OTM | 4 | 中枢同调（KT调整 + 调整） |
| 锁缚龙 锁镰 | 7 | 终端（调整 + 同调怪） |
| 再混音手 | 5 | 终端（混音手 + 调整）/ GY 回收 |
| 响度战争 | 6 | 终端 |
| 噼啪削波手 | 5 | 终端（削波手 + 调整） |
| 红印鉴唱片师 | 5 | 终端（唱片师 + 调整） |
| B2B | 10 | 终端（高星） |

典型同调线：
- `混音手(2) + 削波手(2)` → OTM(4)
- `提示员(3) + OTM(4)` → 锁缚龙(7)
- `唱片师(3) + 锁缚龙(7)` → B2B(10)

---

## 5. 5 步展开状态机

标注与展开模拟统一按此 5 阶段组织优先级：

| 阶段 | route_stage | 优先级原则 |
|---|---|---|
| **0. 手牌识别** | — | 反推 `from=手牌` 未经检索打出的卡 = 开手。**deck[-5:] ≠ 实际开手**（注册序≠洗牌序） |
| **1. 启动规划** | init | 魔法/低成本先启动，留通召权给关键怪，检索只拿本家 |
| **2. 转入中枢 OTM** | hub_active | 尽快做 OTM，OTM① 持续检索本家，点唱机酒吧叠加追加通召，提示员搭系统外 bridge |
| **3. 构建终端** | post_hub → terminal_built | Lv3 调整 + 同调怪滚雪球叠终端，越叠越高 |
| **4. 最后收尾** | terminal_built | set 护航/反制陷阱，留手坑反制对方响应，检查终盘 |

---

## 6. 标注规则集（R01–R26 摘要）

优先级由高到低，命中即返回 `(label, confidence, reason)`：

| 规则 | 触发 | 标签 |
|---|---|---|
| R01 | 终端怪兽同调出场 | SUMMON_TERMINAL (1.0) |
| R02 | OTM 同调出场 | SUMMON_HUB (1.0) |
| R03 | OTM 效果（hub/post_hub） | EXTEND_RESOURCE (0.9) |
| R04a/b | 卡组 SS 旋钮手/KT 素材 | SEARCH_KEY_PIECE |
| R04c/c2 | 唱片师/混音手 入场搜本家 | SEARCH_KEY_PIECE / EXTEND_RESOURCE |
| R04d | 提示员① 入场 SS 调整 | SEARCH_KEY_PIECE |
| R05a/b | init 阶段 NS/SS/魔法 starter | STARTER_ACTIVATION |
| R07 | 被 hard_stop 后续 KT 操作 | RECOVER_AFTER_INTERRUPT |
| R08/8b | 被 passive 后止步/续展 | TACTICAL_STOP / RECOVER |
| R09a~e | KT 魔法/怪兽各阶段效果 | EXTEND_RESOURCE |
| R10a | 提示员① SS 系统外 Lv3 调整 | SEARCH_KEY_PIECE (0.9) |
| R10b/c/d | 系统外调整素材/手坑反制 | EXTEND_RESOURCE / COUNTER_HANDTRAP |
| R11/12 | 护航牌/反制陷阱 | PROTECT_EXPANSION |
| R13 | 再混音手 GY 回收 | EXTEND_RESOURCE |
| R14/15/16 | terminal_built 阶段续操作/护航 | EXTEND_RESOURCE / PROTECT_EXPANSION |
| R21/23 | 盲 SET / 魔法发动（卡名未知） | PROTECT_EXPANSION / EXTEND_RESOURCE |
| R24 | PSY/烙印 辅助路线卡 | EXTEND_RESOURCE |
| R25 | P0 自用 passive 卡 | TACTICAL_STOP |
| R26 | KT 卡兜底（R99 前） | EXTEND_RESOURCE |
| R99 | 无命中 | UNKNOWN |

> 多候选盲 SET：`|` 分隔候选集保留在 `actor` 字段，`card_used` 取最佳匹配。

---

## 7. 关键技术点

- **盲 SET 推断**：两遍法——优先用 KT动作流 完整事件流，回退用 KT对局数据集 的卡组序列 + 盲抽追踪还原 `card_id=0` 事件。
- **多候选 actor**：盲 SET 时手牌有 2+ 魔陷，`actor` 保留全部 `|` 候选，避免静默取首位。
- **NS 追踪**：`extra_ns_count`（旋钮手/点唱机酒吧 授予的追加通召）与 `ns_used`（正规通召权）分离记账。
- **限制卡校验**：`LIMITED_CARDS`（墓穴指名者/禁止令/神之宣告）单局至多 1 张。

---

## 8. 文件清单

| 文件 | 作用 |
|---|---|
| `action_annotator.py` | 主标注器（R01–R26 + 状态机 + 盲 SET 推断） |
| `action_meaning_schema.yaml` | 标注字段与规则定义 |
| `kt_decision_state_machine.yaml` (v0.1–v0.3) | 实战决策状态机 |
| `offline_replay_tester_v0_4.py` | 离线状态机回放测试 |
| `gen_copilot_kb.py` | Copilot 知识库生成 |
| `annotated_clean_actions.jsonl` | 先攻无干扰标注产出 |
| `annotated_interrupted_actions.jsonl` | 先攻有干扰标注产出 |
| `KT对局数据集.csv` / `KT动作流.csv` | 上游数据源 |

---

## 9. 已知局限

- **同調 发动**记为 2 条事件（发动 + 效果解决），统计时同一动作重复计数。
- **追加通召**（点唱机酒吧授予）被引擎记为 SPECIAL_SUMMON，走兜底规则，置信度偏低。
- **GY 回收 `cid=0` 事件**卡名缺失，导致部分卡来源不明、置信度被压低。
- **天丛云之巳剑 GY trigger** 类可选效果在回放引擎中不产生消息，导致 T2 之后事件对齐发散（见 yrp 项目限制）。

---

*维护：本系统的卡片机制与状态机已固化进 Claude 记忆（`kt-card-mechanics`、`kt-action-state-machine`）。raw 事件的 search/target 卡名不可信，判断检索目标须依本文档 §4。*
