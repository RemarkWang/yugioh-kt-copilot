# -*- coding: utf-8 -*-
"""把 kt_split 593 局标注 + 对局数据集 + combo_records 汇编成 SL 模仿学习训练对。

输出:alphakt_kb/trajectory_corpus.jsonl(每行一个 trajectory,JSONL)。
给 Codex 的 SL policy 行为克隆直接消费。

Trajectory schema(每行):
{
  "game_id": "...",
  "source": "clean" | "intr",
  "p0_name": "...", "p1_name": "...",
  "opening_hand": ["..."*5],
  "trajectory": [
    {
      "step": 1, "stage_no": 1, "route_stage": "init",
      "action": {"type": "NORMAL_SUMMON", "card": "...", "card_used": "...",
                 "meaning": "STARTER_ACTIVATION", "confidence": 0.9,
                 "tactical_goal": "...", "reason": "..."},
      # target 字段从 raw event 来的内容不可信(噪声),已不输出
      "resource_change": "+field:..., -ns",
      "before_state": "field:[] gy:[] hub:None ns:avail",
      "after_state":  "field:[...] gy:[] hub:None ns:used",
      "opponent_action": null | {"card":"...","interrupt_type":"...","chain_no":...}
    },
    ...
  ],
  "endboard_terminals": ["再混音手", "锁缚龙 锁镰"],
  "endboard_full":      "..."(从 combo_records 拿,含盖牌;若无则空串),
  "outcome": "P0_win" | "P0_lose" | "unknown",
  "had_interruption": true|false,
  "n_steps": N
}
"""
import csv
import json
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "alphakt_kb", "trajectory_corpus.jsonl")
META = os.path.join(ROOT, "alphakt_kb", "trajectory_corpus_meta.json")

CLEAN = "/Users/remark/Downloads/kt_split/annotated_clean_actions.jsonl"
INTR = "/Users/remark/Downloads/kt_split/annotated_interrupted_actions.jsonl"
COMBO = "/Users/remark/Downloads/kt_split/combo_records.csv"
GAME_INFO = os.path.expanduser("~/Downloads/KT对局数据集.csv")

# route_stage → stage_no(0-4 状态机映射)
STAGE_MAP = {
    "init": 1, "pre_hub": 1, "hub_active": 2,
    "post_hub": 3, "terminal_built": 3, "post_interrupt": 1,
}


def load_game_info() -> dict[str, dict]:
    """{game_id: {P0, P1, winner, opening, first_player, result}}"""
    out = {}
    with open(GAME_INFO, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            opening = [c.strip() for c in row.get("player0_opening_hand", "").split("、") if c.strip()]
            out[row["game_id"]] = {
                "P0": row.get("player0_name", ""),
                "P1": row.get("player1_name", ""),
                "winner": row.get("winner_name", ""),
                "first": row.get("first_player_name", ""),
                "opening": opening,
                "p0_result": row.get("player0_result", ""),
            }
    return out


def load_combo_endboards() -> dict[str, dict]:
    """combo_records 的 end_board 与 kt_won(补充元数据)"""
    out = {}
    if not os.path.exists(COMBO):
        return out
    with open(COMBO, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            out[row["game_id"]] = {
                "end_board": row.get("end_board", ""),
                "kt_won": row.get("kt_won", "").strip(),
                "expansion_path": row.get("expansion_path", ""),
                "t2_reactions": row.get("t2_reactions", ""),
            }
    return out


def load_annotations() -> tuple[dict[str, list], dict[str, str]]:
    """返回 ({game_id: [annotated_row,...]}, {game_id: 'clean'|'intr'})"""
    recs: dict[str, list] = defaultdict(list)
    src: dict[str, str] = {}
    for fn, tag in ((CLEAN, "clean"), (INTR, "intr")):
        with open(fn, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                recs[r["game_id"]].append(r)
                src[r["game_id"]] = tag
    return recs, src


def decide_outcome(info: dict, combo: dict) -> str:
    """优先级:player0_result > winner_name 比较 > combo.kt_won"""
    pr = (info.get("p0_result") or "").lower()
    if pr in ("win", "胜", "1"):
        return "P0_win"
    if pr in ("lose", "loss", "负", "0"):
        return "P0_lose"
    w = info.get("winner") or ""
    p0 = info.get("P0") or ""
    if w and p0 and w == p0:
        return "P0_win"
    if w and p0 and w != p0:
        return "P0_lose"
    kw = (combo or {}).get("kt_won", "")
    if kw == "True":
        return "P0_win"
    if kw == "False":
        return "P0_lose"
    return "unknown"


def build_trajectory(rs: list[dict]) -> tuple[list[dict], list[str], bool]:
    """从标注 rows 构造 trajectory + endboard 终端列表 + 是否被干扰过。"""
    rs_sorted = sorted(rs, key=lambda x: x["action_seq"])
    traj = []
    terminals = []
    had_intr = False
    for r in rs_sorted:
        # actor 多候选取第一个(SL 训练用)
        actor = (r.get("actor") or "").split("|")[0].strip()
        used = (r.get("card_used") or actor).split("|")[0].strip()
        step = {
            "step": r["action_seq"],
            "stage_no": STAGE_MAP.get(r.get("route_stage", "init"), 1),
            "route_stage": r.get("route_stage", "init"),
            "action": {
                "type": r["action_type"],
                "card": actor,
                "card_used": used,
                "meaning": r["meaning_label"],
                # target 字段从 raw event 来的内容不可信(噪声),不输出
                "confidence": r.get("confidence", 0.0),
                "tactical_goal": r.get("tactical_goal", ""),
                "reason": r.get("reason", ""),
            },
            "resource_change": r.get("resource_change", ""),
            "before_state": r.get("before_state_summary", ""),
            "after_state": r.get("after_state_summary", ""),
        }
        opp = r.get("opponent_action")
        if opp:
            step["opponent_action"] = opp
            had_intr = True
        traj.append(step)
        if r["meaning_label"] == "SUMMON_TERMINAL":
            terminals.append(actor)
    return traj, terminals, had_intr


def main() -> int:
    games = load_game_info()
    combos = load_combo_endboards()
    recs, src = load_annotations()

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    n_total = n_skip = 0
    stats = {
        "by_source": defaultdict(int),
        "by_outcome": defaultdict(int),
        "had_intr": 0,
        "with_combo_endboard": 0,
        "n_steps_dist": defaultdict(int),
        "n_terminals_dist": defaultdict(int),
        "has_remix": 0,
        "has_lock": 0,
    }
    n_steps_total = 0

    with open(OUT, "w", encoding="utf-8") as f_out:
        for gid in sorted(recs):
            rs = recs[gid]
            info = games.get(gid)
            if not info or not info["opening"]:
                n_skip += 1
                continue
            traj, terminals, had_intr = build_trajectory(rs)
            if len(traj) < 2:
                n_skip += 1
                continue

            combo = combos.get(gid, {})
            outcome = decide_outcome(info, combo)
            rec = {
                "game_id": gid,
                "source": src[gid],
                "p0_name": info.get("P0", ""),
                "p1_name": info.get("P1", ""),
                "opening_hand": info["opening"],
                "trajectory": traj,
                "endboard_terminals": terminals,
                "endboard_full": combo.get("end_board", ""),
                "expansion_path": combo.get("expansion_path", ""),
                "t2_reactions": combo.get("t2_reactions", ""),
                "outcome": outcome,
                "had_interruption": had_intr,
                "n_steps": len(traj),
            }
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n_total += 1
            n_steps_total += len(traj)

            stats["by_source"][src[gid]] += 1
            stats["by_outcome"][outcome] += 1
            if had_intr:
                stats["had_intr"] += 1
            if combo.get("end_board"):
                stats["with_combo_endboard"] += 1
            stats["n_steps_dist"][min(len(traj), 30)] += 1
            stats["n_terminals_dist"][len(set(terminals))] += 1
            if "再混音手" in str(terminals):
                stats["has_remix"] += 1
            if "锁缚龙" in str(terminals):
                stats["has_lock"] += 1

    meta = {
        "version": "v1",
        "n_total": n_total,
        "n_skipped": n_skip,
        "avg_steps": round(n_steps_total / max(1, n_total), 2),
        "by_source": dict(stats["by_source"]),
        "by_outcome": dict(stats["by_outcome"]),
        "had_interruption": stats["had_intr"],
        "with_combo_endboard": stats["with_combo_endboard"],
        "had_remix": stats["has_remix"],
        "had_lock": stats["has_lock"],
        "n_steps_dist": dict(stats["n_steps_dist"]),
        "n_terminals_dist": dict(stats["n_terminals_dist"]),
        "source_files": {
            "annotations_clean": CLEAN,
            "annotations_intr": INTR,
            "game_info": GAME_INFO,
            "combo_records": COMBO,
        },
    }
    with open(META, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"wrote: {OUT}")
    print(f"      {META}")
    print(json.dumps({
        "n_total": n_total, "n_skipped": n_skip, "avg_steps": meta["avg_steps"],
        "by_source": meta["by_source"], "by_outcome": meta["by_outcome"],
        "had_interruption": meta["had_interruption"],
        "with_combo_endboard": meta["with_combo_endboard"],
        "had_remix": meta["had_remix"], "had_lock": meta["had_lock"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
