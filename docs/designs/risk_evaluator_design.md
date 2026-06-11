# KT Copilot — 风险评估器系统设计

> **职责**：为某个「待执行动作」或「整条展开路径」计算**被对方手坑打断且崩盘的期望风险值**，供决策树给路径打"抗干扰标签"、行为树优先选低风险路线。
> **数据来源**：kt_split **391 局确有命中手坑**的对局动作流（annotated_interrupted_actions.jsonl）。
> **边界**：先攻 T1 看不到对方手牌，本系统算的是**基于 meta 手坑分布的统计期望风险**，不是确定性预测。

---

## 1. 风险三因子模型

```
Risk(action) = Exposure × Lethality × (1 − Recoverability)
```

| 因子 | 含义 | 来源 |
|---|---|---|
| **Exposure 暴露度** | 这个动作被手坑针对的概率 | 数据(动作类型暴露率 × 阶段系数) × 机制射程 |
| **Lethality 致命度** | 被针对后展开崩盘的损失 | 数据(命中后达成率，分启动层/终端层) |
| **Recoverability 可恢复性** | 本方过坑保险，抵消风险 | hand_profile(手卡过坑资源) |

风险值域 0~1，越高越危险。

---

## 2. 数据基线（量化表）

### 2.1 Exposure — 动作类型基础暴露率（被命中次数/总次数，391 局）

| 动作类型 | 暴露率 | 解读 |
|---|---|---|
| HAND_ACTIVATE | **0.40** | 手坑互拍，最易被反制 |
| NORMAL_SUMMON | **0.36** | 启动点，对方优先针对第一只怪 |
| SPECIAL_SUMMON | 0.26 | 触发増G/灰流丽 |
| SPELL_ACTIVATE | 0.25 | KT魔法易吃灰流丽 |
| EFFECT_ACTIVATE | 0.25 | 场上怪效果易吃効果遮蒙者/泡影 |
| SYNCHRO_SUMMON | 0.23 | 同调瞬间 |
| SET | 0.15 | 最安全 |

### 2.2 Exposure — 阶段系数（该阶段动作被命中率）

| route_stage | 系数 | 解读 |
|---|---|---|
| post_interrupt | 1.00 | 已在被打断状态 |
| pre_hub | **0.49** | 启动期，最高危 |
| init | 0.36 | 起手 |
| post_hub | 0.22 | — |
| hub_active | 0.21 | OTM 在场，相对稳 |
| terminal_built | **0.11** | 终端已立，最安全 |

### 2.3 Exposure — 机制射程（动作是否落入手坑否定范围，0/1 门控）

| 动作特征 | 可被哪些手坑针对 |
|---|---|
| 从**卡组**加手/SS/送墓 | 灰流丽 |
| **场上怪**效果发动 | 効果遮蒙者、无限泡影 |
| 任意**特殊召唤** | 増殖的G（滚雪球，非打断） |
| 从**墓地**加手/SS/除外 | 屋敷童 |
| 对方怪效果发动时我方响应 | 调和之天救龙、幽鬼兔 |

> 机制射程 = 该动作命中的手坑种类的 meta 权重之和（归一化 0~1）。动作不在任何射程内 → 机制射程≈0，Exposure 趋零。

### 2.4 Lethality — 致命度（命中后达成率，越低越致命）

**启动层（做出 OTM 维度，OTM 前命中）**：
| 手坑 | 仍做出OTM | 致命度(1−率) |
|---|---|---|
| 効果遮蒙者 | 22% | **0.78** ★最致命(打场上怪效果) |
| 无限泡影 | 57% | 0.43 |
| 幽鬼兔 | 61% | 0.39 |
| 灰流丽 | 62% | 0.38 |
| 金云兽-马龙 | 72% | 0.28 |
| 调和之天救龙 | 87% | 0.13 |

**终端层（做出终端维度，整体韧性）**：各手坑普遍 70~89% 达成 → 致命度仅 0.11~0.30。
→ **KT 启动期脆、终端期韧**：Lethality 须按动作所处阶段的"目标层级"取值。

### 2.5 Recoverability — 可恢复性（hand_profile 过坑保险，累加封顶 1.0）

| 过坑资源 | +可恢复性 | 原理 |
|---|---|---|
| 手卡有 Lv1/2 调整（HAND_SYNCHRO 素材） | +0.40 | 不碰卡组直接补素材，绕灰流丽 |
| 手卡有提示员（bridge 可改 SS 来源） | +0.20 | 从手卡/墓地 SS 绕卡组 |
| 手有护航盖牌（墓穴指名者/无限泡影/神宣） | +0.30 | 预先/即时 negate 对方手坑 |
| 手有 PSY-γ/δ | +0.30 | 否定对方怪效果/魔法 |

---

## 3. 风险计算公式

对单个动作：
```
Exposure   = base_exposure[action_type] × stage_factor[stage] × mechanism_range
Lethality  = lethality_by_layer(stage, 命中手坑)        # 启动层用 2.4 启动表，终端层用终端值
Recover    = min(1.0, Σ hand_profile 过坑资源加成)
Risk       = Exposure × Lethality × (1 − Recover)
```

**风险分档**：
| Risk | 档位 | 建议（供 DT/BT 参考，不强制） |
|---|---|---|
| < 0.08 | 🟢 低 | 安心执行 |
| 0.08 ~ 0.20 | 🟡 中 | 可执行；若有更低风险等价路径则优先后者 |
| > 0.20 | 🔴 高 | 优先换路径 / 先布置过坑保险 / 用诱饵试探 |

**路径风险**：一条展开路径的风险 = 关键步骤风险的聚合。推荐用 `max(单步风险)`（短板决定），或 `1 − Π(1 − risk_i)`（累积被打断概率）。

---

## 4. 输出 schema（risk_report）

```yaml
risk_report:
  target: {type: action|path}
  risk_score: float        # 0~1
  risk_tier: 🟢低|🟡中|🔴高
  breakdown:
    exposure: float
    lethality: float
    recoverability: float
  dominant_threat: string  # 期望最大威胁手坑，如 効果遮蒙者
  mechanism_hit: [string]  # 该动作落入射程的手坑列表
  mitigation: [string]     # 当前可用的过坑手段(来自 hand_profile)
  note: string             # 如 "启动期高危，建议先动魔法诱饵"
```

---

## 5. 与决策树 / 行为树 / 知识书的接口

```
DT 枚举可达 combo 路径
   │  对每条路径调用 风险评估器
   ▼
风险评估器给每条路径打 risk_tier + dominant_threat
   │
   ▼
BT 在 Selector 中优先选 🟢/🟡 路径；🔴 路径作为 fallback
   │  执行中被打断 → 用 risk_report.mitigation 指向的过坑手段转线
   ▼
检索知识书选具体 combo 线
```

- **决策树**用风险值实现之前设计里的"抗干扰标签"。
- **行为树**的 Selector 优先级 = 风险升序；fallback 时参考 `mitigation`。
- 呼应方法论：风险只给**倾向与数据**，最终对策仍 case-by-case（见 `feedback-kt-methodology`）。

---

## 6. 示例

**动作**：pre_hub 阶段「NS 提示员 → 提示员①从卡组 SS 调整」；手卡有效果遮蒙者(Lv1调整)。
- Exposure = base[EFFECT_ACTIVATE]0.25 × stage[pre_hub]0.49 × mechanism(从卡组SS→灰流丽射程≈0.6) ≈ **0.074**
- Lethality = 启动层、灰流丽 = **0.38**
- Recover = 手卡 Lv1 调整(效果遮蒙者 HAND_SYNCHRO) +0.40 = **0.40**
- **Risk = 0.074 × 0.38 × (1−0.40) ≈ 0.017 → 🟢 低**
- 结论：虽在高危阶段且吃灰流丽射程，但因手握 HAND_SYNCHRO 过坑素材，实际风险低 → 可安心走。
- （若手中无任何过坑素材：Recover=0 → Risk≈0.028，仍偏低但 dominant_threat=灰流丽，mitigation 为空 → 提示"无过坑保险，谨慎"）

---

*数据来源：kt_split annotated_interrupted_actions.jsonl（391 局命中手坑）。机制射程依据 `decklist.md` §手坑效果。方法论见记忆 `feedback-kt-methodology`，架构见 `KT_Copilot.md`。*
