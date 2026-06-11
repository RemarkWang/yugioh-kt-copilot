#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


KT_ROOT = Path("/Users/remark/Documents/游戏王/KT")
DATA_ROOT = KT_ROOT / "数据" / "csv处理后" / "KT数据集"
ACTION_CSV = DATA_ROOT / "KT动作流 1977.csv"
RAG_DIR = KT_ROOT / "RAG"

CASES_IN = RAG_DIR / "whole_game_cases_v0_2.jsonl"
HAND_STATE_OUT = RAG_DIR / "first_own_turn_hand_state.jsonl"
CASES_OUT = RAG_DIR / "whole_game_cases_v0_3.jsonl"
EMBED_CHUNKS_OUT = RAG_DIR / "whole_game_embedding_chunks_v0_3.jsonl"
REPORT_OUT = RAG_DIR / "first_own_turn_hand_state_report.md"


HAND_OUT_EVENT_TYPES = {
    "activate",
    "move_to_field",
    "summon",
    "set",
    "to_grave",
    "banish",
    "to_deck",
    "to_extra",
}

HAND_ADD_EVENT_TYPES = {"draw", "to_hand"}

PUBLIC_ACTION_EVENT_TYPES = {
    "activate",
    "move_to_field",
    "summon",
    "set",
    "to_grave",
    "banish",
    "to_deck",
    "to_extra",
}


def clean_card(name: object) -> str:
    if name is None:
        return ""
    text = str(name).strip()
    if text in {"", "0", "None", "null"}:
        return ""
    return text


def as_int(value: object, default: int | None = None) -> int | None:
    try:
        if value in ("", None):
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def counter_to_cards(counter: Counter) -> list[str]:
    cards: list[str] = []
    for card, count in counter.items():
        if count > 0:
            cards.extend([card] * count)
    return cards


def read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_csv_games() -> dict[str, list[dict[str, str]]]:
    games: dict[str, list[dict[str, str]]] = defaultdict(list)
    with ACTION_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            games[row["game_id"]].append(row)
    return dict(games)


def make_evidence(row: dict[str, str], timeline_index: int, note: str) -> dict:
    return {
        "timeline_index": timeline_index,
        "turn": as_int(row.get("turn")),
        "phase": row.get("phase") or "",
        "event_type": row.get("event_type") or "",
        "card": clean_card(row.get("card_name")),
        "from_zone": row.get("from_zone") or "",
        "to_zone": row.get("to_zone") or "",
        "chain_no": as_int(row.get("chain_no")),
        "related_chain_card": clean_card(row.get("chain_card")),
        "related_chain_by": as_int(row.get("chain_by")),
        "note": note,
    }


def hand_out_card(row: dict[str, str]) -> str:
    if row.get("event_type") not in HAND_OUT_EVENT_TYPES:
        return ""
    if row.get("from_zone") != "手牌":
        return ""
    return clean_card(row.get("card_name"))


def hand_add_card(row: dict[str, str]) -> str:
    if row.get("event_type") not in HAND_ADD_EVENT_TYPES:
        return ""
    if row.get("event_type") == "to_hand" and row.get("to_zone") not in {"", "手牌"}:
        return ""
    return clean_card(row.get("card_name"))


def is_public_own_action(row: dict[str, str]) -> bool:
    if row.get("event_type") not in PUBLIC_ACTION_EVENT_TYPES:
        return False
    card = clean_card(row.get("card_name"))
    return bool(card or row.get("from_zone") == "手牌")


def first_public_action_index(rows: list[dict[str, str]], kt_player: int, own_turn: int) -> int | None:
    for idx, row in enumerate(rows):
        if as_int(row.get("player")) != kt_player:
            continue
        if as_int(row.get("turn")) != own_turn:
            continue
        if is_public_own_action(row):
            return idx
    return None


def same_row_identity(row: dict[str, str]) -> tuple:
    return (
        row.get("turn"),
        row.get("phase"),
        row.get("event_type"),
        row.get("player"),
        row.get("card_name"),
        row.get("from_zone"),
        row.get("to_zone"),
        row.get("chain_no"),
    )


def build_hand_state(case: dict, rows: list[dict[str, str]]) -> dict:
    kt_player = case["kt"]["player_index"]
    own_turn = case["first_own_turn"]
    opening = [clean_card(card) for card in case["hand"].get("opening_hand_5", []) if clean_card(card)]
    hand = Counter(opening)

    additions_before_own_turn: list[dict] = []
    spent_before_own_turn: list[dict] = []
    unaccounted_spent_before_own_turn: list[dict] = []
    visible_additions_before_first_action: list[dict] = []
    first_own_turn_hand_origin_cards: list[dict] = []
    seen: set[tuple] = set()

    first_action_idx = first_public_action_index(rows, kt_player, own_turn)

    for idx, row in enumerate(rows):
        if as_int(row.get("player")) != kt_player:
            continue
        turn = as_int(row.get("turn"))
        if turn is None:
            continue

        identity = same_row_identity(row)
        if identity in seen:
            continue
        seen.add(identity)

        add_card = hand_add_card(row)
        out_card = hand_out_card(row)

        if turn < own_turn:
            if add_card:
                hand[add_card] += 1
                additions_before_own_turn.append(
                    make_evidence(row, idx, "第一次自己回合前可见加入手牌；保留在手牌状态中。")
                )
            if out_card:
                event = make_evidence(row, idx, "第一次自己回合前从手牌公开使用/送墓；从已知手牌状态扣除。")
                if hand[out_card] > 0:
                    hand[out_card] -= 1
                    spent_before_own_turn.append(event)
                else:
                    event["note"] = "第一次自己回合前从手牌公开使用，但不在当前已知手牌池中；可能来自隐藏抓牌。"
                    unaccounted_spent_before_own_turn.append(event)
            continue

        if turn == own_turn:
            if first_action_idx is not None and idx < first_action_idx and add_card:
                hand[add_card] += 1
                visible_additions_before_first_action.append(
                    make_evidence(row, idx, "第一次自己回合首个公开动作前可见加入手牌；加入快照。")
                )
            if out_card:
                first_own_turn_hand_origin_cards.append(
                    make_evidence(row, idx, "第一次自己回合中从手牌公开使用；用于路线审计，不反推第 6 抽。")
                )

    known_cards = counter_to_cards(hand)
    unknown_normal_draw_slots = 1 if case["turn_order"] == "后攻" else 0
    estimated_hand_count = len(known_cards) + unknown_normal_draw_slots
    notes: list[str] = []
    if case["turn_order"] == "后攻":
        notes.append("后手普通抽卡作为 1 个未知手牌位记录；本字段不反推第 6 抽具体卡名。")
        if unaccounted_spent_before_own_turn:
            notes.append("对方回合有无法由初手/可见抓牌解释的手牌支出，说明日志仍有隐藏抓牌或卡名缺口。")
    if first_action_idx is None:
        notes.append("第一次自己回合没有找到公开动作。")

    return {
        "game_id": case["game_id"],
        "turn_order": case["turn_order"],
        "first_own_turn": own_turn,
        "snapshot_timing": "before_first_public_action_on_first_own_turn",
        "opening_hand_5": opening,
        "known_hand_cards": known_cards,
        "known_hand_count": len(known_cards),
        "unknown_normal_draw_slots": unknown_normal_draw_slots,
        "estimated_hand_count": estimated_hand_count,
        "additions_before_own_turn": additions_before_own_turn,
        "spent_before_own_turn": spent_before_own_turn,
        "unaccounted_spent_before_own_turn": unaccounted_spent_before_own_turn,
        "visible_additions_before_first_action": visible_additions_before_first_action,
        "first_own_turn_public_hand_origin_cards": first_own_turn_hand_origin_cards,
        "first_public_action_timeline_index": first_action_idx,
        "notes": notes,
    }


def compact_events(items: list[dict], limit: int = 12) -> str:
    if not items:
        return "无记录"
    parts: list[str] = []
    for item in items[:limit]:
        parts.append(f"T{item.get('turn')}{item.get('phase')} {item.get('card')}")
    if len(items) > limit:
        parts.append(f"...另{len(items) - limit}次")
    return "；".join(parts)


def compact_use_text(items: list[dict]) -> str:
    if not items:
        return "无记录"
    parts: list[str] = []
    for item in items[:12]:
        related = item.get("related_chain_card")
        suffix = f" 关联:{related}" if related else ""
        parts.append(f"T{item.get('turn')}{item.get('phase')} {item.get('card')}{suffix}")
    if len(items) > 12:
        parts.append(f"...另{len(items) - 12}次")
    return "；".join(parts)


def build_embedding_text(case: dict) -> str:
    state = case["hand"].get("first_own_turn_hand_state", {})
    known_cards = state.get("known_hand_cards") or case["hand"].get("opening_hand_5", [])
    unknown_slots = state.get("unknown_normal_draw_slots", 0)
    unknown_text = f" + 未知普通抽牌x{unknown_slots}" if unknown_slots else ""
    spent = state.get("spent_before_own_turn", [])
    additions = state.get("additions_before_own_turn", []) + state.get("visible_additions_before_first_action", [])
    public_hand_cards = state.get("first_own_turn_public_hand_origin_cards", [])
    lines = [
        f"KT整局案例 {case['game_id']}",
        f"先后手: KT{case['turn_order']}。结果: {case['result_label']}。",
        f"对手卡组: {case['opponent']['deck_name']}。",
        f"开手5张: {' / '.join(case['hand'].get('opening_hand_5', [])) or '无记录'}。",
        f"第一次自己回合已知手牌状态: {(' / '.join(known_cards) or '无记录')}{unknown_text}。",
        f"第一次自己回合估计手牌数: {state.get('estimated_hand_count', len(known_cards))}。",
        f"第一次自己回合前已从手牌消耗: {compact_events(spent)}。",
        f"第一次自己回合前/首动前可见补牌: {compact_events(additions)}。",
        f"第一次自己回合从手牌公开使用: {compact_events(public_hand_cards)}。",
        f"KT展开路径: {' -> '.join(case['paths']['engine_action_path']) or '无记录'}。",
        f"KT额外路径: {' -> '.join(case['paths']['extra_deck_path']) or '无额外路径记录'}。",
        f"KT手坑/互动使用: {compact_use_text(case['interactions']['kt_handtraps'])}。",
        f"对手手坑/互动使用: {compact_use_text(case['interactions']['opponent_handtraps'])}。",
    ]
    return "\n".join(lines)


def update_case(case: dict, hand_state: dict) -> dict:
    case = json.loads(json.dumps(case, ensure_ascii=False))
    case["hand"]["first_own_turn_hand_state"] = hand_state
    case["hand"]["retrieval_hand_cards_v0_3"] = hand_state["known_hand_cards"]
    case["hand"]["retrieval_known_hand_count_v0_3"] = hand_state["known_hand_count"]
    case["hand"]["retrieval_unknown_normal_draw_slots_v0_3"] = hand_state["unknown_normal_draw_slots"]
    case["hand"]["retrieval_estimated_hand_count_v0_3"] = hand_state["estimated_hand_count"]
    case["quality_flags"] = [
        flag
        for flag in case.get("quality_flags", [])
        if flag not in {"second_player_visible_6th_draw_missing_or_hidden", "sixth_draw_unresolved"}
    ]
    if hand_state["unaccounted_spent_before_own_turn"]:
        case["quality_flags"].append("pre_turn_unaccounted_hand_spend")
    if not hand_state["known_hand_cards"]:
        case["quality_flags"].append("empty_known_first_own_turn_hand_state")
    case["embedding_text"] = build_embedding_text(case)
    return case


def build_chunk(case: dict) -> dict:
    state = case["hand"]["first_own_turn_hand_state"]
    return {
        "id": case["case_id"],
        "chunk_type": "whole_game_case_v0_3",
        "game_id": case["game_id"],
        "text": case["embedding_text"],
        "metadata": {
            "turn_order": case["turn_order"],
            "result": case["result"],
            "result_label": case["result_label"],
            "kt_player": case["kt"]["player_index"],
            "opponent_deck": case["opponent"]["deck_name"],
            "opening_hand_5": case["hand"]["opening_hand_5"],
            "first_own_turn_hand_cards": state["known_hand_cards"],
            "first_own_turn_known_hand_count": state["known_hand_count"],
            "unknown_normal_draw_slots": state["unknown_normal_draw_slots"],
            "first_own_turn_estimated_hand_count": state["estimated_hand_count"],
            "spent_before_own_turn_cards": [x["card"] for x in state["spent_before_own_turn"]],
            "visible_addition_cards_before_first_action": [
                x["card"]
                for x in state["additions_before_own_turn"] + state["visible_additions_before_first_action"]
            ],
            "first_own_turn_public_hand_origin_cards": [
                x["card"] for x in state["first_own_turn_public_hand_origin_cards"]
            ],
            "engine_action_path": case["paths"]["engine_action_path"],
            "extra_deck_path": case["paths"]["extra_deck_path"],
            "kt_handtraps": [x["card"] for x in case["interactions"]["kt_handtraps"]],
            "opponent_handtraps": [x["card"] for x in case["interactions"]["opponent_handtraps"]],
            "quality_flags": case["quality_flags"],
        },
    }


def write_report(updated_cases: list[dict], hand_states: list[dict]) -> None:
    back_states = [s for s in hand_states if s["turn_order"] == "后攻"]
    known_hand_size = Counter(s["known_hand_count"] for s in back_states)
    estimated_hand_size = Counter(s["estimated_hand_count"] for s in back_states)
    notes = Counter(note for s in back_states for note in s["notes"])
    spent_cards = Counter(card for s in back_states for card in [e["card"] for e in s["spent_before_own_turn"]])
    known_cards = Counter(card for s in back_states for card in s["known_hand_cards"])
    public_hand_cards = Counter(
        card
        for s in back_states
        for card in [e["card"] for e in s["first_own_turn_public_hand_origin_cards"]]
    )
    flags = Counter(flag for c in updated_cases for flag in c.get("quality_flags", []))

    lines = [
        "# KT RAG First Own Turn Hand State v0.3",
        "",
        "## 输入",
        f"- v0.2 整局 case: `{CASES_IN}`",
        f"- 动作流 CSV: `{ACTION_CSV}`",
        "",
        "## 输出",
        f"- 首次自己回合手牌状态: `{HAND_STATE_OUT}`",
        f"- v0.3 整局 case: `{CASES_OUT}`",
        f"- v0.3 embedding 文本块: `{EMBED_CHUNKS_OUT}`",
        "",
        "## 口径",
        "- 本版不再尝试回答“第 6 抽是哪一张”。",
        "- 对后手局，核心字段是 `first_own_turn_hand_state.known_hand_cards`：初手 5 张，扣除第一次自己回合前已经从手牌使用/送墓的牌，再加入第一次自己回合前或首个公开动作前可见的补牌。",
        "- 普通第 6 抽统一记录为 `unknown_normal_draw_slots=1`，不强行补具体卡名；因此可以同时看到“已知牌面”和“估计手牌数”。",
        "- `first_own_turn_public_hand_origin_cards` 只用于路线审计，不当作首动前手牌快照。",
        "",
        "## 后攻手牌状态规模",
        f"- 后攻 case: {len(back_states)}",
        "",
        "## 后攻估计手牌数分布",
    ]
    for size, count in estimated_hand_size.most_common(20):
        lines.append(f"- {size} 张: {count} 局")
    lines.extend(["", "## 后攻已知卡名数量分布"])
    for size, count in known_hand_size.most_common(20):
        lines.append(f"- {size} 张: {count} 局")
    lines.extend(["", "## 常见第一次自己回合前已消耗手牌"])
    for card, count in spent_cards.most_common(30):
        lines.append(f"- {card}: {count}")
    lines.extend(["", "## 常见第一次自己回合已知手牌"])
    for card, count in known_cards.most_common(30):
        lines.append(f"- {card}: {count}")
    lines.extend(["", "## 常见第一次自己回合从手牌公开使用"])
    for card, count in public_hand_cards.most_common(30):
        lines.append(f"- {card}: {count}")
    lines.extend(["", "## 后攻备注"])
    for note, count in notes.most_common(20):
        lines.append(f"- {note}: {count}")
    lines.extend(["", "## 剩余质量标记"])
    for flag, count in flags.most_common(20):
        lines.append(f"- {flag}: {count}")
    lines.extend(
        [
            "",
            "## 使用建议",
            "- Copilot 检索优先用 `first_own_turn_hand_cards` 与实时手牌做交集/包含度匹配。",
            "- `spent_before_own_turn_cards` 适合表达“已经交过哪些手坑”，例如后手只剩 3-4 张时非常关键。",
            "- 不建议再把第 6 抽作为硬过滤字段；需要时最多作为审计信息参考 v0.2。",
        ]
    )
    REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    csv_games = read_csv_games()
    cases = read_jsonl(CASES_IN)
    hand_states: list[dict] = []
    updated_cases: list[dict] = []
    for case in cases:
        state = build_hand_state(case, csv_games.get(case["game_id"], []))
        hand_states.append(state)
        updated_cases.append(update_case(case, state))
    chunks = [build_chunk(case) for case in updated_cases]
    write_jsonl(HAND_STATE_OUT, hand_states)
    write_jsonl(CASES_OUT, updated_cases)
    write_jsonl(EMBED_CHUNKS_OUT, chunks)
    write_report(updated_cases, hand_states)
    print(f"hand_states={HAND_STATE_OUT}")
    print(f"cases={CASES_OUT}")
    print(f"chunks={EMBED_CHUNKS_OUT}")
    print(f"report={REPORT_OUT}")


if __name__ == "__main__":
    main()
