# Replay Tape v1 Report

更新时间：2026-06-01

## 目标

本阶段不是直接生成 `.yrp2/.yrp3d`，而是先记录一份可以完整复刻 OCGCore 模拟对局的底层账本。

YRP 类录像的核心不是视频帧，而是：

- 初始 duel 信息
- 双方完整 main/extra 卡组顺序
- LP / 起手数 / 抽卡数 / duel options
- 每次 OCGCore 等待输入时写入的 response 序列

只要这些信息齐全，就可以重新创建同一局 OCGCore 对局并逐步喂回 response。

## 新增文件

```text
kt_ocgcore_env/replay_tape.py
```

提供：

- `ReplayTapeRecorder`：运行时记录 replay tape。
- `response_to_tape()`：把 `set_responsei/set_responseb` 的值转成 YRP 可用 wire payload。
- `response_records_to_yrp_payload()`：生成未来写入 YRP2 的 response payload。
- `verify_tape()`：只靠 replay tape 复刻对局，并检查 SELECT 原始包、胜者、原因是否一致。

## 已接入

`kt_ocgcore_env/combo_duel.py` 现在默认额外写出 replay tape。

示例：

```bash
python3 -m kt_ocgcore_env.combo_duel \
  --deck 杀手 \
  --seed 42 \
  --steps 1500 \
  --out training_runs/combo_duel_seed42.jsonl \
  --tape-out training_runs/combo_duel_seed42.replay_tape.json
```

输出：

```text
training_runs/combo_duel_seed42.jsonl
training_runs/combo_duel_seed42.replay_tape.json
```

## Tape 内容

`combo_duel_seed42.replay_tape.json` 包含：

- `metadata`
  - deck path
  - seed
  - policy mode
  - handtrap setting
  - player names
  - card database path
  - script dirs
  - opening hands
- `init`
  - engine seed
  - shuffle flag
  - LP
  - hand count
  - draw count
  - duel options
  - P0/P1 main deck exact order
  - P0/P1 extra deck exact order
- `initial_observation`
  - first pending msg
  - first SELECT raw packet
  - raw engine events
  - field counts
- `steps[]`
  - step index
  - pending msg type
  - SELECT raw packet
  - chosen action
  - exact response
  - response wire bytes
  - pre/post raw engine events
- `final`
  - final observation
  - winner / reason
  - response count
  - YRP response payload hex

## 验证结果

验证命令：

```bash
python3 -m kt_ocgcore_env.replay_tape verify \
  training_runs/combo_duel_seed42.replay_tape.json
```

结果：

```json
{
  "verified": true,
  "consumed_responses": 237,
  "expected_responses": 237,
  "mismatch_count": 0,
  "final": {
    "winner": 1,
    "reason": 1,
    "ended": true
  }
}
```

## 当前边界

- 这一步已经能复刻 OCGCore 模拟对局。
- 还没有把 tape 写成二进制 `.yrp2`。
- 还没有把多个 `.yrp2` 包成 `YRP3DPRX`。
- `start_player` 字段需要在正式 YRP2 exporter 中和 YGOPro2 的头部字段对齐。

## 下一步

基于 replay tape 编写：

```text
tools/export_replay_tape_to_yrp2.py
```

目标是把：

```text
init deck blocks + response payload
```

压缩并写入标准 `.yrp2`，再用：

```bash
python3 tools/yrp_replay_log.py exported.yrp2
```

确认可读、可重放。
