#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


RAG_DIR = Path("/Users/remark/Documents/游戏王/KT/RAG")
ROUTE_CASES = RAG_DIR / "first_own_turn_route_cases.jsonl"
DEFAULT_OUTPUT_JSONL = RAG_DIR / "rule_search_results.jsonl"
DEFAULT_OUTPUT_MD = RAG_DIR / "rule_search_results.md"


def clean_card(name: object) -> str:
    if name is None:
        return ""
    text = str(name).strip()
    if text in {"", "0", "None", "null"}:
        return ""
    return text


def split_cards(value: str | None) -> list[str]:
    if not value:
        return []
    normalized = value.replace("，", ",").replace("、", ",").replace("/", ",").replace("|", ",")
    return [card for card in (clean_card(part) for part in normalized.split(",")) if card]


def read_cases(path: Path = ROUTE_CASES) -> list[dict]:
    cases: list[dict] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                cases.append(json.loads(line))
    return cases


def card_counter(cards: list[str]) -> Counter:
    return Counter(clean_card(card) for card in cards if clean_card(card))


def multiset_intersection_count(a: Counter, b: Counter) -> int:
    return sum((a & b).values())


def multiset_union_count(a: Counter, b: Counter) -> int:
    return sum((a | b).values())


def jaccard_multiset(a: Counter, b: Counter) -> float:
    union = multiset_union_count(a, b)
    if union == 0:
        return 0.0
    return multiset_intersection_count(a, b) / union


def subset_ratio(query: Counter, target: Counter) -> float:
    total = sum(query.values())
    if total == 0:
        return 0.0
    return multiset_intersection_count(query, target) / total


def compact_cards(cards: list[str], limit: int = 12) -> str:
    if not cards:
        return "无"
    shown = cards[:limit]
    suffix = f" ...另{len(cards) - limit}张" if len(cards) > limit else ""
    return " / ".join(shown) + suffix


def first_action_cards(case: dict, limit: int = 8) -> str:
    cards = case["route"].get("first_own_turn_action_cards", [])
    return compact_cards(cards, limit)


def spent_cards(case: dict) -> list[str]:
    return [event.get("card", "") for event in case["hand_state"].get("spent_before_own_turn", []) if event.get("card")]


def opponent_interaction_cards(case: dict) -> list[str]:
    return [event.get("card", "") for event in case["interruptions"].get("opponent_on_own_turn", []) if event.get("card")]


def case_known_hand(case: dict) -> list[str]:
    return [card for card in case["hand_state"].get("known_hand_cards", []) if card]


def estimated_count_match(query_count: int | None, case_count: int | None) -> float:
    if query_count is None or case_count is None:
        return 0.0
    diff = abs(query_count - case_count)
    if diff == 0:
        return 1.0
    if diff == 1:
        return 0.6
    if diff == 2:
        return 0.25
    return 0.0


def route_match_score(query: dict, case: dict) -> tuple[float, str]:
    route = query.get("route_signature")
    family = query.get("route_family")
    case_route = case["route"].get("route_signature")
    case_family = case["route"].get("route_family")
    if route:
        if route == case_route:
            return 1.0, "route_signature_exact"
        if route in case_route or case_route in route:
            return 0.55, "route_signature_partial"
        return 0.0, "route_signature_mismatch"
    if family:
        if family == case_family:
            return 0.8, "route_family_match"
        return 0.0, "route_family_mismatch"
    return 0.0, "route_not_requested"


def pass_filters(query: dict, case: dict) -> bool:
    turn_order = query.get("turn_order")
    if turn_order and case["context"].get("turn_order") != turn_order:
        return False
    result = query.get("result")
    if result:
        result_label = "KT胜" if result in {"win", "胜", "KT胜"} else "KT负" if result in {"loss", "负", "KT负"} else result
        if case["context"].get("result_label") != result_label:
            return False
    route_signature = query.get("filter_route_signature")
    if route_signature and case["route"].get("route_signature") != route_signature:
        return False
    route_family = query.get("filter_route_family")
    if route_family and case["route"].get("route_family") != route_family:
        return False
    min_route_score = query.get("min_route_score")
    if min_route_score is not None and case["route"].get("route_score", 0) < min_route_score:
        return False
    require_hub = query.get("require_hub")
    if require_hub is not None and bool(case["route"].get("hub_reached")) != bool(require_hub):
        return False
    return True


def score_case(query: dict, case: dict) -> dict:
    q_hand = card_counter(query.get("hand", []))
    c_hand = card_counter(case_known_hand(case))
    q_spent = card_counter(query.get("spent", []))
    c_spent = card_counter(spent_cards(case))
    q_opp = card_counter(query.get("opponent_interactions", []))
    c_opp = card_counter(opponent_interaction_cards(case))

    hand_jaccard = jaccard_multiset(q_hand, c_hand)
    hand_subset = subset_ratio(q_hand, c_hand)
    spent_jaccard = jaccard_multiset(q_spent, c_spent)
    spent_subset = subset_ratio(q_spent, c_spent)
    opp_subset = subset_ratio(q_opp, c_opp)
    route_score, route_reason = route_match_score(query, case)
    count_score = estimated_count_match(query.get("estimated_hand_count"), case["hand_state"].get("estimated_hand_count"))

    result_preference = query.get("prefer_result")
    result_bonus = 0.0
    if result_preference:
        preferred_label = "KT胜" if result_preference in {"win", "胜", "KT胜"} else "KT负"
        if case["context"].get("result_label") == preferred_label:
            result_bonus = 0.25

    terminal_bonus = min(case["route"].get("route_score", 0), 5) / 5 * 0.2 if query.get("prefer_stronger_route") else 0.0

    quality_penalty = 0.0
    flags = set(case.get("quality_flags", []))
    if "no_first_own_turn_actions" in flags:
        quality_penalty += 0.35
    if "starter_not_identified" in flags:
        quality_penalty += 0.2
    if "pre_turn_unaccounted_hand_spend" in flags:
        quality_penalty += 0.08

    score = (
        hand_jaccard * 3.0
        + hand_subset * 2.0
        + spent_jaccard * 1.4
        + spent_subset * 1.2
        + opp_subset * 0.8
        + route_score * 1.5
        + count_score * 0.6
        + result_bonus
        + terminal_bonus
        - quality_penalty
    )

    return {
        "score": round(score, 4),
        "score_breakdown": {
            "hand_jaccard": round(hand_jaccard, 4),
            "hand_subset": round(hand_subset, 4),
            "spent_jaccard": round(spent_jaccard, 4),
            "spent_subset": round(spent_subset, 4),
            "opponent_interaction_subset": round(opp_subset, 4),
            "route_match": round(route_score, 4),
            "route_reason": route_reason,
            "estimated_count_match": round(count_score, 4),
            "result_bonus": result_bonus,
            "terminal_bonus": round(terminal_bonus, 4),
            "quality_penalty": round(quality_penalty, 4),
        },
    }


def summarize_match(case: dict, score: dict) -> dict:
    return {
        "case_id": case["case_id"],
        "game_id": case["game_id"],
        "score": score["score"],
        "score_breakdown": score["score_breakdown"],
        "turn_order": case["context"]["turn_order"],
        "result_label": case["context"]["result_label"],
        "opponent_deck": case["context"].get("opponent_deck"),
        "known_hand_cards": case_known_hand(case),
        "estimated_hand_count": case["hand_state"].get("estimated_hand_count"),
        "spent_before_own_turn_cards": spent_cards(case),
        "starter_card": case["route"].get("starter_card"),
        "first_public_action_text": case["route"].get("first_public_action_text"),
        "route_signature": case["route"].get("route_signature"),
        "route_family": case["route"].get("route_family"),
        "route_goal_status": case["route"].get("route_goal_status"),
        "route_score": case["route"].get("route_score"),
        "terminals_built": case["route"].get("terminals_built", []),
        "first_action_cards": case["route"].get("first_own_turn_action_cards", [])[:16],
        "opponent_interactions_on_own_turn": opponent_interaction_cards(case),
        "result_hint": build_result_hint(case),
        "quality_flags": case.get("quality_flags", []),
    }


def build_result_hint(case: dict) -> str:
    starter = case["route"].get("starter_card") or "无识别首动"
    route = case["route"].get("route_signature") or "无路线"
    result = case["context"].get("result_label")
    first = case["route"].get("first_public_action_text") or "无第一公开动作"
    terminals = case["route"].get("terminals_built", [])
    terminal_text = "，终端：" + " / ".join(terminals) if terminals else "，未形成终端"
    return f"{result}样本：首动 {starter}（{first}），走 {route}{terminal_text}。"


def search(query: dict, cases: list[dict], top_k: int = 10) -> list[dict]:
    results: list[dict] = []
    for case in cases:
        if not pass_filters(query, case):
            continue
        score = score_case(query, case)
        if query.get("min_score") is not None and score["score"] < query["min_score"]:
            continue
        results.append(summarize_match(case, score))
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


def normalize_query(raw: dict[str, Any]) -> dict:
    query = dict(raw)
    for key in ["hand", "spent", "opponent_interactions"]:
        value = query.get(key)
        if isinstance(value, str):
            query[key] = split_cards(value)
        elif value is None:
            query[key] = []
    if "estimated_hand_count" in query and query["estimated_hand_count"] in {"", None}:
        query["estimated_hand_count"] = None
    return query


def query_from_args(args: argparse.Namespace) -> dict:
    query: dict[str, Any] = {}
    if args.query_json:
        query = json.loads(Path(args.query_json).read_text(encoding="utf-8"))
    query.update(
        {
            key: value
            for key, value in {
                "turn_order": args.turn_order,
                "hand": args.hand,
                "spent": args.spent,
                "opponent_interactions": args.opponent_interactions,
                "route_signature": args.route_signature,
                "route_family": args.route_family,
                "filter_route_signature": args.filter_route_signature,
                "filter_route_family": args.filter_route_family,
                "result": args.result,
                "prefer_result": args.prefer_result,
                "estimated_hand_count": args.estimated_hand_count,
                "min_route_score": args.min_route_score,
                "require_hub": args.require_hub,
                "prefer_stronger_route": args.prefer_stronger_route,
                "min_score": args.min_score,
            }.items()
            if value is not None
        }
    )
    return normalize_query(query)


def write_outputs(query: dict, matches: list[dict], output_jsonl: Path, output_md: Path) -> None:
    with output_jsonl.open("w", encoding="utf-8") as f:
        for match in matches:
            f.write(json.dumps({"query": query, "match": match}, ensure_ascii=False, separators=(",", ":")) + "\n")
    lines = [
        "# KT Rule Search Results",
        "",
        "## Query",
        "```json",
        json.dumps(query, ensure_ascii=False, indent=2),
        "```",
        "",
        "## Matches",
    ]
    for i, match in enumerate(matches, 1):
        lines.extend(
            [
                f"### {i}. {match['game_id']} score={match['score']}",
                f"- 结果: {match['result_label']}；先后手: {match['turn_order']}；对手: {match['opponent_deck']}",
                f"- 手牌状态: {compact_cards(match['known_hand_cards'])}；估计手牌数: {match['estimated_hand_count']}",
                f"- 已交/消耗: {compact_cards(match['spent_before_own_turn_cards'])}",
                f"- 首动: {match['starter_card'] or '无识别'}；第一公开动作: {match['first_public_action_text'] or '无'}",
                f"- 路线: {match['route_signature']}；终端: {compact_cards(match['terminals_built'])}",
                f"- 前几步: {compact_cards(match['first_action_cards'])}",
                f"- 分数拆解: `{json.dumps(match['score_breakdown'], ensure_ascii=False)}`",
                f"- 提示: {match['result_hint']}",
                "",
            ]
        )
    output_md.write_text("\n".join(lines), encoding="utf-8")


def print_matches(matches: list[dict]) -> None:
    for i, match in enumerate(matches, 1):
        print(f"#{i} score={match['score']} {match['game_id']} {match['result_label']} {match['route_signature']}")
        print(f"  hand={compact_cards(match['known_hand_cards'])} estimated={match['estimated_hand_count']}")
        print(f"  spent={compact_cards(match['spent_before_own_turn_cards'])}")
        print(f"  first={match['first_public_action_text'] or '无'}")
        print(f"  actions={compact_cards(match['first_action_cards'], 10)}")
        print(f"  breakdown={json.dumps(match['score_breakdown'], ensure_ascii=False)}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rule-based retrieval over KT first-own-turn route cases.")
    parser.add_argument("--query-json", help="Path to a JSON query file.")
    parser.add_argument("--turn-order", choices=["先攻", "后攻"])
    parser.add_argument("--hand", help="Comma/Chinese-comma separated current known hand cards.")
    parser.add_argument("--spent", help="Comma/Chinese-comma separated cards already spent before own turn.")
    parser.add_argument("--opponent-interactions", help="Opponent interaction cards on own turn.")
    parser.add_argument("--route-signature", help="Preferred route signature for scoring, not hard filtering.")
    parser.add_argument("--route-family", help="Preferred route family for scoring, not hard filtering.")
    parser.add_argument("--filter-route-signature", help="Hard filter route signature.")
    parser.add_argument("--filter-route-family", help="Hard filter route family.")
    parser.add_argument("--result", help="Hard filter result: KT胜/KT负/win/loss.")
    parser.add_argument("--prefer-result", help="Soft preference result: KT胜/KT负/win/loss.")
    parser.add_argument("--estimated-hand-count", type=int)
    parser.add_argument("--min-route-score", type=int)
    parser.add_argument("--require-hub", action=argparse.BooleanOptionalAction)
    parser.add_argument("--prefer-stronger-route", action="store_true")
    parser.add_argument("--min-score", type=float)
    parser.add_argument("--top-k", type=int, default=8)
    parser.add_argument("--output-jsonl", default=str(DEFAULT_OUTPUT_JSONL))
    parser.add_argument("--output-md", default=str(DEFAULT_OUTPUT_MD))
    parser.add_argument("--no-write", action="store_true")
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    query = query_from_args(args)
    cases = read_cases()
    matches = search(query, cases, args.top_k)
    print_matches(matches)
    if not args.no_write:
        write_outputs(query, matches, Path(args.output_jsonl), Path(args.output_md))
        print(f"wrote {args.output_jsonl}")
        print(f"wrote {args.output_md}")


if __name__ == "__main__":
    main()
