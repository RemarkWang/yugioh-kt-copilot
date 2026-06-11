# KT AlphaGo-like Bot 工作进度总结

更新时间：2026-06-01  
项目根目录：`/Users/remark/Documents/游戏王/KT`

## 当前目标

为「杀手级调整曲」卡组构建一个接近 AlphaGo 思路的 Yu-Gi-Oh bot 训练系统：

1. 用 OCGCore 做本地规则裁判。
2. 用 YGOPro2 的真实卡表和卡片脚本做可重置模拟。
3. 从真人回放和知识书中得到初始模仿能力。
4. 在固定标准场景中让 bot 通过模拟、打分、搜索，逐步学会复杂卡片用途和玩家意图。

当前阶段不是“完整天梯 AI”，而是先搭出可控训练环境，用来研究：

- 防灰
- 防泡
- 中 G 后是否停牌
- 落胤与圣女躲泡影
- 同调超车检索/特招两种选择的风险
- 看似亏牌路线背后的未来收益

## 已完成

### 0. SL policy v1

已训练第一版语义级 Supervised Learning policy。

训练入口：

```bash
python3 -m sl_policy.train --preset p0_win --seed 42 --run-name v1_p0_win --write-expanded
```

模型产物：

```text
sl_policy_runs/v1_p0_win/semantic_nb_policy.json
sl_policy_runs/v1_p0_win/report.json
sl_policy_runs/v1_p0_win/expanded_samples.jsonl
```

训练数据：

- 411 局 P0 胜局。
- 9,840 个 step-level 样本。
- 293 局带干扰胜局。
- 1,206 种 semantic action label。

测试集结果：

- exact top1：0.3872
- exact top5：0.6025
- action type top1：0.6327
- card top1：0.4561
- meaning top1：0.6884

详情见 `SL_POLICY_V1_REPORT.md`。

### 0.5 Combo duel v1

根据本次目标修正，已新增可执行的 combo-first policy：

```text
kt_ocgcore_env/combo_duel.py
```

它读取 YGOPro2 `杀手.ydk`，双方各随机摸 5 张，用 KT combo 规则驱动 OCGCore legal actions，并推进到 `MSG_WIN`。

核心逻辑：

- 先做 OTM（音轨制作人）作为 hub。
- 再做锁缚龙、再混音手、红印鉴、B2B、响度战争等终端。
- 没有更多 combo 动作后进入战斗。
- 当前默认关闭主动手坑连锁，先保证 combo 与胜负推进。

验证：

- seed 42：237 steps，P1 胜。
- seed 1-10：全部在 255-436 steps 内出现 winner。
- 批量日志 `fallback_count=0`，`retry_count=0`。

详情见 `COMBO_DUEL_V1_REPORT.md`。

### 0.6 YRP3DPRX sample extraction

已从 `KT_raw_files/` 截取 6 个 `.yrp3d.raw` 样本到：

```text
sample_replays/yrp3d_v1/
```

这些文件实际是 `YRP3DPRX` 容器，每个样本内含 3 段 `yrp2` 对局。新增提取工具：

```text
tools/extract_yrp2_from_yrp3d_prx.py
```

已从 6 个原始样本提取出 18 个可独立读取的 `.yrp2`：

```text
sample_replays/yrp3d_v1/extracted_yrp2/
sample_replays/yrp3d_v1/manifest.json
```

抽测结果：提取出的 `.yrp2` 可以被 `tools/yrp_replay_log.py` 读出起手、玩家、行动纪要和推断胜负。

### 0.7 Replay tape v1

已新增 OCGCore 模拟对局的无损复刻账本：

```text
kt_ocgcore_env/replay_tape.py
```

`combo_duel.py` 现在默认额外写出 replay tape，记录：

- 双方完整 main / extra 卡组顺序
- LP / 起手数 / 抽卡数 / duel options
- 初始 observation 和 SELECT 原始包
- 每一步 chosen action
- 每一步 `set_responsei/set_responseb` 的原始 response
- response 的 YRP wire payload
- pre/post 原始 engine events
- 最终胜者和原因

已生成并验证：

```text
training_runs/combo_duel_seed42.replay_tape.json
```

验证命令：

```bash
python3 -m kt_ocgcore_env.replay_tape verify training_runs/combo_duel_seed42.replay_tape.json
```

结果：

- `verified=true`
- response 数：237 / 237
- mismatch：0
- final winner：P1
- reason：1

这表示现在可以不运行 policy，只靠 replay tape 复刻同一局 OCGCore 对局。下一步是在此基础上写 `.yrp2` exporter。

### 0.8 Replay tape to YRP2/YRP3D/YRP1 pipeline

已新增导出工具：

```text
tools/export_replay_tape_to_yrp.py
tools/convert_yrp2_to_yrp1.py
tools/verify_yrp2_exact.py
```

完成一条端到端流程：

1. 随机 seed 生成 KT mirror 卡组顺序和起手。
2. 导入 OCGCore 进行完整对局。
3. 记录 replay tape。
4. 将 replay tape 导出为 `.yrp2`。
5. 将 `.yrp2` 包装为 `YRP3DPRX` `.yrp3d.raw`。
6. 从 `.yrp3d.raw` 反向抽出 `.yrp2`，并确认字节一致。
7. 将 `.yrp2` 转换为旧式 `yrp1` `.yrp`，供 YGOPro replay 入口尝试读取。

本次样本：

```text
training_runs/yrp3d_pipeline_seed405198438/
```

验证结果：

- seed：`405198438`
- steps / responses：`332`
- winner：`P1`
- reason：`1`
- replay tape verify：通过，mismatch `0`
- YRP2 exact verify：通过
- YRP3D extract compare：通过
- YRP2-magic `.yrp` exact verify：通过，文件为 `training_runs/yrp3d_pipeline_seed405198438/mirror_seed405198438.ygopro2.yrp`
- YRP1 `.yrp` current-core exact verify：通过，转换文件为 `training_runs/yrp3d_pipeline_seed405198438/mirror_seed405198438.ygopro.yrp`

后续修正：

- 发现旧 `tools/yrp_replay_log.py` 的兼容/lookahead 回放路径会让合成 AlphaKT replay 的 response 对齐漂移，表现为 20 多回合几乎全 pass、LP 不变。
- 已改为优先使用 exact response playback；如果 exact 路径没有确认胜负，再回退旧兼容模式。
- `training_runs/yrp3d_pipeline_seed405198438/mirror_seed405198438.replay_log.txt` 已重新生成，现在与 exact verifier 一致。

YRP1 转换注意事项：

- `yrp2` 有 8 个 replay seed 和 start-player header field；旧 `yrp1` 只有 0x0C 的单 seed 字段。
- 转换器会把 `yrp2` 的 `seed[0]` 写入 `yrp1` 0x0C，并原样保留压缩后的 duel payload。
- 本地 current-core exact verifier 可完整跑到 P1 胜；强制走 deprecated single-seed `create_duel(seed)` 路径时，这个由 `yrp2` 降级来的样本不能自然结束。
- 因此，当前 MyCard/YGOPro2 类客户端优先使用 YRP2-magic `.yrp`；真正旧 YGOPro 单 seed 客户端要想稳定播放，应从一开始用 legacy single-seed 模式生成 replay tape。

### 1. OCGCore 本地规则环境

已建立 `kt_ocgcore_env/`，可以启动一个可重置的 OCGCore duel。

已支持：

- 读取本地 OCGCore 动态库或 YGOPro2 bundle。
- 从 MyCardLibrary 的 `cards.cdb` 读取卡片数据。
- 从 MyCardLibrary 的 script 目录读取卡片 Lua 脚本。
- 创建双方镜像对局。
- 固定 seed 重置环境。
- 查询双方可见区域状态。
- 输出手牌、场地、墓地、除外、额外等区域快照。
- 将 OCGCore 等待响应的消息解析成 legal action。

目前已覆盖的核心选择消息：

- `SELECT_IDLECMD`
- `SELECT_CHAIN`
- `SELECT_CARD`
- `SELECT_EFFECTYN`
- `SELECT_YESNO`
- `SELECT_OPTION`
- `SELECT_PLACE`
- `SELECT_POSITION`
- `SELECT_BATTLECMD`
- `SELECT_TRIBUTE`
- `SELECT_COUNTER`
- `SELECT_SUM`
- `SELECT_DISFIELD`
- `SORT_CARD`
- `SELECT_UNSELECT_CARD`
- `CONFIRM_DECKTOP`
- `CONFIRM_CARDS`

### 2. 知识书结构化

已有 `build_alphakt_kb.py`，用于生成机器可读的 alphaKT 知识库。

生成结果位于 `alphakt_kb/`，包括：

- 卡片角色与标签
- 行动空间
- 手坑模型
- 搜索先验
- 连锁模式
- 同调素材/终场价值
- reward 规格
- 语义动作映射

训练环境现在通过 `kt_ocgcore_env/alphakt_knowledge.py` 读取这些知识，而不是只依赖手写规则。

### 3. 日志、语义标注和奖励

已建立一条基础数据流水线：

```text
OCGCore 对局/场景
  -> JSONL transition log
  -> action_semantics 语义标注
  -> reward_model 初步打分
  -> log_report 覆盖率报告
```

相关模块：

- `episode_logger.py`：记录 transition。
- `action_semantics.py`：标注动作意图、风险窗口、互动关系。
- `reward_model.py`：给 transition 加初步 reward。
- `log_report.py`：统计 selector/action/semantic 覆盖情况。

这些 reward 仍是 shaping reward，不是最终胜率模型。

### 4. YGOPro2 真实卡表接入

已确认当前固定卡表使用 YGOPro2 的 deck 文档：

```text
/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/deck/杀手.ydk
```

新增 `kt_ocgcore_env/ydk_loader.py`：

- 读取 `.ydk`。
- 优先解析 YGOPro2 deck 目录。
- 区分 main / extra / side。
- 支持构造固定起手牌。

注意：OCGCore 当前插入卡组时，最后插入的牌先被抽到，因此固定起手牌会以反序放在 deck 尾部。

### 5. 固定镜像手坑场景

新增 `kt_ocgcore_env/fixed_scenario.py`。

当前默认场景：

```text
scenario: mirror_killer_handtraps
deck: 杀手.ydk
P0: 展开方
P1: 手坑方
```

P0 固定起手：

- 杀手级调整曲·唱片师
- 杀手级调整曲·提示员
- 同调超车
- 落胤与圣女
- 杀手级调整曲·混音手

P1 固定起手：

- 增殖的G
- 无限泡影
- 灰流丽
- 效果遮蒙者
- 屋敷童

当前已能模拟出关键互动：

```text
P0 通召 唱片师
P0 发 唱片师 效果
P1 连锁 无限泡影
P0 连锁 落胤与圣女
P1 后续继续投入 遮/增G/灰/屋敷童
```

这说明系统已经能在 OCGCore 真实规则下复现“落胤与圣女帮助 starter 躲泡影”这一类复杂用途的原型场景。

## 验证结果

已运行：

```bash
python3 build_alphakt_kb.py
python3 -m alphakt_kb.load_kb --check
python3 -m py_compile kt_ocgcore_env/*.py alphakt_kb/load_kb.py
python3 -m kt_ocgcore_env.smoke_test --seed 1 --steps 5 --actions
python3 -m kt_ocgcore_env.fixed_scenario --deck 杀手 --scenario mirror_killer_handtraps --handtrap-plan imperm_first --steps 80 --out training_runs/fixed_killer_handtrap.jsonl
python3 -m kt_ocgcore_env.action_semantics training_runs/fixed_killer_handtrap.jsonl --out training_runs/fixed_killer_handtrap_semantic.jsonl
python3 -m kt_ocgcore_env.reward_model training_runs/fixed_killer_handtrap_semantic.jsonl --out training_runs/fixed_killer_handtrap_semantic_scored.jsonl
python3 -m kt_ocgcore_env.log_report training_runs/fixed_killer_handtrap_semantic.jsonl
```

固定场景结果：

- 记录数：80
- `fallback_count`：0
- `retry_count`：0
- semantic reward：10.59
- 出现手坑互动：无限泡影、效果遮蒙者、增殖的G、灰流丽、屋敷童
- 出现保护/改线互动：落胤与圣女

尝试过完整对局：

```bash
python3 -m kt_ocgcore_env.fixed_scenario --deck 杀手 --scenario mirror_killer_handtraps --handtrap-plan imperm_first --steps 2000 --out training_runs/full_duel_killer_handtrap.jsonl
```

结果：跑到 2000 个选择点仍未自然结束。  
判断：这不是规则环境问题，而是当前 policy 只是优先级脚本，还不是完整对局 bot。

## 当前系统缺口

### 1. 对局策略层

目前 policy 能在固定窗口做简单优先级选择，但还不会完整打牌。

缺少：

- 什么时候继续展开。
- 什么时候停牌。
- 什么时候进战阶。
- 什么时候抢血。
- 对方回合怎么操作。
- 资源保留与风险控制。

### 2. 标准训练场景生成器

需要把“复杂卡片用途”变成可批量模拟的训练题。

优先场景：

1. 唱片师吃泡，是否用落胤与圣女躲泡。
2. 同调超车选择检索还是特招。
3. 中增殖的G后继续展开还是停牌。
4. 提示员吃灰后的补线。
5. 防陨石前后终场差异。

### 3. 终场评分器

需要从“单步 reward”升级到“路线终场分”。

评分项建议：

- 终场阻抗数量。
- 续航资源。
- 吃掉对手手坑的数量和价值。
- 我方剩余手牌。
- 被增殖的G抽几张。
- 是否暴露在锁鸟/陨石风险下。
- 对手回合是否还能互动。

### 4. 搜索/rollout 层

下一步应做：

```text
给定手牌
  -> 枚举合法路线 A/B/C
    -> 枚举对手手坑响应
      -> 模拟到阶段终点
        -> 计算终场分
          -> 选期望最高的路线
```

这才是 AlphaGo-like bot 的核心雏形。

### 5. 对手模型

当前 P1 是固定优先级手坑脚本。

后续需要多个 opponent profile：

- 见检索就灰。
- 见召唤效果就泡。
- 增殖的G尽早开。
- 等关键点再丢。
- 新手乱丢。

### 6. 学习闭环

神经网络/离线强化学习应在以下闭环稳定后再接入：

```text
生成场景
  -> 枚举动作
  -> OCGCore 模拟
  -> 终场评分
  -> 记录样本
  -> 更新策略
  -> 再模拟
```

## 文件整理

### 项目主目录

```text
/Users/remark/Documents/游戏王/KT
```

### 外部依赖

| 用途 | 路径 |
| --- | --- |
| YGOPro2 固定卡表 | `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/deck/杀手.ydk` |
| YGOPro2 卡片数据库 | `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/cdb/cards.cdb` |
| YGOPro2 脚本目录 | `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/script` |
| YGOPro2 扩展脚本目录 | `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/expansions/script` |
| 本地 OCGCore | `/Users/remark/ygopro-core/build/libocgcore.dylib` |
| YGOPro2 OCGCore bundle | `/Users/remark/Library/Application Support/MyCardLibrary/ygopro2/YGOPro2.app/Contents/PlugIns/libocgcore.bundle` |

### 核心源码

| 文件 | 用途 |
| --- | --- |
| `kt_ocgcore_env/core.py` | ctypes 连接 OCGCore，加载卡片数据库和 Lua 脚本 |
| `kt_ocgcore_env/env.py` | 可重置 duel 环境 |
| `kt_ocgcore_env/legal_action_mapper.py` | 将 OCGCore 消息解析成 legal action |
| `kt_ocgcore_env/state_query.py` | 查询可见卡片状态 |
| `kt_ocgcore_env/constants.py` | OCGCore 常量 |
| `kt_ocgcore_env/ydk_loader.py` | 读取 `.ydk` 和构造固定起手 |
| `kt_ocgcore_env/fixed_scenario.py` | 固定镜像手坑场景 runner |

### 知识与语义

| 文件 | 用途 |
| --- | --- |
| `build_alphakt_kb.py` | 生成 alphaKT 结构化知识库 |
| `alphakt_kb/*.json` | 生成后的卡片、手坑、reward、先验、连锁知识 |
| `alphakt_kb/load_kb.py` | 知识库完整性检查 |
| `kt_ocgcore_env/alphakt_knowledge.py` | 环境读取知识库的适配层 |
| `kt_ocgcore_env/card_taxonomy.py` | 卡片角色和标签 |
| `kt_ocgcore_env/action_semantics.py` | 动作语义标注 |
| `kt_ocgcore_env/reward_model.py` | transition reward 标注 |

### 日志与报告

| 文件 | 用途 |
| --- | --- |
| `kt_ocgcore_env/episode_logger.py` | 普通 episode JSONL 记录 |
| `kt_ocgcore_env/log_report.py` | selector/action/semantic 统计报告 |
| `training_runs/fixed_killer_handtrap.jsonl` | 固定手坑场景原始日志 |
| `training_runs/fixed_killer_handtrap_semantic.jsonl` | 固定手坑场景语义日志 |
| `training_runs/fixed_killer_handtrap_semantic_scored.jsonl` | 固定手坑场景打分日志 |
| `training_runs/full_duel_killer_handtrap.jsonl` | 完整对局尝试日志，未自然结束 |

### 早期数据与参考

| 目录/文件 | 用途 |
| --- | --- |
| `KT_raw_files/` | 原始 YGO replay 文件 |
| `tools/yrp3d_parser.py` | YRP3D 解码器副本 |
| `tools/yrp_engine.py` | OCGCore replay runner 参考 |
| `tools/yrp_replay_log.py` | replay 日志与 SELECT 解析参考 |
| `kt_split/` | 已导出的动作流、干扰标注、状态机、知识表 |
| `kt_structured/` | 结构化 replay 特征表 |
| `decklist.md` | 早期卡表记录，当前固定模拟以 YGOPro2 `杀手.ydk` 为准 |

## 建议下一步

下一步不要继续追求完整对局。优先做“标准训练场景系统”：

1. 定义 `ScenarioSpec`：起手、对手手坑、目标阶段、评分函数。
2. 做 `route_rollout.py`：给定场景枚举路线并模拟。
3. 做 `endboard_score.py`：把终场转换成可比较分数。
4. 先实现 5 个 KT 训练题。
5. 再考虑把这些样本喂给 imitation/RL 模型。

当前最重要的判断：  
规则裁判、卡表、日志、语义、固定场景都已经打通；真正缺的是“训练题 + 搜索 + 终场评分 + 对手模型”。
