#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean


KT_ROOT = Path("/Users/remark/Documents/游戏王/KT")
RAG_DIR = KT_ROOT / "RAG"
SPLIT_DIR = KT_ROOT / "数据" / "结构化" / "kt_split"
DATA_ROOT = KT_ROOT / "数据" / "csv处理后" / "KT数据集"
DOC_DIR = KT_ROOT / "文档" / "卡组与规则"

CASES_IN = RAG_DIR / "whole_game_cases_v0_3.jsonl"
ACTION_CSV = DATA_ROOT / "KT动作流 1977.csv"

ROUTE_CASES_OUT = RAG_DIR / "first_own_turn_route_cases.jsonl"
ROUTE_CHUNKS_OUT = RAG_DIR / "first_own_turn_route_embedding_chunks.jsonl"
REPORT_OUT = RAG_DIR / "first_own_turn_route_cases_report.md"

ACTION_KB = SPLIT_DIR / "action_kb.json"
ROUTE_SUMMARY_CSV = SPLIT_DIR / "route_summary.csv"
COMBO_RECORDS_CSV = SPLIT_DIR / "combo_records.csv"
COMBO_DICT_CSV = SPLIT_DIR / "combo_dict.csv"
INTERRUPTION_CASES = SPLIT_DIR / "interruption_case_dataset.jsonl"
ANNOTATED_CLEAN = SPLIT_DIR / "annotated_clean_actions.jsonl"
ANNOTATED_INTERRUPTED = SPLIT_DIR / "annotated_interrupted_actions.jsonl"
KT_HAND_TYPES = SPLIT_DIR / "kt_hand_types.json"

DOCS_USED = [
    DOC_DIR / "KT知识书.md",
    DOC_DIR / "KT_Copilot.md",
    DOC_DIR / "decklist.md",
    SPLIT_DIR / "kt_guide.md",
]


ACTION_EVENTS = {
    "activate",
    "move_to_field",
    "summon",
    "set",
    "to_grave",
    "banish",
    "to_deck",
    "to_extra",
    "draw",
    "chain_negate",
    "chain_disable",
}

PUBLIC_ACTION_EVENTS = {"activate", "move_to_field", "summon", "set"}

KT_ENGINE_CARDS = {
    "杀手级调整曲同调",
    "同调超车",
    "点唱机酒吧“杀手级调整曲”",
    "杀手级调整曲·唱片师",
    "杀手级调整曲·提示员",
    "杀手级调整曲·旋钮手",
    "杀手级调整曲·混音手",
    "杀手级调整曲·削波手",
    "杀手级调整曲·音轨制作人",
    "杀手级调整曲·再混音手",
    "杀手级调整曲·红印鉴唱片师",
    "杀手级调整曲·噼啪削波手",
    "杀手级调整曲响度战争",
    "杀手级调整曲 B2B",
    "锁缚龙 锁镰",
}

STARTER_CARDS = {
    "同调超车",
    "杀手级调整曲同调",
    "点唱机酒吧“杀手级调整曲”",
    "杀手级调整曲·唱片师",
    "杀手级调整曲·提示员",
    "杀手级调整曲·旋钮手",
    "杀手级调整曲·混音手",
    "杀手级调整曲·削波手",
}

TERMINAL_WEIGHTS = {
    "锁缚龙 锁镰": 3,
    "杀手级调整曲·再混音手": 2,
    "杀手级调整曲 B2B": 3,
    "杀手级调整曲响度战争": 2,
    "杀手级调整曲·红印鉴唱片师": 1,
    "杀手级调整曲·噼啪削波手": 1,
    "风飞马@火灵天星": 1,
    "金云兽-马龙": 1,
    "谜式密码大师·紧缩位压缩员": 1,
    "深海姬 首席女歌手": 1,
    "维萨斯-阿密哩多罗": 1,
}

HUB_CARD = "杀手级调整曲·音轨制作人"
LOCK_CARD = "锁缚龙 锁镰"
REMIX_CARD = "杀手级调整曲·再混音手"
B2B_CARD = "杀手级调整曲 B2B"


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


def read_csv_games(path: Path) -> dict[str, list[dict[str, str]]]:
    games: dict[str, list[dict[str, str]]] = defaultdict(list)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            games[row["game_id"]].append(row)
    return dict(games)


def read_csv_by_game(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    out: dict[str, dict] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            out[row["game_id"]] = row
    return out


def read_route_summary() -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not ROUTE_SUMMARY_CSV.exists():
        return out
    with ROUTE_SUMMARY_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            name = row["route"].replace("路线 ", "").strip()
            out[name] = {
                "route": name,
                "n": as_int(row.get("n"), 0),
                "win_rate": float(row["win_rate"]) if row.get("win_rate") else None,
                "top_opener": row.get("top_opener", ""),
                "top_board": row.get("top_board", ""),
                "top_t2": row.get("top_t2", ""),
            }
    return out


def read_combo_dict() -> dict[tuple[str, str], dict]:
    out: dict[tuple[str, str], dict] = {}
    if not COMBO_DICT_CSV.exists():
        return out
    with COMBO_DICT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row.get("engine_openers", ""), row.get("expansion_path", ""))
            out[key] = {
                "engine_openers": key[0],
                "expansion_path": key[1],
                "n": as_int(row.get("局数"), 0),
                "win_rate": float(row["胜率"]) if row.get("胜率") else None,
            }
    return out


def read_action_kb_routes() -> dict[str, dict]:
    if not ACTION_KB.exists():
        return {}
    obj = json.loads(ACTION_KB.read_text(encoding="utf-8"))
    routes = {}
    for route in obj.get("routes", []):
        routes[route["name"]] = {
            "name": route["name"],
            "confidence": route.get("confidence"),
            "confidence_note": route.get("confidence_note"),
            "n": route.get("n"),
            "win_rate": route.get("win_rate"),
            "wilson_lower": route.get("wilson_lower"),
            "requirements": route.get("requirements", ""),
            "endboard": route.get("endboard", ""),
            "steps": route.get("steps", [])[:24],
            "interruption_advice": route.get("interruption_advice") or route.get("被打断时") or [],
        }
    return routes


def read_interruption_cases() -> dict[str, dict]:
    if not INTERRUPTION_CASES.exists():
        return {}
    out: dict[str, dict] = {}
    with INTERRUPTION_CASES.open("r", encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                obj = json.loads(line)
                out[obj["game_id"]] = obj
    return out


def read_annotations() -> dict[str, dict]:
    annotations: dict[str, dict] = {}

    def add(path: Path, source: str) -> None:
        if not path.exists():
            return
        with path.open("r", encoding="utf-8-sig") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                item = annotations.setdefault(
                    obj["game_id"],
                    {"sources": set(), "actions": [], "meaning_counts": Counter(), "stage_counts": Counter()},
                )
                item["sources"].add(source)
                item["actions"].append(
                    {
                        "action_seq": obj.get("action_seq"),
                        "raw_action": obj.get("raw_action"),
                        "card_used": obj.get("card_used"),
                        "action_type": obj.get("action_type"),
                        "meaning_label": obj.get("meaning_label"),
                        "route_stage": obj.get("route_stage"),
                        "tactical_goal": obj.get("tactical_goal"),
                        "opponent_action": obj.get("opponent_action"),
                        "confidence": obj.get("confidence"),
                    }
                )
                if obj.get("meaning_label"):
                    item["meaning_counts"][obj["meaning_label"]] += 1
                if obj.get("route_stage"):
                    item["stage_counts"][obj["route_stage"]] += 1

    add(ANNOTATED_CLEAN, "annotated_clean_actions")
    add(ANNOTATED_INTERRUPTED, "annotated_interrupted_actions")
    serializable: dict[str, dict] = {}
    for gid, item in annotations.items():
        confidences = [a["confidence"] for a in item["actions"] if isinstance(a.get("confidence"), (int, float))]
        serializable[gid] = {
            "sources": sorted(item["sources"]),
            "action_count": len(item["actions"]),
            "meaning_counts": dict(item["meaning_counts"]),
            "stage_counts": dict(item["stage_counts"]),
            "avg_confidence": round(mean(confidences), 3) if confidences else None,
            "actions_sample": item["actions"][:40],
        }
    return serializable


def read_hand_type_index() -> dict[str, list[dict]]:
    if not KT_HAND_TYPES.exists():
        return {}
    obj = json.loads(KT_HAND_TYPES.read_text(encoding="utf-8"))
    index: dict[str, list[dict]] = defaultdict(list)
    for hand_type in obj.get("hand_types", []):
        starter = hand_type.get("核心初动", "")
        index[starter].append(
            {
                "id": hand_type.get("id"),
                "core_starter": starter,
                "assist_cards": hand_type.get("辅助卡", []),
                "count": hand_type.get("出现次数"),
                "share": hand_type.get("占比"),
                "common_endboard": hand_type.get("常见终场"),
                "avg_actions": hand_type.get("平均动作数"),
            }
        )
    return dict(index)


def row_action(row: dict[str, str], timeline_index: int) -> dict:
    return {
        "timeline_index": timeline_index,
        "turn": as_int(row.get("turn")),
        "phase": row.get("phase") or "",
        "event_type": row.get("event_type") or "",
        "player": as_int(row.get("player")),
        "card": clean_card(row.get("card_name")),
        "from_zone": row.get("from_zone") or "",
        "to_zone": row.get("to_zone") or "",
        "chain_no": as_int(row.get("chain_no")),
        "related_chain_card": clean_card(row.get("chain_card")),
        "related_chain_by": as_int(row.get("chain_by")),
    }


def is_key_route_action(row: dict[str, str]) -> bool:
    card = clean_card(row.get("card_name"))
    if row.get("event_type") not in ACTION_EVENTS:
        return False
    if not card and row.get("event_type") not in {"set", "chain_negate", "chain_disable"}:
        return False
    if row.get("event_type") == "draw" and row.get("to_zone") != "手牌":
        return False
    return True


def first_public_action(actions: list[dict]) -> dict | None:
    for action in actions:
        if action["event_type"] in PUBLIC_ACTION_EVENTS and action["card"]:
            if action["chain_no"] and action["event_type"] == "activate":
                # Prefer the hand/field movement line when it exists, but keep chain-only lines as fallback.
                pass
            return action
    return None


def first_engine_starter(actions: list[dict], engine_path: list[str], hand_cards: list[str]) -> str:
    for action in actions:
        card = action["card"]
        if card in STARTER_CARDS:
            return card
    for card in hand_cards:
        if card in STARTER_CARDS:
            return card
    for card in engine_path:
        if card in STARTER_CARDS:
            return card
    return ""


def unique_preserve(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        if item and item not in out:
            out.append(item)
    return out


def terminals_from_path(extra_path: list[str]) -> list[str]:
    return [card for card in unique_preserve(extra_path) if card in TERMINAL_WEIGHTS]


def index_of(path: list[str], card: str) -> int | None:
    try:
        return path.index(card)
    except ValueError:
        return None


def classify_route(extra_path: list[str]) -> dict:
    if not extra_path:
        return {
            "route_signature": "X_无额外召唤",
            "route_family": "no_extra",
            "route_goal_status": "NO_EXTRA_ROUTE",
            "hub_reached": False,
            "terminals_built": [],
            "route_score": 0,
        }
    terminals = terminals_from_path(extra_path)
    has_hub = HUB_CARD in extra_path
    has_lock = LOCK_CARD in extra_path
    has_remix = REMIX_CARD in extra_path
    has_b2b = B2B_CARD in extra_path
    score = sum(TERMINAL_WEIGHTS.get(card, 0) for card in terminals)
    hub_idx = index_of(extra_path, HUB_CARD)
    lock_idx = index_of(extra_path, LOCK_CARD)
    remix_idx = index_of(extra_path, REMIX_CARD)

    if has_hub and has_lock and has_remix:
        if hub_idx is not None and lock_idx is not None and remix_idx is not None and lock_idx < remix_idx:
            signature = "音轨制作人→锁缚龙→再混音手"
            family = "hub_lock_remix"
        else:
            signature = "音轨制作人→再混音手→锁缚龙"
            family = "hub_remix_lock"
        status = "FULL_INTERACTION_ROUTE"
    elif has_hub and has_remix:
        signature = "音轨制作人→再混音手"
        family = "hub_remix"
        status = "STANDARD_PARTIAL_ROUTE"
    elif has_hub and has_lock:
        signature = "音轨制作人→锁缚龙"
        family = "hub_lock"
        status = "LOCK_ROUTE"
    elif has_hub and has_b2b:
        signature = "音轨制作人→B2B"
        family = "hub_b2b"
        status = "HIGH_SYNCHRO_ROUTE"
    elif has_hub and terminals:
        signature = "音轨制作人→" + "→".join(terminals)
        family = "hub_other_terminal"
        status = "PARTIAL_TERMINAL_ROUTE"
    elif has_hub:
        signature = "音轨制作人"
        family = "hub_only"
        status = "HUB_ONLY_ROUTE"
    elif has_b2b:
        signature = "B2B"
        family = "b2b_without_hub"
        status = "HIGH_SYNCHRO_ROUTE"
    elif terminals:
        signature = "→".join(terminals)
        family = "terminal_without_hub"
        status = "PARTIAL_TERMINAL_ROUTE"
    else:
        signature = "→".join(unique_preserve(extra_path))
        family = "other_extra_route"
        status = "OTHER_EXTRA_ROUTE"

    return {
        "route_signature": signature,
        "route_family": family,
        "route_goal_status": status,
        "hub_reached": has_hub,
        "terminals_built": terminals,
        "route_score": score,
    }


def own_turn_actions(rows: list[dict[str, str]], kt_player: int, own_turn: int) -> list[dict]:
    actions: list[dict] = []
    seen: set[tuple] = set()
    for idx, row in enumerate(rows):
        if as_int(row.get("player")) != kt_player:
            continue
        if as_int(row.get("turn")) != own_turn:
            continue
        if not is_key_route_action(row):
            continue
        key = (
            row.get("turn"),
            row.get("phase"),
            row.get("event_type"),
            row.get("card_name"),
            row.get("from_zone"),
            row.get("to_zone"),
            row.get("chain_no"),
        )
        if key in seen:
            continue
        seen.add(key)
        actions.append(row_action(row, idx))
    return actions


def opponent_interactions_on_own_turn(case: dict) -> list[dict]:
    own_turn = case["first_own_turn"]
    interactions = []
    for item in case["interactions"].get("opponent_broad_interactions", []):
        if item.get("turn") == own_turn:
            interactions.append(item)
    return interactions


def kt_interactions_before_or_on_own_turn(case: dict) -> dict:
    own_turn = case["first_own_turn"]
    before = []
    on_turn = []
    for item in case["interactions"].get("kt_handtraps", []):
        turn = item.get("turn")
        if turn is None:
            continue
        if turn < own_turn:
            before.append(item)
        elif turn == own_turn:
            on_turn.append(item)
    return {"before_own_turn": before, "on_own_turn": on_turn}


def route_prior_for_signature(route_signature: str, route_summary: dict[str, dict], action_routes: dict[str, dict]) -> dict:
    return {
        "route_summary": route_summary.get(route_signature),
        "action_kb_route": action_routes.get(route_signature),
    }


def maybe_float(value: object) -> float | None:
    if value in ("", None):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def combo_record_enrichment(combo_record: dict | None, combo_dict: dict[tuple[str, str], dict]) -> dict | None:
    if not combo_record:
        return None
    key = (combo_record.get("engine_openers", ""), combo_record.get("expansion_path", ""))
    return {
        "opening_hand": combo_record.get("opening_hand", ""),
        "engine_openers": combo_record.get("engine_openers", ""),
        "expansion_path": combo_record.get("expansion_path", ""),
        "end_board": combo_record.get("end_board", ""),
        "t2_reactions": combo_record.get("t2_reactions", ""),
        "kt_won": combo_record.get("kt_won", ""),
        "combo_dict_prior": combo_dict.get(key),
    }


def interruption_enrichment(obj: dict | None) -> dict | None:
    if not obj:
        return None
    return {
        "intended_route": obj.get("intended_route"),
        "interruption_card": obj.get("interruption_card"),
        "interruption_type": obj.get("interruption_type"),
        "all_interruption_cards": obj.get("all_interruption_cards", []),
        "hard_interruption_cards": obj.get("interruption_cards_hard", []),
        "passive_interruption_cards": obj.get("interruption_cards_passive", []),
        "interruption_timing_step": obj.get("interruption_timing_step"),
        "interrupted_action": obj.get("interrupted_action"),
        "response_after_interruption": obj.get("response_after_interruption"),
        "final_board": obj.get("final_board", []),
        "final_board_score": obj.get("final_board_score"),
        "outcome_label": obj.get("outcome_label"),
    }


def action_card_list(actions: list[dict], limit: int = 16) -> list[str]:
    cards: list[str] = []
    for action in actions:
        card = action.get("card")
        if not card:
            continue
        if action.get("event_type") in {"activate", "move_to_field", "summon", "set", "chain_negate"}:
            cards.append(card)
        if len(cards) >= limit:
            break
    return cards


def compact_event_items(items: list[dict], limit: int = 10) -> str:
    if not items:
        return "无记录"
    parts = []
    for item in items[:limit]:
        related = item.get("related_chain_card")
        suffix = f" 关联:{related}" if related else ""
        parts.append(f"T{item.get('turn')}{item.get('phase')} {item.get('card')}{suffix}")
    if len(items) > limit:
        parts.append(f"...另{len(items) - limit}次")
    return "；".join(parts)


def build_embedding_text(case: dict) -> str:
    hand = case["hand_state"]
    route = case["route"]
    split = case["kt_split_enrichment"]
    annotation = split.get("semantic_annotation") or {}
    meaning_counts = annotation.get("meaning_counts") or {}
    top_meanings = " / ".join(f"{k}:{v}" for k, v in Counter(meaning_counts).most_common(6)) or "无标注"
    hand_line = " / ".join(hand["known_hand_cards"]) or "无已知卡名"
    if hand.get("unknown_normal_draw_slots"):
        hand_line += f" + 未知普通抽牌x{hand['unknown_normal_draw_slots']}"
    lines = [
        f"KT第一次自己回合路线案例 {case['game_id']}",
        f"先后手: KT{case['context']['turn_order']}。结果: {case['context']['result_label']}。",
        f"对手卡组: {case['context']['opponent_deck']}。",
        f"开手5张: {' / '.join(hand['opening_hand_5']) or '无记录'}。",
        f"第一次自己回合手牌状态: {hand_line}；估计手牌数 {hand['estimated_hand_count']}。",
        f"第一次自己回合前已交/消耗: {compact_event_items(hand['spent_before_own_turn'])}。",
        f"第一公开动作: {route['first_public_action_text'] or '无记录'}。",
        f"启动牌/首动: {route['starter_card'] or '无识别'}。",
        f"展开路线: {route['route_signature']}；路线族: {route['route_family']}；状态: {route['route_goal_status']}。",
        f"本家路径: {' -> '.join(route['engine_action_path']) or '无记录'}。",
        f"额外路径: {' -> '.join(route['extra_deck_path']) or '无额外'}。",
        f"终端: {' / '.join(route['terminals_built']) or '无终端'}；路线分 {route['route_score']}。",
        f"对手在我方首回合互动: {compact_event_items(case['interruptions']['opponent_on_own_turn'])}。",
        f"KT已用手坑: {compact_event_items(case['interruptions']['kt_before_own_turn'])}。",
        f"语义标签统计: {top_meanings}。",
    ]
    prior = split.get("route_prior", {})
    if prior.get("route_summary") and case["context"]["turn_order"] == "先攻":
        rs = prior["route_summary"]
        lines.append(f"kt_split先攻路线先验: n={rs.get('n')} 胜率={rs.get('win_rate')} 常见终场={rs.get('top_board') or '无'}。")
    if split.get("interruption_case"):
        ic = split["interruption_case"]
        lines.append(
            f"打断标注: {ic.get('interruption_card') or '无'} / {ic.get('interruption_type') or '无'}，结局标签 {ic.get('outcome_label') or '无'}。"
        )
    return "\n".join(lines)


def build_route_case(
    case: dict,
    rows: list[dict[str, str]],
    combo_records: dict[str, dict],
    combo_dict: dict[tuple[str, str], dict],
    interruption_cases: dict[str, dict],
    annotations: dict[str, dict],
    route_summary: dict[str, dict],
    action_routes: dict[str, dict],
    hand_type_index: dict[str, list[dict]],
) -> dict:
    kt_player = case["kt"]["player_index"]
    own_turn = case["first_own_turn"]
    actions = own_turn_actions(rows, kt_player, own_turn)
    first_action = first_public_action(actions)
    first_action_text = ""
    if first_action:
        first_action_text = f"T{first_action['turn']}{first_action['phase']} {first_action['event_type']} {first_action['card']}"
    hand_state = case["hand"].get("first_own_turn_hand_state", {})
    engine_path = case["paths"].get("engine_action_path", [])
    extra_path = case["paths"].get("extra_deck_path", [])
    route_class = classify_route(extra_path)
    starter = first_engine_starter(actions, engine_path, hand_state.get("known_hand_cards", []))
    route_prior = route_prior_for_signature(route_class["route_signature"], route_summary, action_routes)
    combo_record = combo_record_enrichment(combo_records.get(case["game_id"]), combo_dict)
    annotation = annotations.get(case["game_id"])
    kt_int = kt_interactions_before_or_on_own_turn(case)

    out = {
        "case_id": f"first_own_turn_route:{case['game_id']}",
        "chunk_type": "first_own_turn_route_case_v0_4",
        "game_id": case["game_id"],
        "context": {
            "turn_order": case["turn_order"],
            "first_own_turn": own_turn,
            "result": case["result"],
            "result_label": case["result_label"],
            "opponent_deck": case["opponent"]["deck_name"],
            "kt_player": kt_player,
            "source_file": case.get("source", {}).get("source_file", ""),
        },
        "hand_state": {
            "opening_hand_5": hand_state.get("opening_hand_5", case["hand"].get("opening_hand_5", [])),
            "known_hand_cards": hand_state.get("known_hand_cards", []),
            "known_hand_count": hand_state.get("known_hand_count", 0),
            "unknown_normal_draw_slots": hand_state.get("unknown_normal_draw_slots", 0),
            "estimated_hand_count": hand_state.get("estimated_hand_count", hand_state.get("known_hand_count", 0)),
            "spent_before_own_turn": hand_state.get("spent_before_own_turn", []),
            "unaccounted_spent_before_own_turn": hand_state.get("unaccounted_spent_before_own_turn", []),
            "visible_additions_before_first_action": hand_state.get("additions_before_own_turn", [])
            + hand_state.get("visible_additions_before_first_action", []),
            "first_own_turn_public_hand_origin_cards": hand_state.get("first_own_turn_public_hand_origin_cards", []),
            "notes": hand_state.get("notes", []),
        },
        "route": {
            "first_public_action": first_action,
            "first_public_action_text": first_action_text,
            "starter_card": starter,
            "starter_knowledge_matches": hand_type_index.get(starter, [])[:5],
            "first_own_turn_action_sequence": actions[:90],
            "first_own_turn_action_cards": action_card_list(actions, 24),
            "engine_action_path": engine_path,
            "extra_deck_path": extra_path,
            "route_signature": route_class["route_signature"],
            "route_family": route_class["route_family"],
            "route_goal_status": route_class["route_goal_status"],
            "hub_reached": route_class["hub_reached"],
            "terminals_built": route_class["terminals_built"],
            "route_score": route_class["route_score"],
            "extra_summon_count": len(extra_path),
        },
        "interruptions": {
            "opponent_on_own_turn": opponent_interactions_on_own_turn(case),
            "kt_before_own_turn": kt_int["before_own_turn"],
            "kt_on_own_turn": kt_int["on_own_turn"],
        },
        "kt_split_enrichment": {
            "combo_record": combo_record,
            "interruption_case": interruption_enrichment(interruption_cases.get(case["game_id"])),
            "semantic_annotation": annotation,
            "route_prior": route_prior,
        },
        "knowledge_notes": {
            "framework": "启动 → 枢纽(音轨制作人) → 终端",
            "hub_rule": "OTM/音轨制作人是主要中枢；路线是否进入 OTM 是重要特征。",
            "terminal_rule": "锁缚龙、再混音手、B2B、响度战争等终端决定互动能力。",
            "hand_state_rule": "后攻首回合用已知手牌状态 + 未知普通抽牌位，不硬猜第6抽具体卡名。",
        },
        "quality_flags": list(case.get("quality_flags", [])),
    }
    if not actions:
        out["quality_flags"].append("no_first_own_turn_actions")
    if not starter:
        out["quality_flags"].append("starter_not_identified")
    if not annotation:
        out["quality_flags"].append("no_kt_split_semantic_annotation")
    if not combo_record:
        out["quality_flags"].append("no_kt_split_combo_record")
    if not route_prior.get("route_summary"):
        out["quality_flags"].append("no_route_summary_prior")
    out["embedding_text"] = build_embedding_text(out)
    return out


def build_chunk(case: dict) -> dict:
    return {
        "id": case["case_id"],
        "chunk_type": case["chunk_type"],
        "game_id": case["game_id"],
        "text": case["embedding_text"],
        "metadata": {
            "turn_order": case["context"]["turn_order"],
            "result": case["context"]["result"],
            "result_label": case["context"]["result_label"],
            "opponent_deck": case["context"]["opponent_deck"],
            "starter_card": case["route"]["starter_card"],
            "route_signature": case["route"]["route_signature"],
            "route_family": case["route"]["route_family"],
            "route_goal_status": case["route"]["route_goal_status"],
            "route_score": case["route"]["route_score"],
            "hub_reached": case["route"]["hub_reached"],
            "terminals_built": case["route"]["terminals_built"],
            "first_own_turn_hand_cards": case["hand_state"]["known_hand_cards"],
            "estimated_hand_count": case["hand_state"]["estimated_hand_count"],
            "unknown_normal_draw_slots": case["hand_state"]["unknown_normal_draw_slots"],
            "spent_before_own_turn_cards": [x["card"] for x in case["hand_state"]["spent_before_own_turn"]],
            "opponent_interaction_cards_on_own_turn": [x["card"] for x in case["interruptions"]["opponent_on_own_turn"]],
            "kt_split_annotated": bool(case["kt_split_enrichment"]["semantic_annotation"]),
            "quality_flags": case["quality_flags"],
        },
    }


def write_report(route_cases: list[dict]) -> None:
    total = len(route_cases)
    route_counts = Counter(c["route"]["route_signature"] for c in route_cases)
    route_result = Counter((c["route"]["route_signature"], c["context"]["result_label"]) for c in route_cases)
    family_counts = Counter(c["route"]["route_family"] for c in route_cases)
    starter_counts = Counter(c["route"]["starter_card"] or "无识别" for c in route_cases)
    goal_counts = Counter(c["route"]["route_goal_status"] for c in route_cases)
    terminal_counts = Counter(card for c in route_cases for card in c["route"]["terminals_built"])
    hand_count = Counter(c["hand_state"]["estimated_hand_count"] for c in route_cases if c["context"]["turn_order"] == "后攻")
    flags = Counter(flag for c in route_cases for flag in c["quality_flags"])
    annotated_count = sum(1 for c in route_cases if c["kt_split_enrichment"]["semantic_annotation"])
    combo_record_count = sum(1 for c in route_cases if c["kt_split_enrichment"]["combo_record"])
    interruption_count = sum(1 for c in route_cases if c["kt_split_enrichment"]["interruption_case"])

    def pct(num: int, den: int) -> str:
        return f"{num / den * 100:.2f}%" if den else "n/a"

    lines = [
        "# KT RAG First Own Turn Route Cases v0.4",
        "",
        "## 输入",
        f"- v0.3 整局 case: `{CASES_IN}`",
        f"- 1977 动作流: `{ACTION_CSV}`",
        f"- kt_split: `{SPLIT_DIR}`",
        "",
        "## 参考文档",
    ]
    for doc in DOCS_USED:
        lines.append(f"- `{doc}`")
    lines.extend(
        [
            "",
            "## 输出",
            f"- 路线 case: `{ROUTE_CASES_OUT}`",
            f"- 路线 embedding 文本块: `{ROUTE_CHUNKS_OUT}`",
            "",
            "## 规模",
            f"- 生成 route case: {total}",
            f"- kt_split semantic annotation 覆盖: {annotated_count} ({pct(annotated_count, total)})",
            f"- kt_split combo_record 覆盖: {combo_record_count} ({pct(combo_record_count, total)})",
            f"- kt_split interruption_case 覆盖: {interruption_count} ({pct(interruption_count, total)})",
            "",
            "## 路线目标分布",
        ]
    )
    for label, count in goal_counts.most_common(20):
        lines.append(f"- {label}: {count}")
    lines.extend(["", "## 路线族分布"])
    for family, count in family_counts.most_common(30):
        lines.append(f"- {family}: {count}")
    lines.extend(["", "## 常见路线签名"])
    for route, count in route_counts.most_common(30):
        win = route_result[(route, "KT胜")]
        lines.append(f"- {route}: {count}，胜率 {pct(win, count)}")
    lines.extend(["", "## 常见启动牌/首动"])
    for starter, count in starter_counts.most_common(30):
        lines.append(f"- {starter}: {count}")
    lines.extend(["", "## 常见终端"])
    for card, count in terminal_counts.most_common(30):
        lines.append(f"- {card}: {count}")
    lines.extend(["", "## 后攻第一次自己回合估计手牌数"])
    for size, count in hand_count.most_common(20):
        lines.append(f"- {size} 张: {count}")
    lines.extend(["", "## 常见质量标记"])
    for flag, count in flags.most_common(30):
        lines.append(f"- {flag}: {count}")
    lines.extend(
        [
            "",
            "## 字段口径",
            "- `hand_state`: 来自 v0.3，表示第一次自己回合首动前的已知手牌状态，不硬猜第6抽。",
            "- `route.first_public_action`: 第一次自己回合的第一个公开动作。",
            "- `route.starter_card`: 从动作序列/已知手牌/engine path 中识别的启动牌。",
            "- `route.engine_action_path`: KT 本家动作路径。",
            "- `route.extra_deck_path`: 第一次自己回合的额外怪兽路线。",
            "- `route.route_signature`: 按知识书的 OTM/锁缚龙/再混音手/B2B 结构归类。",
            "- `kt_split_enrichment.semantic_annotation`: 旧标注器的语义标签和 route_stage，用于后续 Copilot 解释。",
            "",
            "## 下一步",
            "- 可以先用 `first_own_turn_route_embedding_chunks.jsonl` 做规则过滤检索：先后手、手牌交集、route_signature、胜负。",
            "- 再接 embedding，把整局 v0.3 与路线 v0.4 分成两个 collection 或用 `chunk_type` 区分。",
        ]
    )
    REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    cases = read_jsonl(CASES_IN)
    action_games = read_csv_games(ACTION_CSV)
    combo_records = read_csv_by_game(COMBO_RECORDS_CSV)
    combo_dict = read_combo_dict()
    interruption_cases = read_interruption_cases()
    annotations = read_annotations()
    route_summary = read_route_summary()
    action_routes = read_action_kb_routes()
    hand_type_index = read_hand_type_index()

    route_cases = [
        build_route_case(
            case,
            action_games.get(case["game_id"], []),
            combo_records,
            combo_dict,
            interruption_cases,
            annotations,
            route_summary,
            action_routes,
            hand_type_index,
        )
        for case in cases
    ]
    chunks = [build_chunk(case) for case in route_cases]
    write_jsonl(ROUTE_CASES_OUT, route_cases)
    write_jsonl(ROUTE_CHUNKS_OUT, chunks)
    write_report(route_cases)
    print(f"route_cases={ROUTE_CASES_OUT}")
    print(f"chunks={ROUTE_CHUNKS_OUT}")
    print(f"report={REPORT_OUT}")
    print(f"count={len(route_cases)}")


if __name__ == "__main__":
    main()
