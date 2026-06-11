# SL Policy v1 训练报告

更新时间：2026-05-31  
模型目录：`sl_policy_runs/v1_p0_win/`

## 目标

训练第一版 KT 语义级 Supervised Learning policy。

当前模型学习的是：

```text
语义状态 + 展开历史 + 手牌/场面摘要 -> 下一步语义动作
```

它不是直接选择 OCGCore raw action index。后续需要一个 adapter 把语义动作映射到 `legal_action_mapper` 给出的合法动作。

## 训练数据

输入语料：

```text
alphakt_kb/trajectory_corpus.jsonl
```

本次使用 preset：

```text
p0_win
```

含义：

```text
outcome == P0_win
```

也就是只模仿胜局，包含干净胜局和带干扰胜局。

数据量：

| 项 | 数量 |
| --- | ---: |
| 轨迹局数 | 411 |
| step-level 样本 | 9,840 |
| semantic label 种类 | 1,206 |
| 出现至少 2 次的 label | 508 |
| 出现至少 5 次的 label | 182 |
| 带干扰胜局 | 293 |

训练切分：

| split | 样本数 |
| --- | ---: |
| train | 7,748 |
| dev | 1,033 |
| test | 1,059 |

## 标签

每个 step 的训练标签为：

```text
action.type | action.card_used | action.meaning | action.target
```

例子：

```text
SPELL_ACTIVATE|同调超车|STARTER_ACTIVATION|同调超车
NORMAL_SUMMON|杀手级调整曲·唱片师|STARTER_ACTIVATION|NONE
EFFECT_ACTIVATE|杀手级调整曲·唱片师|SEARCH_KEY_PIECE|NONE
SYNCHRO_SUMMON|杀手级调整曲·音轨制作人|SUMMON_HUB|NONE
SPELL_ACTIVATE|落胤与圣女|PROTECT_EXPANSION|杀手级调整曲·再混音手
```

## 特征

当前 v1 使用零依赖 sparse string features：

- step bucket
- route stage
- stage number
- normal summon 是否已用
- hub 状态
- opening hand
- field/gy 卡片摘要
- 前一步/前两步动作
- 当前是否已经被干扰
- 当前 step 的 opponent action
- 历史 action type/card 计数桶

未作为输入的字段：

- `outcome`
- final endboard
- `endboard_terminals`
- `endboard_full`

这些字段只用于过滤训练集，避免把未来信息泄漏给 policy。

## 模型

模型类型：

```text
Multinomial Naive Bayes
```

原因：

- 本机当前 Python 环境没有 `numpy/sklearn`。
- v1 需要可复现、可解释、零依赖。
- JSON 模型方便后续 inspection 和迁移。

模型文件：

```text
sl_policy_runs/v1_p0_win/semantic_nb_policy.json
```

模型大小约 2.5 MB。

## 训练命令

```bash
python3 -m sl_policy.train --preset p0_win --seed 42 --run-name v1_p0_win --write-expanded
```

输出：

```text
sl_policy_runs/v1_p0_win/semantic_nb_policy.json
sl_policy_runs/v1_p0_win/report.json
sl_policy_runs/v1_p0_win/expanded_samples.jsonl
```

## 评估结果

dev：

| metric | value |
| --- | ---: |
| label seen rate | 0.9032 |
| exact top1 | 0.2982 |
| exact top3 | 0.4530 |
| exact top5 | 0.5179 |
| action type top1 | 0.5905 |
| card top1 | 0.3872 |
| meaning top1 | 0.6428 |

test：

| metric | value |
| --- | ---: |
| label seen rate | 0.9112 |
| exact top1 | 0.3872 |
| exact top3 | 0.5467 |
| exact top5 | 0.6025 |
| action type top1 | 0.6327 |
| card top1 | 0.4561 |
| meaning top1 | 0.6884 |

简单 majority baseline 对比：

| baseline | test exact top1 |
| --- | ---: |
| global majority | 0.0491 |
| route_stage majority | 0.0935 |
| route_stage + prev_type majority | 0.2002 |
| SL policy v1 | 0.3872 |

结论：v1 已经明显超过简单频率基线，可以作为搜索先验和 adapter 开发起点。

## 示例预测

命令：

```bash
python3 -m sl_policy.predict sl_policy_runs/v1_p0_win/semantic_nb_policy.json --sample-index 0 --top-k 5
```

样本：

```text
opening: 调和之天救龙 / 同调超车 / 效果遮蒙者 / 灰流丽 / 灰流丽
route_stage: init
before_state: field:[] gy:[] hub:None ns:avail
```

gold：

```text
SPELL_ACTIVATE|同调超车|STARTER_ACTIVATION|同调超车
```

top1 prediction：

```text
SPELL_ACTIVATE|同调超车|STARTER_ACTIVATION|同调超车
```

## 当前边界

1. 这是语义动作模型，不是完整 bot。
2. 没有接 OCGCore legal action adapter。
3. 没有使用神经网络。
4. 没有使用真胜率反传。
5. exact label 很细，包含 target，因此 top1 不是唯一评价标准。
6. `terminal_built` 阶段最难，因为盖牌、保护牌、终端后续选择更分散。

## 下一步

建议顺序：

1. 做 `semantic_to_legal_action` adapter。
2. 用 OCGCore fixed scenario 检查 policy top-k 能否命中合法动作。
3. 加 `clean_win` 和 `interrupted_win` 两个 curriculum 模型作对比。
4. 等后续约 600 局数据进来后，重建 `trajectory_corpus` 并训练 `v2`。
5. 再考虑 MLP/Transformer policy 或离线 RL。

当前 v1 的定位：

```text
可解释 SL baseline + OCGCore 搜索先验
```
