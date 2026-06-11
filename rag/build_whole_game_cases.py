#!/usr/bin/env python3
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median


KT_ROOT = Path("/Users/remark/Documents/游戏王/KT")
DATA_ROOT = KT_ROOT / "数据" / "csv处理后" / "KT数据集"
EVENTS_JSONL = DATA_ROOT / "KT_events 1977.jsonl"
ACTION_CSV = DATA_ROOT / "KT动作流 1977.csv"
OUT_DIR = KT_ROOT / "RAG"

WHOLE_CASES_JSONL = OUT_DIR / "whole_game_cases.jsonl"
EMBED_CHUNKS_JSONL = OUT_DIR / "whole_game_embedding_chunks.jsonl"
REPORT_MD = OUT_DIR / "whole_game_cases_report.md"


HANDTRAPS = {
    "灰流丽",
    "增殖的G",
    "效果遮蒙者",
    "无限泡影",
    "幽鬼兔",
    "屋敷童",
    "小丑与锁鸟",
    "原始生命态 尼比鲁",
    "原始生命态尼比鲁",
    "浮幽樱",
    "D.D.乌鸦",
    "DD乌鸦",
    "PSY骨架装备·γ",
    "PSY骨架装备·δ",
    "调和之天救龙",
    "欢聚友伴·抖抖海月水母",
    "欢聚友伴·茸茸长尾山雀",
}

DRAW_HANDTRAPS = {
    "增殖的G",
    "欢聚友伴·抖抖海月水母",
    "欢聚友伴·茸茸长尾山雀",
}

BROAD_INTERACTIONS = HANDTRAPS | {
    "颉颃胜负",
    "墓穴的指名者",
    "抹杀之指名者",
    "禁忌的一滴",
    "三战之才",
    "三战之号",
    "红色重启",
    "冥王结界波",
    "闪电风暴",
    "鹰身女妖的羽毛扫",
    "拮抗胜负",
}

KT_SUPPORT_NAMES = {
    "同调超车",
    "点唱机酒吧“杀手级调整曲”",
    "锁缚龙 锁镰",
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


def dedupe_consecutive(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        if item and (not out or out[-1] != item):
            out.append(item)
    return out


def read_csv_games() -> dict[str, list[dict[str, str]]]:
    games: dict[str, list[dict[str, str]]] = defaultdict(list)
    with ACTION_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            games[row["game_id"]].append(row)
    return dict(games)


def read_json_games() -> tuple[dict[str, dict], Counter]:
    games: dict[str, dict] = {}
    duplicates: Counter = Counter()
    with EVENTS_JSONL.open("r", encoding="utf-8-sig") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            gid = obj["game_id"]
            if gid in games:
                duplicates[gid] += 1
                continue
            obj["_source_line"] = line_no
            games[gid] = obj
    return games, duplicates


def player_names(obj: dict) -> list[str]:
    return [p.get("name", "") for p in obj.get("players", [])]


def first_own_turn(events: list[dict], kt_player: int) -> int:
    for event in events:
        if event.get("type") == "turn_start" and event.get("player") == kt_player:
            turn = as_int(event.get("turn"))
            if turn:
                return turn
    return 1 if kt_player == 0 else 2


def first_own_main_seq(events: list[dict], kt_player: int, own_turn: int) -> int | None:
    for idx, event in enumerate(events):
        turn = as_int(event.get("turn"))
        if turn != own_turn:
            continue
        if event.get("active_player") != kt_player:
            continue
        if "主要阶段" in str(event.get("phase") or ""):
            return as_int(event.get("seq"), idx)
    return None


def classify_early_draw(
    event: dict,
    first_turn: int,
    active_draw_effects: list[str],
) -> str:
    if event.get("turn") == first_turn and event.get("phase") == "抽卡阶段":
        return "visible_6th_draw_or_draw_phase"
    if active_draw_effects:
        return f"after_{active_draw_effects[-1]}"
    return "visible_early_draw_unknown_source"


def extract_early_draws(
    events: list[dict],
    kt_player: int,
    own_turn: int,
    own_main_seq: int | None,
) -> list[dict]:
    early_draws: list[dict] = []
    active_draw_effects: list[str] = []
    cutoff = own_main_seq
    for idx, event in enumerate(events):
        seq = as_int(event.get("seq"), idx)
        if cutoff is not None and seq is not None and seq >= cutoff:
            break
        card = clean_card(event.get("card"))
        if event.get("type") == "activate" and event.get("player") == kt_player and card in DRAW_HANDTRAPS:
            active_draw_effects.append(card)
        if event.get("type") == "draw" and event.get("player") == kt_player and card:
            early_draws.append(
                {
                    "seq": seq,
                    "turn": event.get("turn"),
                    "phase": event.get("phase"),
                    "card": card,
                    "card_id": event.get("card_id"),
                    "reason_guess": classify_early_draw(event, own_turn, active_draw_effects),
                }
            )
    return early_draws


def find_visible_sixth_draw(early_draws: list[dict], own_turn: int) -> str | None:
    for draw in early_draws:
        if draw.get("turn") == own_turn and draw.get("phase") == "抽卡阶段":
            return draw.get("card")
    return None


def has_chain_version(row: dict[str, str], rows: list[dict[str, str]]) -> bool:
    if row.get("chain_no"):
        return True
    card = row.get("card_name")
    if not card:
        return False
    for other in rows:
        if other is row:
            continue
        if (
            other.get("event_type") == "activate"
            and other.get("player") == row.get("player")
            and other.get("turn") == row.get("turn")
            and other.get("phase") == row.get("phase")
            and other.get("card_name") == card
            and other.get("chain_no")
        ):
            return False
    return True


def extract_interactions(
    rows: list[dict[str, str]],
    kt_player: int,
    card_pool: set[str],
) -> tuple[list[dict], list[dict]]:
    kt_uses: list[dict] = []
    opponent_uses: list[dict] = []
    seen: set[tuple] = set()
    for row in rows:
        if row.get("event_type") != "activate":
            continue
        card = clean_card(row.get("card_name"))
        if not card or card not in card_pool:
            continue
        if not has_chain_version(row, rows):
            continue
        player = as_int(row.get("player"))
        if player is None:
            continue
        item = {
            "turn": as_int(row.get("turn")),
            "phase": row.get("phase") or "",
            "card": card,
            "chain_no": as_int(row.get("chain_no")),
            "related_chain_card": clean_card(row.get("chain_card")),
            "related_chain_by": as_int(row.get("chain_by")),
            "from_zone": row.get("from_zone") or "",
        }
        key = (
            player,
            item["turn"],
            item["phase"],
            item["card"],
            item["chain_no"],
            item["related_chain_card"],
        )
        if key in seen:
            continue
        seen.add(key)
        if player == kt_player:
            kt_uses.append(item)
        else:
            opponent_uses.append(item)
    return kt_uses, opponent_uses


def is_kt_engine_card(card: str, extra_deck: set[str]) -> bool:
    return "杀手级调整曲" in card or card in KT_SUPPORT_NAMES or card in extra_deck


def extract_paths(
    rows: list[dict[str, str]],
    kt_player: int,
    own_turn: int,
    extra_deck: set[str],
) -> tuple[list[str], list[str], list[dict]]:
    engine_actions: list[str] = []
    extra_path: list[str] = []
    detailed_actions: list[dict] = []
    for row in rows:
        if as_int(row.get("player")) != kt_player:
            continue
        if as_int(row.get("turn")) != own_turn:
            continue
        event_type = row.get("event_type")
        card = clean_card(row.get("card_name"))
        if not card:
            continue
        if event_type in {"activate", "summon", "move_to_field", "set"}:
            detailed_actions.append(
                {
                    "turn": own_turn,
                    "phase": row.get("phase") or "",
                    "event_type": event_type,
                    "card": card,
                    "from_zone": row.get("from_zone") or "",
                    "to_zone": row.get("to_zone") or "",
                    "chain_no": as_int(row.get("chain_no")),
                    "related_chain_card": clean_card(row.get("chain_card")),
                    "related_chain_by": as_int(row.get("chain_by")),
                }
            )
        if event_type in {"activate", "summon", "move_to_field"} and is_kt_engine_card(card, extra_deck):
            engine_actions.append(card)
        if event_type in {"summon", "move_to_field"} and card in extra_deck:
            extra_path.append(card)
    return dedupe_consecutive(engine_actions)[:40], dedupe_consecutive(extra_path)[:25], detailed_actions[:80]


def count_unknown_cards(events: list[dict]) -> int:
    return sum(1 for event in events if clean_card(event.get("card")).startswith("#"))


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
    early_draws = [d["card"] for d in case["hand"]["early_draws_before_own_main"]]
    visible_hand = case["hand"]["visible_initial_cards_for_retrieval"]
    lines = [
        f"KT整局案例 {case['game_id']}",
        f"先后手: KT{case['turn_order']}。结果: {case['result_label']}。",
        f"对手卡组: {case['opponent']['deck_name']}。",
        f"开手5张: {' / '.join(case['hand']['opening_hand_5']) or '无记录'}。",
        f"第一次自己主要阶段前可见抓牌: {' / '.join(early_draws) or '无记录'}。",
        f"检索用可见初始手牌: {' / '.join(visible_hand) or '无记录'}。",
        f"KT展开路径: {' -> '.join(case['paths']['engine_action_path']) or '无记录'}。",
        f"KT额外路径: {' -> '.join(case['paths']['extra_deck_path']) or '无额外路径记录'}。",
        f"KT手坑/互动使用: {compact_use_text(case['interactions']['kt_handtraps'])}。",
        f"对手手坑/互动使用: {compact_use_text(case['interactions']['opponent_handtraps'])}。",
    ]
    return "\n".join(lines)


def build_case(gid: str, obj: dict, rows: list[dict[str, str]]) -> dict:
    kt_player = as_int(rows[0]["deck_player"], 0)
    players = obj.get("players", [])
    names = player_names(obj)
    opponent_player = 1 - kt_player
    winner_name = obj.get("winner_name", "")
    winner_index = names.index(winner_name) if winner_name in names else None
    kt_won = winner_index == kt_player
    events = obj.get("events") or []
    own_turn = first_own_turn(events, kt_player)
    own_main_seq = first_own_main_seq(events, kt_player, own_turn)
    turn_order = "先攻" if own_turn == 1 else "后攻"
    kt_info = players[kt_player] if kt_player < len(players) else {}
    opp_info = players[opponent_player] if opponent_player < len(players) else {}
    extra_deck = set(map(clean_card, kt_info.get("extra_deck") or []))
    opening = [clean_card(c) for c in (kt_info.get("opening_hand") or []) if clean_card(c)]
    early_draws = extract_early_draws(events, kt_player, own_turn, own_main_seq)
    visible_initial_cards = opening + [d["card"] for d in early_draws]
    kt_handtraps, opponent_handtraps = extract_interactions(rows, kt_player, HANDTRAPS)
    kt_interactions, opponent_interactions = extract_interactions(rows, kt_player, BROAD_INTERACTIONS)
    engine_path, extra_path, detailed_actions = extract_paths(rows, kt_player, own_turn, extra_deck)

    quality_flags: list[str] = []
    if winner_index is None:
        quality_flags.append("winner_name_not_matched_to_players")
    if turn_order == "后攻" and not find_visible_sixth_draw(early_draws, own_turn):
        quality_flags.append("second_player_visible_6th_draw_missing_or_hidden")
    if not engine_path:
        quality_flags.append("no_kt_engine_path_on_first_own_turn")
    if not extra_path:
        quality_flags.append("no_extra_deck_path_on_first_own_turn")
    unknown_count = count_unknown_cards(events)
    if unknown_count:
        quality_flags.append("unknown_card_names_present")
    if len(events) < 10:
        quality_flags.append("very_short_or_incomplete_event_log")

    case = {
        "case_id": f"whole_game:{gid}",
        "chunk_type": "whole_game_case",
        "game_id": gid,
        "source": {
            "source_file": obj.get("source_file", ""),
            "room_id": obj.get("room_id", ""),
            "captured_at": obj.get("captured_at", ""),
            "jsonl_source_line": obj.get("_source_line"),
        },
        "kt": {
            "player_index": kt_player,
            "player_name": names[kt_player] if kt_player < len(names) else "",
            "deck_name": obj.get(f"player{kt_player}_deck_name", rows[0].get(f"player{kt_player}_deck", "")),
        },
        "opponent": {
            "player_index": opponent_player,
            "player_name": names[opponent_player] if opponent_player < len(names) else "",
            "deck_name": obj.get(
                f"player{opponent_player}_deck_name",
                rows[0].get(f"player{opponent_player}_deck", ""),
            ),
        },
        "turn_order": turn_order,
        "first_own_turn": own_turn,
        "result": "win" if kt_won else "loss",
        "result_label": "KT胜" if kt_won else "KT负",
        "winner_name": winner_name,
        "win_reason_audit_only": obj.get("win_reason", ""),
        "hand": {
            "opening_hand_5": opening,
            "early_draws_before_own_main": early_draws,
            "visible_6th_draw": find_visible_sixth_draw(early_draws, own_turn),
            "visible_initial_cards_for_retrieval": visible_initial_cards,
        },
        "paths": {
            "engine_action_path": engine_path,
            "extra_deck_path": extra_path,
            "first_own_turn_actions_sample": detailed_actions,
        },
        "interactions": {
            "kt_handtraps": kt_handtraps,
            "opponent_handtraps": opponent_handtraps,
            "kt_broad_interactions": kt_interactions,
            "opponent_broad_interactions": opponent_interactions,
        },
        "event_stats": {
            "event_count_jsonl": len(events),
            "event_count_csv": len(rows),
            "unknown_card_event_count": unknown_count,
        },
        "quality_flags": quality_flags,
    }
    case["embedding_text"] = build_embedding_text(case)
    return case


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def write_report(cases: list[dict], duplicates: Counter, csv_games: dict[str, list[dict[str, str]]], json_games: dict[str, dict]) -> None:
    result_counts = Counter(c["result_label"] for c in cases)
    order_counts = Counter(c["turn_order"] for c in cases)
    order_result = Counter((c["turn_order"], c["result_label"]) for c in cases)
    hand_sizes = Counter(len(c["hand"]["visible_initial_cards_for_retrieval"]) for c in cases)
    flag_counts = Counter(flag for c in cases for flag in c["quality_flags"])
    extra_top = Counter(" -> ".join(c["paths"]["extra_deck_path"]) or "无额外路径记录" for c in cases)
    first_engine = Counter((c["paths"]["engine_action_path"][0] if c["paths"]["engine_action_path"] else "无记录") for c in cases)
    kt_ht = Counter(item["card"] for c in cases for item in c["interactions"]["kt_handtraps"])
    opp_ht = Counter(item["card"] for c in cases for item in c["interactions"]["opponent_handtraps"])
    event_lengths = [c["event_stats"]["event_count_jsonl"] for c in cases]

    def pct(num: int, den: int) -> str:
        return f"{num / den * 100:.2f}%" if den else "n/a"

    lines = [
        "# KT RAG Whole Game Cases v0.1",
        "",
        "## 输入",
        f"- JSONL: `{EVENTS_JSONL}`",
        f"- CSV: `{ACTION_CSV}`",
        "",
        "## 输出",
        f"- 整局结构化案例: `{WHOLE_CASES_JSONL}`",
        f"- 面向 embedding 的文本块: `{EMBED_CHUNKS_JSONL}`",
        "",
        "## 规模",
        f"- JSONL 唯一 game_id: {len(json_games)}",
        f"- CSV game_id: {len(csv_games)}",
        f"- 生成整局 case: {len(cases)}",
        f"- JSONL 重复 game_id 被折叠: {sum(duplicates.values())} 条，涉及 {len(duplicates)} 个 game_id",
        f"- JSONL 事件数均值/中位数/最大值: {mean(event_lengths):.1f} / {median(event_lengths):.0f} / {max(event_lengths)}",
        "",
        "## 胜负与先后手",
        f"- KT胜: {result_counts['KT胜']}，KT负: {result_counts['KT负']}，总胜率: {pct(result_counts['KT胜'], len(cases))}",
        f"- 先攻: {order_counts['先攻']}，胜率: {pct(order_result[('先攻', 'KT胜')], order_counts['先攻'])}",
        f"- 后攻: {order_counts['后攻']}，胜率: {pct(order_result[('后攻', 'KT胜')], order_counts['后攻'])}",
        "",
        "## 开手抓牌字段",
        "- `opening_hand_5`: JSONL 里的天然 5 张。",
        "- `early_draws_before_own_main`: KT 第一次自己主要阶段前可见的抓牌，包含后手对方回合通过 G/欢聚友伴抓到的牌，以及数据中可见的第 6 抽。",
        "- `visible_initial_cards_for_retrieval`: `opening_hand_5 + early_draws_before_own_main`，后续优先用于整局 embedding 检索。",
        "- 注意：大量后手局的普通第 6 抽在当前事件流里不可见或没有被解出，所以保留了质量标记 `second_player_visible_6th_draw_missing_or_hidden`。",
        "",
        "### 检索用可见初始手牌数量分布",
    ]
    for size, count in hand_sizes.most_common(20):
        lines.append(f"- {size} 张: {count} 局")
    lines.extend(
        [
            "",
            "## 常见质量标记",
        ]
    )
    for flag, count in flag_counts.most_common(20):
        lines.append(f"- {flag}: {count}")
    lines.extend(
        [
            "",
            "## 常见第一展开动作",
        ]
    )
    for card, count in first_engine.most_common(20):
        lines.append(f"- {card}: {count}")
    lines.extend(
        [
            "",
            "## 常见额外路径",
        ]
    )
    for path, count in extra_top.most_common(20):
        lines.append(f"- {path}: {count}")
    lines.extend(
        [
            "",
            "## KT 常用手坑",
        ]
    )
    for card, count in kt_ht.most_common(20):
        lines.append(f"- {card}: {count}")
    lines.extend(
        [
            "",
            "## 对手常用手坑",
        ]
    )
    for card, count in opp_ht.most_common(20):
        lines.append(f"- {card}: {count}")
    lines.extend(
        [
            "",
            "## 后续建议",
            "- 下一步适合把 `whole_game_embedding_chunks.jsonl` 接入 embedding，并先只按 `turn_order/result/opening_hand/handtrap` 做过滤检索。",
            "- 如果要让后手开手非常准确，需要继续补一个“第 6 抽重建器”：从 replay 私有抽牌事件、后续手牌公开动作或 yrp3d 解码层补全不可见普通抽牌。",
        ]
    )
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_games = read_csv_games()
    json_games, duplicates = read_json_games()
    common_ids = sorted(set(csv_games) & set(json_games))
    cases = [build_case(gid, json_games[gid], csv_games[gid]) for gid in common_ids]
    chunks = [
        {
            "id": case["case_id"],
            "chunk_type": "whole_game_case",
            "game_id": case["game_id"],
            "text": case["embedding_text"],
            "metadata": {
                "turn_order": case["turn_order"],
                "result": case["result"],
                "result_label": case["result_label"],
                "kt_player": case["kt"]["player_index"],
                "opponent_deck": case["opponent"]["deck_name"],
                "opening_hand_5": case["hand"]["opening_hand_5"],
                "visible_initial_cards": case["hand"]["visible_initial_cards_for_retrieval"],
                "engine_action_path": case["paths"]["engine_action_path"],
                "extra_deck_path": case["paths"]["extra_deck_path"],
                "kt_handtraps": [x["card"] for x in case["interactions"]["kt_handtraps"]],
                "opponent_handtraps": [x["card"] for x in case["interactions"]["opponent_handtraps"]],
                "quality_flags": case["quality_flags"],
            },
        }
        for case in cases
    ]
    write_jsonl(WHOLE_CASES_JSONL, cases)
    write_jsonl(EMBED_CHUNKS_JSONL, chunks)
    write_report(cases, duplicates, csv_games, json_games)
    print(f"cases={len(cases)}")
    print(f"wrote={WHOLE_CASES_JSONL}")
    print(f"wrote={EMBED_CHUNKS_JSONL}")
    print(f"wrote={REPORT_MD}")


if __name__ == "__main__":
    main()
