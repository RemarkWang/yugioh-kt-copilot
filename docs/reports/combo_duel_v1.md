# Combo Duel v1 报告

更新时间：2026-06-01

## 目标修正

这轮目标从“离线 SL 分类指标”修正为：

```text
让 policy 能在 OCGCore 真实规则下完成 combo，并把双方随机 5 手牌镜像对局推进到胜负。
```

因此当前重点不是神经网络，而是把 KT 的 combo 逻辑、状态机、行为树/决策树资料先落到 legal action 执行层。

## 新增模块

```text
kt_ocgcore_env/combo_duel.py
```

作用：

- 读取 YGOPro2 `杀手.ydk`。
- 双方使用同一 KT 卡组。
- 双方各随机摸 5 张。
- 用 combo-first policy 操作 OCGCore legal actions。
- 先展开，再进战斗，直到出现 `MSG_WIN` 或达到 step cap。

运行命令：

```bash
python3 -m kt_ocgcore_env.combo_duel --deck 杀手 --seed 42 --steps 1500 --out training_runs/combo_duel_seed42.jsonl
```

## 学到并落地的 combo 主线

核心目标：

```text
先做 OTM（杀手级调整曲·音轨制作人）
  -> 以 OTM 作为 hub
  -> 尽量做锁缚龙 / 再混音手 / 红印鉴 / B2B / 响度战争
  -> 无更多 combo 动作后进入战斗
```

来自资料：

- `alphakt_kb/combo_priors.json`
- `alphakt_kb/search_priors.json`
- `alphakt_kb/synchro_recipes.json`
- `alphakt_kb/examples.json`
- `alphakt_kb/stages.json`
- `kt_split/kt_decision_state_machine.yaml`
- `kt_split/kt_transition_rules.md`

## 当前 policy 行为

主阶段优先级：

1. 同调召唤/特殊召唤额外核心怪。
2. 发动 starter/extender。
3. 通召 KT starter。
4. 检索/特召需要的 deck target。
5. 选择同调素材。
6. 没有更多 combo 行动后进入战斗。
7. 可攻击就攻击，否则结束阶段。

终端优先级：

```text
OTM
锁缚龙
再混音手
红印鉴
B2B
响度战争
噼啪削波手
```

检索优先级按上下文调整，例如：

- `同调超车`：优先展示再混音手并找混音手。
- `唱片师`：优先补旋钮手/混音手。
- `提示员`：优先拉唱片师。
- `混音手`：优先找提示员/唱片师。
- `OTM`：优先补混音手、提示员、酒吧、KT 同调。

## 关键修正

### 1. 主阶段误过回合

早期 bug：

```text
SELECT_IDLECMD 里看到 to_end_phase，就被当成战斗阶段结束处理。
```

结果是开局有 starter 也直接过。

修正：

```text
主阶段先执行 combo idle actions，只有没有 combo action 时才 battle/end。
```

### 2. 盖放动作循环

早期 bug：

```text
set_spell_trap -> SELECT_PLACE count=0 -> 又回到 set_spell_trap
```

修正：

```text
v1 暂时关闭盖放保护牌，先保证 combo 和胜负推进。
```

### 3. 多选卡导致 MSG_RETRY

早期 bug：

```text
SELECT_CARD 需要选 2 张时，legal_action_mapper 只暴露单张 candidate。
policy 回 1 张后 OCGCore 进入 MSG_RETRY。
```

修正：

```text
legal_action_mapper 增加 select_cards，多卡组合现在会生成合法 response。
```

## 单局示例：seed 42

命令：

```bash
python3 -m kt_ocgcore_env.combo_duel --deck 杀手 --seed 42 --steps 1500 --out training_runs/combo_duel_seed42.jsonl
```

结果：

| 项 | 值 |
| --- | ---: |
| steps | 237 |
| ended | true |
| winner | P1 |
| reason | 1 |

P0 起手：

- 杀手级调整曲·混音手
- 杀手级调整曲·唱片师
- 同调超车
- 点唱机酒吧“杀手级调整曲”
- 杀手级调整曲同调

P1 起手：

- 灰流丽
- PSY骨架驱动者
- 同调超车
- 杀手级调整曲·唱片师
- 无限泡影

关键 P0 展开片段：

```text
同调超车
KT同调
检索/特召混音手、唱片师
发动酒吧
通召唱片师
唱片师检索旋钮手
唱片师 + 手牌旋钮手 -> OTM
OTM + 旋钮手触发
检索 KT同调 / 提示员
OTM + 唱片师 -> 锁缚龙
混音手 + 唱片师 -> 再混音手
再混音手续航 -> 红印鉴
```

关键 P1 片段：

```text
同调超车
展示再混音手
找混音手
通召唱片师
唱片师找旋钮手
唱片师 + 旋钮手 -> 红印鉴
进入战斗
```

## 10 个随机 seed 批量结果

命令：

```bash
python3 - <<'PY'
import argparse, json
from kt_ocgcore_env.combo_duel import run_duel
for seed in range(1, 11):
    args=argparse.Namespace(deck='杀手', seed=seed, steps=1500, out=f'training_runs/combo_duel_seed{seed}.jsonl', handtraps=False)
    summary=run_duel(args)
    print(json.dumps({k:summary[k] for k in ['seed','steps','ended','winner','reason']}, ensure_ascii=False))
PY
```

结果：

| seed | steps | ended | winner | reason |
| ---: | ---: | --- | ---: | ---: |
| 1 | 427 | true | 1 | 1 |
| 2 | 317 | true | 1 | 1 |
| 3 | 271 | true | 0 | 1 |
| 4 | 301 | true | 1 | 1 |
| 5 | 405 | true | 1 | 1 |
| 6 | 436 | true | 1 | 1 |
| 7 | 320 | true | 0 | 1 |
| 8 | 255 | true | 1 | 1 |
| 9 | 282 | true | 1 | 1 |
| 10 | 345 | true | 1 | 1 |

覆盖统计：

- 总记录：3,359
- `fallback_count`: 0
- `retry_count`: 0
- `special_summon`: 81
- `normal_summon`: 53
- `activate`: 60
- `attack`: 38
- `select_cards`: 3

## 当前边界

1. `handtraps=False` 是当前默认。也就是说 v1 先学会 combo 和推进胜负，再接手坑博弈。
2. 盖放保护牌暂时关闭，避免 `select_place_none` 循环。
3. 胜利方式 `reason=1` 在本地 replay 工具中标记为效果胜利；此处先视为 OCGCore 已发出 `MSG_WIN`，后续要进一步解释每个 win reason。
4. 这仍不是最终 SL policy，而是 combo-first 可执行 policy。
5. 部分素材/检索选择仍是启发式，不是模型学习出的最优解。

## 下一步

推荐顺序：

1. 把 `combo_duel.py` 的动作选择拆成可训练 policy interface。
2. 接入 `sl_policy` 的语义预测作为 priority，而不是纯手写优先级。
3. 打开 `--handtraps`，先测试灰/泡/G 是否会破坏完整对局。
4. 为 win reason、LP、伤害、终场质量增加更细报告。
5. 再把后续约 600 局数据并入 corpus，训练 v2。
