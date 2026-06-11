# SL Policy 训练材料清单

> 训练 KT 先攻 T1 的 SL policy(行为克隆 / SL bootstrap)需要的全部材料导览。
> Codex 那边直接拿这份清单按节加载。
> 边界:**OCGCore 是规则真相**(速度/连锁/合法性都问它);本清单只列"OCGCore 不知道的战术语义、真人数据、价值信号"。

---

## 🎯 一句话:训练 SL policy 至少要 5 类输入

| 类别 | 给 policy 用作 | 必需 |
|---|---|---|
| **A 真人 trajectory** | 行为克隆 ground truth(state→action 训练对) | ⭐⭐⭐ |
| **B 卡知识** | 卡的输入特征 + 角色嵌入 | ⭐⭐ |
| **C combo / 路线先验** | 初始化的动作偏好(避免随机起步) | ⭐⭐ |
| **D 手坑 / 干扰知识** | 让 policy 学到对干扰的反应模式 | ⭐⭐ |
| **E reward / 价值信号** | 训练时的目标(SL 后接 RL 时立刻要) | ⭐⭐⭐ |

下面按类列出对应文件 + 大小 + 用途。

---

## A. 真人 trajectory(SL 直接训练数据)⭐⭐⭐

### A1. 先攻 KT(P0=KT)— 主原料

| 文件 | 内容 | 加载 |
|---|---|---|
| **`alphakt_kb/trajectory_corpus.jsonl`** | **588 条**(12 MB)平均 23 步/局,P0_win 411/P0_lose 177,428 局含干扰 | `load_trajectories(filter_fn)` |
| `alphakt_kb/trajectory_corpus_meta.json` | 先攻 corpus 统计 | `trajectory_meta()` |
| `alphakt_kb/examples.json` | 6 条手工挑的高质量示例(路径A/B/F+一鱼两吃+绕过OTM) | `load_module("examples")` |

### A2. 后攻 KT(P1=KT,对手是各种卡组)— 学手坑/解场

| 文件 | 内容 | 加载 |
|---|---|---|
| **`alphakt_kb/back_attack_corpus.jsonl`** | **556 条**(14 MB)KT_win 177/KT_lose 379,平均 85 步含双方,KT 主动 20/局,跨 2.46 回合;对手卡组前 5:混沌(107)/耀圣(48)/烙印(48)/烙印+混沌(30)/闪刀(24) | `load_back_attack_trajectories(filter_fn)` |
| `alphakt_kb/back_attack_corpus_meta.json` | 后攻 corpus 统计 | `back_attack_meta()` |

**先攻 trajectory 字段**(已经过 action_annotator 标注,含战术语义):
```python
{
  "game_id", "source": "clean"|"intr",
  "p0_name", "p1_name",
  "opening_hand": [5 张],
  "trajectory": [  # 平均 23 步
    {"step", "stage_no" (0-4), "route_stage",
     "action": {"type","card","card_used","meaning","confidence","tactical_goal","reason"},
     "resource_change", "before_state", "after_state",
     "opponent_action": {"card","interrupt_type"} | null}],
  "endboard_terminals": [...], "endboard_full": "...含盖牌...",
  "outcome": "P0_win" | "P0_lose" | "unknown",
  "had_interruption": bool, "n_steps": N
}
```

**后攻 trajectory 字段**(raw event 流,不含战术语义/状态机标注):
```python
{
  "game_id", "source": "back_attack_win"|"back_attack_lose",
  "kt_player": 1, "kt_name", "opponent_name", "opponent_deck",
  "first_player": "P0"|"P1",
  "opening_hand": [KT 的 5 张开手],
  "trajectory": [   # 平均 85 步含双方
    {"step", "turn", "phase",
     "actor": "kt"|"opponent",
     "action": {"type": event_type, "card", "card_id",
                "from_zone","to_zone","chain_no","amount"},
     "lp": {"p0", "p1"}}],
  "outcome": "KT_win"|"KT_lose",
  "n_steps": N, "kt_action_count": ~20, "turns_played": ~2.46
}
```

> ⚠️ **两个 corpus 都不含 `target` / `target_ctrl` 字段** — raw event 数据里的 target 卡名不可信(噪声,不是引擎结算的真实对象),会污染训练。需要"对象选择"的训练信号让 OCGCore 在自对弈时给出准确数据,不要从这两个 corpus 学。

**推荐子集**:
- ★ 先攻阶段1行为克隆:`P0_win and not had_interruption` → **118 条干净教材**
- ★ 先攻阶段2 robust:`P0_win and had_interruption` → **293 条带干扰胜局**(藏天救龙/落胤实操)
- ★ 后攻手坑学习:`KT_win` + `actor=='kt' and action.type in {activate, set}` → **177 局 KT 胜的手坑使用案例**
- ★ 后攻反例:`KT_lose` → **379 局**(看 KT 怎么输,反向学到该避免什么)

---

## B. 卡知识(policy 的输入特征 / 角色嵌入)⭐⭐

| 文件 | 内容 |
|---|---|
| `alphakt_kb/cards.json` | **36 张卡机器可读**:id / level / is_tuner / is_synchro / archetype(KT/outsider/generic/psy/branded) / **roles**(starter/hub/terminal/handtrap/bridge/material…) / hand_synchro / **starter_score**(模仿学习首动率) / 效果摘要 |
| `alphakt_kb/load_kb.py::cards_by_id/name/role` | 便捷查询 |
| `decklist.md` | 卡效果完整中文(人可读;OCGCore 是规则真相,这份是人维护的对照) |
| `~/Library/.../ygopro/cards.cdb` | OCGCore 卡库(必须,但 Codex 已接入) |

**给 policy 的关键字段**:`id` / `roles` / `archetype` / `starter_score` / `level` / `is_tuner`。
**不必当真相用**:effects 的 speed/trigger(OCGCore 知道,这里只是装饰)。

---

## C. Combo / 路线先验(SL bootstrap 动作偏好)⭐⭐

| 文件 | 内容 |
|---|---|
| **`alphakt_kb/combo_priors.json`** | 593 局**首动率打分**(同调超车 0.70 / 唱片师 0.51 / 旋钮手 0.47…) + starter 数→胜率(0张43%/1张82%/2张60%/3+张81%) + 核心终场频次 + 最高胜率主线 + 一卡/二卡/上限 combo |
| `alphakt_kb/examples.json` | 6 条标准展开链(可作初始 trajectory 样本) |
| `alphakt_kb/synchro_recipes.json` | 终端同调配方 + HAND_SYNCHRO 规则 |
| `alphakt_kb/search_priors.json` | 以终为始检索先验(每个检索点缺什么拿什么) |
| `kt_split/combo_records.csv` | 158 局真实展开记录(原始,可二次加工) |
| `kt_split/combo_dict.csv` | combo 去重字典 |
| `decklist.md` 的 Combo 知识书章节 | 一卡/二卡/上限 combo + **3 条标准动作流模板**(基础/标准/满配) |

**用法**:SL policy 起步时的动作 prior 可以从 `first_action_rate` 拉,避免随机起步导致训练不稳。

---

## D. 手坑 / 干扰知识(robust 学习材料)⭐⭐

| 文件 | 内容 |
|---|---|
| **`alphakt_kb/handtrap_model.json`** | 8 张手坑:speed / **lethality_otm**(致命度,效果遮蒙者 0.78 最致命)/ **meta_weight**(分布权重)/ 机制射程 / **recoverability**(HAND_SYNCHRO+0.4/bridge+0.2/护航+0.3) / 暴露率公式 / 阶段系数 |
| `alphakt_kb/cards.json` 中 `roles=handtrap` 项 | 各手坑机器可读 |
| `decklist.md` 手坑章节 | 人可读效果文本 |
| `kt_split/annotated_interrupted_actions.jsonl` | **435 局命中手坑真实动作流** — 原始数据,SL 学到"被打断后怎么续" |
| `risk_evaluator_design.md` | 三因子风险模型设计依据 |

**关键统计**(已编码进 handtrap_model):效果遮蒙者过 OTM 率仅 22%、灰流丽 62%、調和 87%。

---

## E. Reward / 价值信号(SL → RL 立刻要)⭐⭐⭐

| 文件 | 内容 |
|---|---|
| **`alphakt_kb/reward_spec.json`** | 终端价值(★再混音手 +5、锁缚龙 +4、红印鉴 +2.5、B2B +3、响度战争 +2)+ shaping(make_otm/per_search/negate_count/opp_turn_interactable)+ 抗干扰韧性 +2/资源 +0.2/胜负 ±100 |
| `alphakt_kb/cards.json` 终端 `roles=terminal` | 各终端基础价值依据 |

⚠️ **当前仍是 shaping reward**,真正的胜率信号要靠 Codex 跑出 SL agent 后,从 episode 胜负反传回来训 value 网络。

---

## F. 状态机 / 决策树 / 行为树(规则化策略,可作 SL bootstrap 替代/对照)

| 文件 | 内容 |
|---|---|
| **`alphakt_kb/stages.json`** | 0-4 状态机机器可读(含 Stage2 非必经) |
| `alphakt_kb/chain_patterns.json` | 8 个自排连锁模式(OTM SEGOC/锁缚龙②/再混音手②对方回合/小丑封检索/灰流丽否定) |
| `alphakt_kb/action_space.json` | 语义动作空间(policy 输出层) |
| `alphakt_kb/semantic_action_map.json` | OCGCore selector → KT 语义动作 + prior |
| `kt_otm_planner.py` | **完整决策树 + 行为树 + next_action 实现(规则化策略)**——可作 SL bootstrap 的合成 trajectory 来源(若觉得 588 条真人数据不够) |
| `kt_copilot.py` | 完整流程包装,`--json` `--next` 模式可批量产 (state, action) 训练对 |
| `stage0_hand_recognition_design.md` | Stage0 设计依据(人可读) |
| `stage1_startup_planning_design.md` | Stage1 设计依据(人可读) |

**用法选项**:
- 用 588 条真人 trajectory 训 SL → 复现真人水平
- 也可用 kt_otm_planner 在合成状态下产更多 (state, action) → 复现规则水平
- 真实推荐:先真人 → SL agent → 看弱点 → 再决定是否补合成数据

---

## G. 规则约束 / 速度(OCGCore 是真相,这里是人可读对照)

| 文件 | 内容 |
|---|---|
| `ygo_rules.md` | 咒文速度 SS1/2/3 + 效果类型 + 召唤 + 连锁(含 SEGOC) + KT 卡速度表 |
| `alphakt_kb/cards.json` 的 spell_speed/effects | 装饰性记录(OCGCore 才是真相) |

⚠️ **不要把这里的 speed 当合法性约束传给 RL**——OCGCore 的 `SELECT_CHAIN` 等 packet 才是真合法动作集。

---

## H. 加载 / 校验工具

| 文件 | 用途 |
|---|---|
| **`alphakt_kb/load_kb.py`** | 统一加载入口:`load_kb()` / `load_module()` / `cards_by_id/name/role` / `kt_engine_cards()` / `load_trajectories(filter_fn)` / `trajectory_meta()` / `check_integrity()` |
| `build_alphakt_kb.py` | 单源汇编脚本(改知识只改这里→重跑) |
| `build_trajectory_corpus.py` | 先攻 trajectory_corpus 生成脚本(可重跑) |
| `build_back_attack_corpus.py` | 后攻 back_attack_corpus 生成脚本(可重跑) |
| `alphakt_kb/README.md` | alphakt_kb 消费说明 |

---

## I. 原始数据(corpus 的来源,可二次加工)

如果 trajectory_corpus 不够细,可以从这里再次提取。

| 文件 | 内容 |
|---|---|
| `/Users/remark/Downloads/kt_split/annotated_clean_actions.jsonl` | 先攻无干扰 158 局标注(逐动作 + 战术语义) |
| `/Users/remark/Downloads/kt_split/annotated_interrupted_actions.jsonl` | 先攻有干扰 435 局标注 |
| `/Users/remark/Downloads/kt_split/combo_records.csv` | 158 局完整 endboard(含盖牌) |
| `/Users/remark/Downloads/KT对局数据集.csv` | 593 局元数据(开手/胜负/玩家/卡组) |
| `/Users/remark/Downloads/KT动作流.csv` | 原始事件流(每个 event,未聚合) |
| `KT_raw_files/*.yrp3d.raw` | 原始录像(可重解析) |

---

## J. 项目背景文档(给人看,不喂训练)

| 文件 | 用途 |
|---|---|
| `README.md` | 系统总览 + 5 步状态机 + 数据基线 |
| `PROGRESS_SUMMARY.md` | 整体训练系统进度(OCGCore env + 流水线 + 当前缺口) |
| `alphakt_kb/README.md` | alphakt_kb 12 模块详细说明 + 给 alphaKT 的消费建议 |
| `risk_evaluator_design.md` | 风险评估设计 |

---

## ⚡ Codex 那边的最小接入示例

```python
import sys
sys.path.insert(0, "/Users/remark/Documents/游戏王/KT")
from alphakt_kb.load_kb import (
    load_kb, load_module,
    load_trajectories, trajectory_meta,                          # 先攻
    load_back_attack_trajectories, back_attack_meta,             # 后攻
    cards_by_id, cards_by_role, kt_engine_cards,
)

# 1. 战术知识(12 模块)
kb = load_kb()
combo_prior = kb["combo_priors"]; reward = kb["reward_spec"]
handtrap = kb["handtrap_model"]; stages = kb["stages"]

# 2a. 先攻 SL 训练数据(588 条,KT=P0,12 MB)
for traj in load_trajectories(lambda t: t["outcome"] == "P0_win"):
    for step in traj["trajectory"]:
        s_before, action = step["before_state"], step["action"]
        # (s_before, action) → 先攻 SL 训练对

# 2b. 后攻 SL 训练数据(556 条,KT=P1,14 MB)
for traj in load_back_attack_trajectories(lambda t: t["outcome"] == "KT_win"):
    for step in traj["trajectory"]:
        if step["actor"] == "kt":                # 只取 KT 自己的动作
            action = step["action"]
            # 学 KT 后攻怎么用手坑/解场(对各种卡组)

# 3. 卡特征(给 policy 网络做嵌入)
for cid, card in cards_by_id().items():
    role_tags = card["roles"]; archetype = card["archetype"]
    starter_score = card.get("starter_score")

# 4. corpus 统计
print(trajectory_meta()["by_outcome"])           # 先攻 P0_win/P0_lose
print(back_attack_meta()["top_opponent_decks"])  # 后攻面对的对手卡组分布
```

---

## 🚫 不属于 SL 训练材料(列出避免混入)

| 是什么 | 为什么不喂训练 |
|---|---|
| `decklist.md` 全文 | 人可读对照,机器版在 cards.json |
| `ygo_rules.md` | 规则真相在 OCGCore |
| `stage*_design.md` | 设计依据文档,内容已数值化进 stages.json |
| `KT_Copilot.md` 老版总览 | 已被 README.md 替代 |
| `~/.claude/.../memory/*.md` | Claude 的工作记忆,与训练无关 |

---

## 📦 一键打包给 Codex 的"训练材料 manifest"

```
alphakt_kb/
├── trajectory_corpus.jsonl              ★ 先攻 588 条(12 MB,KT=P0)
├── trajectory_corpus_meta.json          ★ 先攻 corpus 统计
├── back_attack_corpus.jsonl             ★ 后攻 556 条(14 MB,KT=P1)
├── back_attack_corpus_meta.json         ★ 后攻 corpus 统计
├── cards.json                           ★ 卡知识
├── combo_priors.json                    ★ 首动率/路线
├── handtrap_model.json                  ★ 干扰模型
├── reward_spec.json                     ★ 价值信号
├── stages.json                            状态机
├── chain_patterns.json                    连锁模式
├── action_space.json                      动作空间
├── semantic_action_map.json               selector → 语义
├── search_priors.json                     检索先验
├── synchro_recipes.json                   同调配方
├── examples.json                          高质量样本
├── index.json                             模块索引
├── load_kb.py                             统一加载器(含 4 个流式接口)
└── README.md                              消费说明

补充原始数据(若 corpus 不够):
/Users/remark/Downloads/kt_split/annotated_*.jsonl     (先攻原始标注)
/Users/remark/Downloads/kt_split/后攻_胜.csv           (后攻原始事件流 win)
/Users/remark/Downloads/kt_split/后攻_负.csv           (后攻原始事件流 lose)
/Users/remark/Downloads/kt_split/combo_records.csv     (158 局 endboard)
/Users/remark/Downloads/KT对局数据集.csv               (元数据 + 双方 opening_hand)
```

→ Codex 拿这 18 个文件 + 5 个原始数据,**SL policy 训练的全部材料齐备**(先攻 + 后攻)。

---

*维护:任何材料更新都从 `build_alphakt_kb.py` 和 `build_trajectory_corpus.py` 重跑生成,保证一致性。*
