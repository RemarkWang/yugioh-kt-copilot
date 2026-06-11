# -*- coding: utf-8 -*-
"""
KT counterfactual route evaluator.

Given an opening hand, enumerate the A-F OTM routes and inject common
interruptions to estimate each route's terminal-board value.

This is intentionally a small offline simulator, not a full duel engine. It
uses the current KT knowledge in kt_otm_planner.py and turns it into an
A-F x threat score matrix that can later become offline RL training data.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict, dataclass
from typing import Iterable

from kt_otm_planner import (
    BRIDGE,
    DUAL,
    KT_MONS,
    KT_SPELLS,
    LEVELS,
    PROTECTIONS,
    TERMINALS,
    _resource_depth,
    recognize,
)


REMIXER = "杀手级调整曲·再混音手"
LOCKSCYTHE = "锁缚龙 锁镰"
RED = "杀手级调整曲·红印鉴唱片师"
B2B = "杀手级调整曲 B2B"
LOUD = "杀手级调整曲响度战争"

SCENARIOS = [
    "无干扰",
    "被灰",
    "被泡",
    "被遮",
    "被天救",
    "中G",
    "中雀",
    "中水母",
    "中锁鸟",
]

# First-pass priors. Keep these explicit so future training can replace them
# with observed matchup/meta priors.
SCENARIO_PRIORS = {
    "无干扰": 0.40,
    "被灰": 0.12,
    "被泡": 0.06,
    "被遮": 0.08,
    "被天救": 0.04,
    "中G": 0.08,
    "中雀": 0.10,
    "中水母": 0.07,
    "中锁鸟": 0.05,
}

TERMINAL_SCORE = {
    REMIXER: 2.0,
    LOCKSCYTHE: 2.0,
    RED: 1.0,
    B2B: 1.5,
    LOUD: 1.0,
}

ROUTE_ORDER = ["A", "B", "C", "D", "E", "F"]


@dataclass(frozen=True)
class RouteProfile:
    route_id: str
    name: str
    reachable: bool
    reason: str
    materials: list[str]
    route_card: str | None
    uses_deck: bool
    adds_from_deck: bool
    uses_monster_effect: bool
    uses_spell_start: bool
    special_summons: int
    summon_count_to_hub: int
    consumes_dual_use: bool
    depth_delta: int


@dataclass(frozen=True)
class ScenarioResult:
    scenario: str
    score: float
    status: str
    note: str


def _first(items: Iterable[str]) -> str | None:
    return next(iter(items), None)


def _terminals_for_depth(depth: int) -> list[str]:
    n = 4 if depth >= 6 else 3 if depth >= 4 else 2 if depth >= 2 else 1
    return [t[0] for t in TERMINALS[:n]]


def _terminal_score(terminals: list[str]) -> float:
    return round(sum(TERMINAL_SCORE.get(t, 0.0) for t in terminals), 2)


def _kept_defense_bonus(hand: list[str], consumes_dual_use: bool) -> float:
    protection_bonus = min(0.5, 0.25 * sum(1 for c in hand if c in PROTECTIONS))
    handtrap_bonus = min(0.4, 0.15 * sum(1 for c in hand if c in DUAL))
    if consumes_dual_use:
        handtrap_bonus = max(0.0, handtrap_bonus - 0.25)
    return round(protection_bonus + handtrap_bonus, 2)


def _base_score(hp: dict, route: RouteProfile) -> tuple[float, list[str], str]:
    if not route.reachable:
        return 0.0, [], route.reason

    depth = max(0, _resource_depth(hp) + route.depth_delta)
    terminals = _terminals_for_depth(depth)
    score = _terminal_score(terminals)
    score += _kept_defense_bonus(hp["raw_hand"], route.consumes_dual_use)

    # OTM itself is valuable if the line stalls before consuming it, but full
    # terminal lines should be judged mostly by terminal quality.
    if depth <= 1:
        score += 0.5

    return round(min(score, 7.0), 2), terminals, f"接通后目标终端：{'、'.join(terminals)}"


def enumerate_route_profiles(hand: list[str]) -> tuple[dict, list[RouteProfile]]:
    hp = recognize(hand)
    tuners = [(c, LEVELS[c]) for c in hand if c in LEVELS]
    has_knob = "杀手级调整曲·旋钮手" in hand
    lv3_kt = [c for c, level in tuners if level == 3 and c in KT_MONS]
    lv2_kt = [c for c, level in tuners if level == 2 and c in KT_MONS]
    lv1_hand = [c for c in hand if LEVELS.get(c) == 1]
    lv2_hand = [c for c in hand if LEVELS.get(c) == 2]
    lv3_outsider = [c for c in hand if LEVELS.get(c) == 3 and c not in KT_MONS]
    searcher_starters = [
        s["card"]
        for s in hp["starters"]
        if s["card"]
        in (
            "杀手级调整曲·唱片师",
            "杀手级调整曲·混音手",
            "杀手级调整曲·提示员",
            "杀手级调整曲同调",
            "同调超车",
        )
    ]
    b_card = _first(searcher_starters)

    routes = [
        RouteProfile(
            "A",
            "A.3星KT+旋钮手",
            bool(lv3_kt and has_knob),
            "需要 3星KT + 旋钮手",
            [lv3_kt[0], "杀手级调整曲·旋钮手"] if lv3_kt and has_knob else [],
            lv3_kt[0] if lv3_kt else None,
            uses_deck=False,
            adds_from_deck=False,
            uses_monster_effect=False,
            uses_spell_start=False,
            special_summons=2,
            summon_count_to_hub=2,
            consumes_dual_use=False,
            depth_delta=0,
        ),
        RouteProfile(
            "B",
            f"B.{b_card or 'starter'}搜素材",
            bool(b_card),
            "需要可从卡组搜/SS素材的 starter",
            [b_card, "(卡组补)"] if b_card else [],
            b_card,
            uses_deck=True,
            adds_from_deck=True,
            uses_monster_effect=bool(b_card and b_card not in KT_SPELLS),
            uses_spell_start=bool(b_card and b_card in KT_SPELLS),
            special_summons=3,
            summon_count_to_hub=3,
            consumes_dual_use=False,
            depth_delta=0,
        ),
        RouteProfile(
            "C",
            "C.2星+2星",
            bool(lv2_kt and len(lv2_hand) >= 2),
            "需要两只 2 星素材",
            [lv2_kt[0], "(另一2星调整)"] if lv2_kt and len(lv2_hand) >= 2 else [],
            lv2_kt[0] if lv2_kt else None,
            uses_deck=False,
            adds_from_deck=False,
            uses_monster_effect=False,
            uses_spell_start=False,
            special_summons=2,
            summon_count_to_hub=2,
            consumes_dual_use=False,
            depth_delta=-1,
        ),
        RouteProfile(
            "D",
            "D.提示员bridge",
            bool(BRIDGE in hand and has_knob),
            "需要提示员 + 旋钮手",
            [BRIDGE, "(SS系统外/旋钮手)"] if BRIDGE in hand and has_knob else [],
            BRIDGE if BRIDGE in hand else None,
            uses_deck=True,
            adds_from_deck=False,
            uses_monster_effect=True,
            uses_spell_start=False,
            special_summons=3,
            summon_count_to_hub=3,
            consumes_dual_use=False,
            depth_delta=0,
        ),
        RouteProfile(
            "E",
            "E.HAND_SYNCHRO过坑",
            bool(lv3_kt and lv1_hand),
            "需要 3星KT + 手卡1星调整",
            [lv3_kt[0], lv1_hand[0]] if lv3_kt and lv1_hand else [],
            lv3_kt[0] if lv3_kt else None,
            uses_deck=False,
            adds_from_deck=False,
            uses_monster_effect=False,
            uses_spell_start=False,
            special_summons=2,
            summon_count_to_hub=2,
            consumes_dual_use=bool(lv1_hand and lv1_hand[0] in DUAL),
            depth_delta=-1,
        ),
        RouteProfile(
            "F",
            "F.旋钮手①召唤系统外",
            bool(has_knob and lv3_outsider),
            "需要旋钮手 + 手卡系统外Lv3调整",
            ["杀手级调整曲·旋钮手", lv3_outsider[0]] if has_knob and lv3_outsider else [],
            "杀手级调整曲·旋钮手" if has_knob else None,
            uses_deck=False,
            adds_from_deck=False,
            uses_monster_effect=True,
            uses_spell_start=False,
            special_summons=2,
            summon_count_to_hub=2,
            consumes_dual_use=bool(lv3_outsider and lv3_outsider[0] in DUAL),
            depth_delta=-1,
        ),
    ]
    return hp, routes


def _is_affected(route: RouteProfile, scenario: str) -> bool:
    if not route.reachable:
        return False
    if scenario == "被灰":
        return route.uses_deck
    if scenario in ("被泡", "被遮"):
        return route.uses_monster_effect
    if scenario == "被天救":
        return route.uses_monster_effect or route.special_summons >= 3
    if scenario == "中锁鸟":
        return route.adds_from_deck or route.uses_deck
    if scenario in ("中G", "中雀", "中水母"):
        return route.special_summons > 0
    return False


def _best_backup_score(
    route: RouteProfile,
    scenario: str,
    routes: list[RouteProfile],
    base_scores: dict[str, float],
) -> tuple[float, str | None]:
    candidates = [
        r
        for r in routes
        if r.reachable and r.route_id != route.route_id and not _is_affected(r, scenario)
    ]
    if not candidates:
        return 0.0, None
    best = max(candidates, key=lambda r: base_scores.get(r.route_id, 0.0))
    return round(base_scores.get(best.route_id, 0.0) * 0.85, 2), best.name


def _remixer_floor(hand: list[str]) -> float:
    has_mix = "杀手级调整曲·混音手" in hand
    has_lv3 = any(LEVELS.get(c) == 3 for c in hand)
    return 2.0 if has_mix and has_lv3 else 0.0


def evaluate_scenario(
    hp: dict,
    route: RouteProfile,
    scenario: str,
    routes: list[RouteProfile],
    base_scores: dict[str, float],
) -> ScenarioResult:
    base = base_scores[route.route_id]
    if not route.reachable:
        return ScenarioResult(scenario, 0.0, "unreachable", route.reason)
    if scenario == "无干扰":
        return ScenarioResult(scenario, base, "clear", "理想展开")

    affected = _is_affected(route, scenario)
    backup_score, backup_name = _best_backup_score(route, scenario, routes, base_scores)
    remixer_floor = _remixer_floor(hp["raw_hand"])

    if scenario == "被灰":
        if not affected:
            return ScenarioResult(scenario, base, "safe", "不从卡组加手/SS/送墓，灰流丽无合法打点")
        if backup_score:
            return ScenarioResult(
                scenario,
                backup_score,
                "pivot",
                f"卡组动作被灰，转入 {backup_name}",
            )
        return ScenarioResult(scenario, max(0.5, remixer_floor * 0.6), "stopped", "卡组动作被灰且无稳定 backup")

    if scenario in ("被泡", "被遮"):
        label = "泡影" if scenario == "被泡" else "效果遮蒙者"
        if not affected:
            return ScenarioResult(scenario, max(0.0, base - 0.25), "mostly_safe", f"主线不依赖场上怪效果；{label}只能压后续小点")
        if backup_score:
            return ScenarioResult(scenario, backup_score, "pivot", f"场上怪效果被{label}，转入 {backup_name}")
        return ScenarioResult(scenario, max(0.7, remixer_floor * 0.7), "stopped", f"关键场上怪效果被{label}")

    if scenario == "被天救":
        if not affected:
            return ScenarioResult(scenario, max(0.0, base - 0.2), "low_hit", "天救对该线只形成轻微干扰")
        score = max(base - 0.7, backup_score, remixer_floor)
        status = "pivot" if backup_score and backup_score >= base - 0.7 else "reduced"
        note = f"调和之天救龙命中后仍可转 {backup_name}" if status == "pivot" else "天救命中但启动层致命度较低"
        return ScenarioResult(scenario, round(score, 2), status, note)

    if scenario == "中G":
        penalty = 0.35 * route.special_summons + (0.25 if base >= 4 else 0.0)
        score = max(remixer_floor, base - penalty)
        return ScenarioResult(scenario, round(score, 2), "passive", f"增殖的G不阻断；按约{route.special_summons}次特召扣期望")

    if scenario == "中雀":
        penalty = 0.45 * route.special_summons
        score = max(remixer_floor, base - penalty)
        return ScenarioResult(scenario, round(score, 2), "passive", "长尾山雀按被动滚雪球处理：可硬过但降低期望")

    if scenario == "中水母":
        penalty = 0.55 * route.special_summons
        score = max(remixer_floor, base - penalty)
        return ScenarioResult(scenario, round(score, 2), "passive", "水母按更重的被动惩罚处理：倾向降速或保底")

    if scenario == "中锁鸟":
        if not affected:
            score = max(remixer_floor, base - 0.6)
            return ScenarioResult(scenario, round(score, 2), "reduced", "锁鸟限制后续加手，保留无检索部分")
        score = max(remixer_floor, backup_score, base - 1.4)
        status = "pivot" if backup_score and backup_score >= base - 1.4 else "reduced"
        note = f"检索被锁，转入 {backup_name}" if status == "pivot" else "检索链被锁，压缩到保底终端"
        return ScenarioResult(scenario, round(score, 2), status, note)

    return ScenarioResult(scenario, base, "unknown", "未知场景，沿用基础分")


def evaluate_hand(hand: list[str]) -> dict:
    hp, routes = enumerate_route_profiles(hand)
    base_scores = {}
    base_terms = {}
    base_notes = {}
    for route in routes:
        score, terms, note = _base_score(hp, route)
        base_scores[route.route_id] = score
        base_terms[route.route_id] = terms
        base_notes[route.route_id] = note

    rows = []
    for route in routes:
        scenario_results = [
            evaluate_scenario(hp, route, scenario, routes, base_scores)
            for scenario in SCENARIOS
        ]
        scenario_scores = {r.scenario: r.score for r in scenario_results}
        mean_score = round(sum(scenario_scores.values()) / len(SCENARIOS), 2)
        meta_expected = round(
            sum(scenario_scores[s] * SCENARIO_PRIORS[s] for s in SCENARIOS), 2
        )
        rows.append(
            {
                "route": asdict(route),
                "base_terminals": base_terms[route.route_id],
                "base_note": base_notes[route.route_id],
                "scores": scenario_scores,
                "results": [asdict(r) for r in scenario_results],
                "mean_score": mean_score,
                "meta_expected": meta_expected,
            }
        )
    rows.sort(key=lambda r: (-r["meta_expected"], ROUTE_ORDER.index(r["route"]["route_id"])))
    return {
        "hand": hand,
        "hand_profile": {
            "starter_density": hp["starter_density"],
            "starters": hp["starters"],
            "supports": hp["supports"],
            "handtraps": hp["handtraps"],
            "protections": hp["protections"],
        },
        "scenario_priors": SCENARIO_PRIORS,
        "routes": rows,
        "best_route": rows[0]["route"]["name"] if rows else None,
    }


def _print_table(result: dict, include_unreachable: bool = False) -> None:
    hand = " / ".join(result["hand"])
    print(f"开手: {hand}")
    print(f"密度: {result['hand_profile']['starter_density']}")
    print()
    header = ["路线", "可达", "期望", "均值", *SCENARIOS]
    widths = [22, 4, 6, 6, *([6] * len(SCENARIOS))]
    print(" ".join(h.ljust(w) for h, w in zip(header, widths)))
    print("-" * (sum(widths) + len(widths) - 1))
    for row in result["routes"]:
        route = row["route"]
        if not include_unreachable and not route["reachable"]:
            continue
        values = [
            route["name"][:22],
            "Y" if route["reachable"] else "N",
            f"{row['meta_expected']:.2f}",
            f"{row['mean_score']:.2f}",
            *[f"{row['scores'][s]:.2f}" for s in SCENARIOS],
        ]
        print(" ".join(v.ljust(w) for v, w in zip(values, widths)))
    print()
    for row in result["routes"]:
        route = row["route"]
        if not include_unreachable and not route["reachable"]:
            continue
        print(f"{route['name']}: {row['base_note']}")
        for r in row["results"]:
            if r["scenario"] == "无干扰":
                continue
            print(f"  - {r['scenario']}: {r['score']:.2f} [{r['status']}] {r['note']}")
        print()


def _write_csv(result: dict, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["route", "reachable", "meta_expected", "mean_score", *SCENARIOS])
        for row in result["routes"]:
            writer.writerow(
                [
                    row["route"]["name"],
                    row["route"]["reachable"],
                    row["meta_expected"],
                    row["mean_score"],
                    *[row["scores"][s] for s in SCENARIOS],
                ]
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KT A-F 路线反事实干扰评估器")
    parser.add_argument("hand", nargs="*", help="5 张开手卡名；不传则使用内置示例")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--csv", help="把评分矩阵写出为 CSV")
    parser.add_argument("--show-unreachable", action="store_true", help="显示不可达路线")
    args = parser.parse_args(argv)

    hand = args.hand or [
        "杀手级调整曲·提示员",
        "杀手级调整曲·旋钮手",
        "灰流丽",
        "效果遮蒙者",
        "墓穴的指名者",
    ]
    result = evaluate_hand(hand)
    if args.csv:
        _write_csv(result, args.csv)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_table(result, include_unreachable=args.show_unreachable)
    return 0


if __name__ == "__main__":
    sys.exit(main())
