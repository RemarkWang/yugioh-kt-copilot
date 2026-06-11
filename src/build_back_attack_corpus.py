# -*- coding: utf-8 -*-
"""把 kt_split/后攻_胜.csv + 后攻_负.csv 转成 KT 后攻 trajectory(SL 训练对)。

关键约定:
- 后攻文件里 **KT 是 P1**(player1),对手在 P0(各种卡组,非 mirror)。
- KT 开手在对局数据集的 `player1_opening_hand`。
- CSV 是逐 event 流(双方所有事件),不像先攻 annotated 有 meaning_label/stage_no/route_stage。
  → trajectory 字段对齐先攻 corpus 能对齐的部分,缺失项(战术语义/状态机阶段)留空。

输出:
- alphakt_kb/back_attack_corpus.jsonl   (每行一个 trajectory)
- alphakt_kb/back_attack_corpus_meta.json

Trajectory schema(每行):
{
  "game_id", "source": "back_attack_win" | "back_attack_lose",
  "kt_player": 1,                       # KT 是 P1
  "kt_name": "...", "opponent_name": "...",
  "opponent_deck": "...",               # 对手卡组名(KT 后攻面对各种卡组)
  "first_player": "P0" | "P1",
  "opening_hand": [KT 5 张开手],
  "trajectory": [
    {
      "step": N, "turn": t, "phase": "...",
      "actor": "kt" | "opponent",        # player==1=kt, 0=opponent
      "action": {
        "type": event_type,              # activate/summon/move_to_field/banish/set/to_grave/to_deck/to_extra/to_hand
        "card": "...", "card_id": ...,
        "from_zone": "...", "to_zone": "...",
        "chain_no": ..., "amount": "..."
        # target/target_ctrl 字段从 raw event 来的内容不可信(噪声),已不输出
      },
      "lp": {"p0": ..., "p1": ...}
    }, ...
  ],
  "outcome": "KT_win" | "KT_lose",
  "n_steps": N, "kt_action_count": ..., "turns_played": ...
}
"""
import csv
import json
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "alphakt_kb", "back_attack_corpus.jsonl")
META = os.path.join(ROOT, "alphakt_kb", "back_attack_corpus_meta.json")

WIN_CSV = "/Users/remark/Downloads/kt_split/后攻_胜.csv"
LOSE_CSV = "/Users/remark/Downloads/kt_split/后攻_负.csv"
GAME_INFO = os.path.expanduser("~/Downloads/KT对局数据集.csv")

# 主动动作(KT 用来训"该出什么")vs 状态变化(墓/抽等)
ACTIVE_EVENT = {"activate", "summon", "set", "move_to_field"}


def load_game_info() -> dict[str, dict]:
    """读对局数据集,获取 P1 开手 + 元数据。"""
    out = {}
    with open(GAME_INFO, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            p1_hand = [c.strip() for c in (row.get("player1_opening_hand") or "").split("、") if c.strip()]
            out[row["game_id"]] = {
                "P0": row.get("player0_name", ""),
                "P1": row.get("player1_name", ""),
                "winner": row.get("winner_name", ""),
                "first": row.get("first_player_name", ""),
                "p0_deck": row.get("player0_main_deck_name", ""),
                "p1_deck": row.get("player1_main_deck_name", ""),
                "p1_opening": p1_hand,
                "p0_result": row.get("player0_result", ""),
                "p1_result": row.get("player1_result", ""),
            }
    return out


def parse_int(v: str):
    try:
        return int(float(v))
    except Exception:
        return None


def parse_float(v: str):
    try:
        return float(v)
    except Exception:
        return None


def collect_events(csv_path: str) -> dict[str, list[dict]]:
    """按 game_id 收集事件行(保留原序)。"""
    games: dict[str, list[dict]] = defaultdict(list)
    with open(csv_path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            games[r["game_id"]].append(r)
    return games


def build_trajectory(events: list[dict]) -> tuple[list[dict], int, int]:
    """raw events → trajectory steps + kt_action_count + turns_played"""
    traj = []
    kt_active = 0
    turns_seen = set()
    for i, e in enumerate(events, start=1):
        ev_type = e.get("event_type", "")
        if not ev_type:
            continue
        player = parse_int(e.get("player", "")) or 0
        actor = "kt" if player == 1 else "opponent"
        turn = e.get("turn", "")
        if turn:
            turns_seen.add(turn)
        step = {
            "step": i,
            "turn": parse_int(turn),
            "phase": e.get("phase", ""),
            "actor": actor,
            "action": {
                "type": ev_type,
                "card": e.get("card_name", ""),
                "card_id": parse_int(e.get("card_id", "")),
                "from_zone": e.get("from_zone", ""),
                "to_zone": e.get("to_zone", ""),
                "chain_no": parse_int(e.get("chain_no", "")),
                # target/target_ctrl 字段从 raw event 来的内容不可信(噪声),不输出
                "amount": e.get("amount", ""),
            },
            "lp": {
                "p0": parse_int(e.get("lp0_after", "")),
                "p1": parse_int(e.get("lp1_after", "")),
            },
        }
        traj.append(step)
        if actor == "kt" and ev_type in ACTIVE_EVENT:
            kt_active += 1
    return traj, kt_active, len(turns_seen)


def determine_outcome(info: dict, source_tag: str) -> str:
    """优先 player1_result;其次 winner==P1_name;再 source 标签。"""
    p1r = (info.get("p1_result") or "").lower()
    if any(k in p1r for k in ("胜", "win")):
        return "KT_win"
    if any(k in p1r for k in ("负", "lose", "loss")):
        return "KT_lose"
    w = info.get("winner") or ""
    p1 = info.get("P1") or ""
    if w and p1:
        return "KT_win" if w == p1 else "KT_lose"
    # fallback by source
    return "KT_win" if "win" in source_tag else "KT_lose"


def main() -> int:
    info_map = load_game_info()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    n_total = n_skip_no_hand = n_skip_short = 0
    stats = {
        "by_source": defaultdict(int),
        "by_outcome": defaultdict(int),
        "by_opp_deck": defaultdict(int),
        "n_steps_total": 0,
        "kt_actions_total": 0,
        "turns_total": 0,
    }

    with open(OUT, "w", encoding="utf-8") as f_out:
        for csv_path, src in ((WIN_CSV, "back_attack_win"), (LOSE_CSV, "back_attack_lose")):
            if not os.path.exists(csv_path):
                continue
            games = collect_events(csv_path)
            for gid, events in games.items():
                info = info_map.get(gid)
                if not info or not info["p1_opening"]:
                    n_skip_no_hand += 1
                    continue
                traj, kt_act, turns = build_trajectory(events)
                if len(traj) < 5:
                    n_skip_short += 1
                    continue

                rec = {
                    "game_id": gid,
                    "source": src,
                    "kt_player": 1,
                    "kt_name": info["P1"],
                    "opponent_name": info["P0"],
                    "opponent_deck": info["p0_deck"],
                    "first_player": "P1" if info["first"] == info["P1"] else "P0",
                    "opening_hand": info["p1_opening"],
                    "trajectory": traj,
                    "outcome": determine_outcome(info, src),
                    "n_steps": len(traj),
                    "kt_action_count": kt_act,
                    "turns_played": turns,
                }
                f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_total += 1
                stats["by_source"][src] += 1
                stats["by_outcome"][rec["outcome"]] += 1
                stats["by_opp_deck"][info["p0_deck"] or "(未知)"] += 1
                stats["n_steps_total"] += len(traj)
                stats["kt_actions_total"] += kt_act
                stats["turns_total"] += turns

    meta = {
        "version": "v1",
        "scope": "KT 后攻局(KT=P1),逐事件流双方动作,不含战术语义/状态机阶段",
        "n_total": n_total,
        "n_skipped": {"no_p1_opening_hand": n_skip_no_hand, "too_short": n_skip_short},
        "by_source": dict(stats["by_source"]),
        "by_outcome": dict(stats["by_outcome"]),
        "avg_steps": round(stats["n_steps_total"] / max(1, n_total), 2),
        "avg_kt_actions_per_game": round(stats["kt_actions_total"] / max(1, n_total), 2),
        "avg_turns_per_game": round(stats["turns_total"] / max(1, n_total), 2),
        "top_opponent_decks": dict(sorted(stats["by_opp_deck"].items(), key=lambda x: -x[1])[:15]),
        "source_files": {
            "win": WIN_CSV, "lose": LOSE_CSV, "game_info": GAME_INFO,
        },
        "notes": [
            "KT 是 P1;对手在 P0 是各种卡组(非 mirror)",
            "每个 step.actor='kt'(player=1) 或 'opponent'(player=0)",
            "缺 meaning_label/stage_no/route_stage(那是先攻 T1 annotator 产物)",
            "训练价值:让 SL policy 学到 KT 怎么用手坑/解场/对各种对手反应",
        ],
    }
    with open(META, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"wrote: {OUT}")
    print(f"      {META}")
    print(json.dumps({
        "n_total": n_total,
        "n_skipped": meta["n_skipped"],
        "by_source": meta["by_source"],
        "by_outcome": meta["by_outcome"],
        "avg_steps": meta["avg_steps"],
        "avg_kt_actions_per_game": meta["avg_kt_actions_per_game"],
        "avg_turns_per_game": meta["avg_turns_per_game"],
        "top_opponent_decks(前5)": dict(list(meta["top_opponent_decks"].items())[:5]),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
