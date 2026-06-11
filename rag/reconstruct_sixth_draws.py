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

WHOLE_CASES_IN = RAG_DIR / "whole_game_cases.jsonl"
RECON_OUT = RAG_DIR / "sixth_draw_reconstruction.jsonl"
WHOLE_CASES_OUT = RAG_DIR / "whole_game_cases_v0_2.jsonl"
EMBED_CHUNKS_OUT = RAG_DIR / "whole_game_embedding_chunks_v0_2.jsonl"
REPORT_OUT = RAG_DIR / "sixth_draw_reconstruction_report.md"


HAND_ORIGIN_EVENT_TYPES = {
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


def event_seq(row: dict[str, str], fallback: int) -> int:
    # The flattened CSV does not expose seq. File order is stable, so fallback order is the timeline.
    return fallback


def is_visible_draw_phase_sixth(case: dict) -> dict | None:
    own_turn = case["first_own_turn"]
    for draw in case["hand"].get("early_draws_before_own_main", []):
        if draw.get("turn") == own_turn and draw.get("phase") == "抽卡阶段":
            return draw
    return None


def known_effect_draws_before_own_turn(case: dict) -> list[dict]:
    own_turn = case["first_own_turn"]
    draws: list[dict] = []
    for draw in case["hand"].get("early_draws_before_own_main", []):
        turn = draw.get("turn")
        if isinstance(turn, str):
            turn = as_int(turn)
        if turn is not None and turn < own_turn:
            draws.append(draw)
    return draws


def same_event_identity(row: dict[str, str]) -> tuple:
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


def hand_origin_card(row: dict[str, str]) -> str:
    if row.get("event_type") not in HAND_ORIGIN_EVENT_TYPES:
        return ""
    if row.get("from_zone") != "手牌":
        return ""
    return clean_card(row.get("card_name"))


def hand_add_card(row: dict[str, str]) -> str:
    if row.get("event_type") not in HAND_ADD_EVENT_TYPES:
        return ""
    if row.get("event_type") == "to_hand" and row.get("to_zone") not in {"手牌", ""}:
        return ""
    return clean_card(row.get("card_name"))


def make_evidence(row: dict[str, str], order: int, note: str) -> dict:
    return {
        "timeline_index": order,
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


def reconstruct_case(case: dict, rows: list[dict[str, str]]) -> dict:
    if case["turn_order"] != "后攻":
        return {
            "game_id": case["game_id"],
            "turn_order": case["turn_order"],
            "status": "not_applicable",
            "method": "first_player_no_sixth_draw",
            "card": None,
            "confidence": 1.0,
            "confidence_label": "not_applicable",
            "evidence": [],
            "known_effect_draws_before_own_turn": [],
            "ambiguity_notes": [],
        }

    exact = is_visible_draw_phase_sixth(case)
    if exact:
        return {
            "game_id": case["game_id"],
            "turn_order": case["turn_order"],
            "status": "resolved",
            "method": "exact_visible_draw_phase_event",
            "card": exact.get("card"),
            "confidence": 1.0,
            "confidence_label": "exact",
            "evidence": [
                {
                    "seq": exact.get("seq"),
                    "turn": exact.get("turn"),
                    "phase": exact.get("phase"),
                    "event_type": "draw",
                    "card": exact.get("card"),
                    "note": "后手自己抽卡阶段有可见 draw 事件，直接作为第 6 抽。",
                }
            ],
            "known_effect_draws_before_own_turn": known_effect_draws_before_own_turn(case),
            "ambiguity_notes": [],
        }

    kt_player = str(case["kt"]["player_index"])
    own_turn = str(case["first_own_turn"])
    known_hand = Counter(case["hand"].get("opening_hand_5", []))
    for draw in known_effect_draws_before_own_turn(case):
        card = clean_card(draw.get("card"))
        if card:
            known_hand[card] += 1

    consumed_known: list[dict] = []
    hand_additions_after_own_turn_start: list[dict] = []
    blank_hand_movements: list[dict] = []
    candidates: list[dict] = []
    seen_rows: set[tuple] = set()

    for idx, row in enumerate(rows):
        if row.get("player") != kt_player:
            continue
        turn = as_int(row.get("turn"), 0)
        if turn is None or turn != int(own_turn):
            continue

        identity = same_event_identity(row)
        if identity in seen_rows:
            continue
        seen_rows.add(identity)

        add_card = hand_add_card(row)
        if add_card and row.get("event_type") in HAND_ADD_EVENT_TYPES:
            known_hand[add_card] += 1
            hand_additions_after_own_turn_start.append(
                make_evidence(row, event_seq(row, idx), "自己回合开始后可见加入手牌；这会降低后续推断第 6 抽的置信度。")
            )
            continue

        if row.get("from_zone") == "手牌" and not clean_card(row.get("card_name")):
            blank_hand_movements.append(
                make_evidence(row, event_seq(row, idx), "有未知卡名从手牌移动；无法用于确定第 6 抽。")
            )
            continue

        card = hand_origin_card(row)
        if not card:
            continue

        evidence = make_evidence(row, event_seq(row, idx), "")
        if known_hand[card] > 0:
            known_hand[card] -= 1
            evidence["note"] = "该从手牌公开的牌可以由初手或此前已知抓/加手解释。"
            consumed_known.append(evidence)
            continue

        evidence["note"] = "该牌从手牌公开，但不在初手和此前已知入手牌中；可作为隐藏第 6 抽候选。"
        candidates.append(evidence)
        break

    notes: list[str] = []
    if hand_additions_after_own_turn_start:
        notes.append("候选出现前已经存在自己回合可见抓牌/检索/加手，可能与第 6 抽混淆。")
    if blank_hand_movements:
        notes.append("存在未知卡名从手牌移动，可能遮蔽真实第 6 抽。")

    if not candidates:
        if consumed_known:
            notes.append("已公开手牌动作均可由初手或可见效果抓牌解释。")
        else:
            notes.append("自己回合没有足够的公开手牌动作。")
        return {
            "game_id": case["game_id"],
            "turn_order": case["turn_order"],
            "status": "unresolved",
            "method": "no_unique_hidden_sixth_draw_candidate",
            "card": None,
            "confidence": 0.0,
            "confidence_label": "unresolved",
            "evidence": consumed_known[:8] + blank_hand_movements[:4],
            "known_effect_draws_before_own_turn": known_effect_draws_before_own_turn(case),
            "ambiguity_notes": notes,
        }

    candidate = candidates[0]
    if not hand_additions_after_own_turn_start and not blank_hand_movements:
        confidence = 0.82
        label = "high"
        method = "inferred_first_unknown_hand_origin_card"
    elif not hand_additions_after_own_turn_start:
        confidence = 0.68
        label = "medium"
        method = "inferred_with_blank_hand_movement_ambiguity"
    else:
        confidence = 0.52
        label = "low"
        method = "inferred_after_visible_hand_addition"

    return {
        "game_id": case["game_id"],
        "turn_order": case["turn_order"],
        "status": "resolved",
        "method": method,
        "card": candidate["card"],
        "confidence": confidence,
        "confidence_label": label,
        "evidence": consumed_known[:8] + hand_additions_after_own_turn_start[:4] + blank_hand_movements[:4] + [candidate],
        "known_effect_draws_before_own_turn": known_effect_draws_before_own_turn(case),
        "ambiguity_notes": notes,
    }


def reconstructed_initial_cards(case: dict, recon: dict) -> list[str]:
    cards = list(case["hand"].get("opening_hand_5", []))
    if recon.get("card"):
        cards.append(recon["card"])
    for draw in case["hand"].get("early_draws_before_own_main", []):
        card = clean_card(draw.get("card"))
        if not card:
            continue
        if recon.get("method") == "exact_visible_draw_phase_event" and card == recon.get("card"):
            continue
        cards.append(card)
    return cards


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
    hand = case["hand"]
    recon = hand.get("sixth_draw_reconstruction", {})
    early_draws = [d["card"] for d in hand.get("early_draws_before_own_main", []) if d.get("card")]
    reconstructed = hand.get("initial_cards_with_reconstructed_6th", hand.get("visible_initial_cards_for_retrieval", []))
    if case["turn_order"] == "后攻":
        if recon.get("card"):
            sixth_line = f"{recon['card']}（{recon.get('confidence_label')}，{recon.get('method')}）"
        else:
            sixth_line = f"未能确定（{recon.get('method', 'unknown')}）"
    else:
        sixth_line = "不适用"
    lines = [
        f"KT整局案例 {case['game_id']}",
        f"先后手: KT{case['turn_order']}。结果: {case['result_label']}。",
        f"对手卡组: {case['opponent']['deck_name']}。",
        f"开手5张: {' / '.join(hand.get('opening_hand_5', [])) or '无记录'}。",
        f"后手第6抽重建: {sixth_line}。",
        f"第一次自己主要阶段前可见额外抓牌: {' / '.join(early_draws) or '无记录'}。",
        f"检索用初始手牌v0.2: {' / '.join(reconstructed) or '无记录'}。",
        f"KT展开路径: {' -> '.join(case['paths']['engine_action_path']) or '无记录'}。",
        f"KT额外路径: {' -> '.join(case['paths']['extra_deck_path']) or '无额外路径记录'}。",
        f"KT手坑/互动使用: {compact_use_text(case['interactions']['kt_handtraps'])}。",
        f"对手手坑/互动使用: {compact_use_text(case['interactions']['opponent_handtraps'])}。",
    ]
    return "\n".join(lines)


def update_case(case: dict, recon: dict) -> dict:
    case = json.loads(json.dumps(case, ensure_ascii=False))
    hand = case["hand"]
    hand["sixth_draw_reconstruction"] = recon
    if case["turn_order"] == "后攻":
        hand["reconstructed_6th_draw"] = recon.get("card")
        hand["initial_cards_with_reconstructed_6th"] = reconstructed_initial_cards(case, recon)
        if recon.get("status") == "resolved":
            if "second_player_visible_6th_draw_missing_or_hidden" in case.get("quality_flags", []):
                case["quality_flags"] = [
                    flag
                    for flag in case["quality_flags"]
                    if flag != "second_player_visible_6th_draw_missing_or_hidden"
                ]
        else:
            if "sixth_draw_unresolved" not in case.get("quality_flags", []):
                case.setdefault("quality_flags", []).append("sixth_draw_unresolved")
    else:
        hand["reconstructed_6th_draw"] = None
        hand["initial_cards_with_reconstructed_6th"] = hand.get("visible_initial_cards_for_retrieval", [])
    case["embedding_text"] = build_embedding_text(case)
    return case


def build_chunk(case: dict) -> dict:
    return {
        "id": case["case_id"],
        "chunk_type": "whole_game_case_v0_2",
        "game_id": case["game_id"],
        "text": case["embedding_text"],
        "metadata": {
            "turn_order": case["turn_order"],
            "result": case["result"],
            "result_label": case["result_label"],
            "kt_player": case["kt"]["player_index"],
            "opponent_deck": case["opponent"]["deck_name"],
            "opening_hand_5": case["hand"]["opening_hand_5"],
            "reconstructed_6th_draw": case["hand"].get("reconstructed_6th_draw"),
            "sixth_draw_confidence": case["hand"].get("sixth_draw_reconstruction", {}).get("confidence_label"),
            "visible_initial_cards": case["hand"].get("initial_cards_with_reconstructed_6th", []),
            "engine_action_path": case["paths"]["engine_action_path"],
            "extra_deck_path": case["paths"]["extra_deck_path"],
            "kt_handtraps": [x["card"] for x in case["interactions"]["kt_handtraps"]],
            "opponent_handtraps": [x["card"] for x in case["interactions"]["opponent_handtraps"]],
            "quality_flags": case["quality_flags"],
        },
    }


def write_report(recons: list[dict], updated_cases: list[dict]) -> None:
    back_recons = [r for r in recons if r["turn_order"] == "后攻"]
    method_counts = Counter(r["method"] for r in back_recons)
    label_counts = Counter(r["confidence_label"] for r in back_recons)
    status_counts = Counter(r["status"] for r in back_recons)
    card_counts = Counter(r["card"] for r in back_recons if r.get("card"))
    hand_sizes = Counter(
        len(c["hand"].get("initial_cards_with_reconstructed_6th", []))
        for c in updated_cases
        if c["turn_order"] == "后攻"
    )
    flag_counts = Counter(flag for c in updated_cases for flag in c.get("quality_flags", []))

    lines = [
        "# KT RAG Sixth Draw Reconstructor v0.2",
        "",
        "## 输入",
        f"- v0.1 整局 case: `{WHOLE_CASES_IN}`",
        f"- 动作流 CSV: `{ACTION_CSV}`",
        "",
        "## 输出",
        f"- 第 6 抽重建明细: `{RECON_OUT}`",
        f"- v0.2 整局 case: `{WHOLE_CASES_OUT}`",
        f"- v0.2 embedding 文本块: `{EMBED_CHUNKS_OUT}`",
        "",
        "## 方法",
        "- 如果后手抽卡阶段存在可见 `draw` 事件，直接作为第 6 抽，置信度 exact。",
        "- 否则只扫描后手第一次自己回合内的动作流，维护 `初手5张 + 对方回合已知效果抓牌` 的手牌池。",
        "- 遇到从手牌公开使用的牌：如果能由已知手牌池解释就扣除；如果不能解释，就作为隐藏第 6 抽候选。",
        "- 候选出现前若有未知手牌移动或自己回合可见加手，则降低置信度或标记 unresolved。",
        "",
        "## 规模",
        f"- 后攻 case: {len(back_recons)}",
        f"- resolved: {status_counts['resolved']}",
        f"- unresolved: {status_counts['unresolved']}",
        "",
        "## 置信度分布",
    ]
    for label, count in label_counts.most_common():
        lines.append(f"- {label}: {count}")
    lines.extend(["", "## 方法分布"])
    for method, count in method_counts.most_common():
        lines.append(f"- {method}: {count}")
    lines.extend(["", "## v0.2 后手检索用初始手牌数量"])
    for size, count in hand_sizes.most_common(20):
        lines.append(f"- {size} 张: {count} 局")
    lines.extend(["", "## 常见重建第 6 抽"])
    for card, count in card_counts.most_common(30):
        lines.append(f"- {card}: {count}")
    lines.extend(["", "## 剩余质量标记"])
    for flag, count in flag_counts.most_common(20):
        lines.append(f"- {flag}: {count}")
    lines.extend(
        [
            "",
            "## 使用建议",
            "- Copilot 检索时可以把 exact/high 的第 6 抽直接纳入手牌过滤。",
            "- medium/low 的第 6 抽适合进入 embedding 文本，但排序时降低权重。",
            "- unresolved 的后手局仍可用于路线/手坑案例，但不要用作严格开手匹配样本。",
        ]
    )
    REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    csv_games = read_csv_games()
    cases = read_jsonl(WHOLE_CASES_IN)
    recons: list[dict] = []
    updated: list[dict] = []
    for case in cases:
        recon = reconstruct_case(case, csv_games.get(case["game_id"], []))
        recons.append(recon)
        updated.append(update_case(case, recon))
    chunks = [build_chunk(case) for case in updated]
    write_jsonl(RECON_OUT, recons)
    write_jsonl(WHOLE_CASES_OUT, updated)
    write_jsonl(EMBED_CHUNKS_OUT, chunks)
    write_report(recons, updated)
    print(f"recon={RECON_OUT}")
    print(f"cases={WHOLE_CASES_OUT}")
    print(f"chunks={EMBED_CHUNKS_OUT}")
    print(f"report={REPORT_OUT}")


if __name__ == "__main__":
    main()
