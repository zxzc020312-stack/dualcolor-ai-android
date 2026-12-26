#!/usr/bin/env python3
"""DUAL AI portfolio balancing and immutable prospective-draw ledger.

This is a coverage-management experiment, not a draw predictor. It preserves
first-zone combinations and changes only the second-zone allocation.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


RULES = {
    "DLT": "dlt-2026-01-31-seven-prize-tiers",
    "SSQ": "ssq-2026-standard-six-tiers-plus-optional-fuyun",
}
STRATEGY_VERSION = "coverage-balance-0.1"


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("时间必须带时区，例如 2026-12-28T20:00:00+08:00")
    return parsed.astimezone(timezone.utc)


def _validate_unique_fronts(game: str, tickets: list[dict[str, Any]]) -> None:
    key = "front" if game == "DLT" else "red"
    fronts = [tuple(sorted(ticket[key])) for ticket in tickets]
    if len(fronts) != len(set(fronts)):
        raise ValueError("前区/红球组合存在重复；重复会压缩二等奖覆盖上限。请先生成不同的前区/红球组合，并确保完整投注不重复。")


def validate_portfolio(data: dict[str, Any]) -> None:
    game = str(data.get("game", "")).upper()
    tickets = data.get("tickets")
    if game not in RULES:
        raise ValueError("game 必须是 DLT 或 SSQ")
    if not isinstance(tickets, list) or not tickets or len(tickets) > 30:
        raise ValueError("tickets 必须包含 1 至 30 注")
    seen_full: set[tuple[Any, ...]] = set()
    for index, ticket in enumerate(tickets, 1):
        if game == "DLT":
            front, back = ticket.get("front"), ticket.get("back")
            if not isinstance(front, list) or len(front) != 5 or not isinstance(back, list) or len(back) != 2:
                raise ValueError(f"第{index}注大乐透必须包含5个前区和2个后区号码")
            if any(not isinstance(n, int) or n < 1 or n > 35 for n in front):
                raise ValueError(f"第{index}注大乐透前区号码超出01-35")
            if any(not isinstance(n, int) or n < 1 or n > 12 for n in back):
                raise ValueError(f"第{index}注大乐透后区号码超出01-12")
            if len(set(front)) != 5 or len(set(back)) != 2:
                raise ValueError(f"第{index}注大乐透存在重复号码")
            key = (tuple(sorted(front)), tuple(sorted(back)))
        else:
            red, blue = ticket.get("red"), ticket.get("blue")
            if not isinstance(red, list) or len(red) != 6 or not isinstance(blue, int):
                raise ValueError(f"第{index}注双色球必须包含6个红球和1个蓝球")
            if any(not isinstance(n, int) or n < 1 or n > 33 for n in red):
                raise ValueError(f"第{index}注双色球红球号码超出01-33")
            if blue < 1 or blue > 16 or len(set(red)) != 6:
                raise ValueError(f"第{index}注双色球号码无效")
            key = (tuple(sorted(red)), blue)
        if key in seen_full:
            raise ValueError(f"第{index}注与前面存在完全重复的投注组合")
        seen_full.add(key)
    _validate_unique_fronts(game, tickets)


def balanced_dlt_back_pairs(count: int, seed: int = 20261226) -> list[list[int]]:
    if not 1 <= count <= 66:
        raise ValueError("大乐透单式组合数必须为1至66，超过66时后区对子必然重复")
    rng = random.Random(seed)
    pairs = list(itertools.combinations(range(1, 13), 2))
    degree = [0] * 13
    chosen: list[tuple[int, int]] = []
    remaining = set(pairs)
    for _ in range(count):
        ranked = []
        for a, b in remaining:
            ranked.append(((max(degree[a], degree[b]), degree[a] + degree[b], rng.random()), (a, b)))
        pair = min(ranked, key=lambda item: item[0])[1]
        chosen.append(pair)
        remaining.remove(pair)
        degree[pair[0]] += 1
        degree[pair[1]] += 1
    return [list(pair) for pair in chosen]


def balanced_ssq_blues(count: int, seed: int = 20261226) -> list[int]:
    if not 1 <= count <= 30:
        raise ValueError("双色球单式组合数必须为1至30")
    rng = random.Random(seed)
    degree = [0] * 17
    result: list[int] = []
    for _ in range(count):
        lowest = min(degree[1:])
        choices = [number for number in range(1, 17) if degree[number] == lowest]
        blue = rng.choice(choices)
        result.append(blue)
        degree[blue] += 1
    return result


def random_second_zone(data: dict[str, Any], seed: int) -> dict[str, Any]:
    """Randomize only the second zone while keeping every first-zone line fixed."""
    validate_portfolio(data)
    rng = random.Random(seed)
    game = data["game"].upper()
    tickets = [dict(ticket) for ticket in data["tickets"]]
    if game == "DLT":
        pairs = list(itertools.combinations(range(1, 13), 2))
        for ticket in tickets:
            ticket["back"] = list(rng.choice(pairs))
    else:
        for ticket in tickets:
            ticket["blue"] = rng.randint(1, 16)
    result = {
        "game": game,
        "tickets": tickets,
        "optimization": {
            "strategy_version": "random-same-front-0.1",
            "seed": seed,
            "preserved_front_combinations": True,
            "rationale": "随机对照：保持原前区/红球组合不变，只随机分配后区/蓝球。",
        },
    }
    validate_portfolio(result)
    return result


def random_full_portfolio(game: str, count: int, seed: int) -> dict[str, Any]:
    """Generate a same-count random control with distinct first-zone combinations."""
    game = game.upper()
    if game not in RULES or not 1 <= count <= 30:
        raise ValueError("彩种或注数无效")
    rng = random.Random(seed)
    tickets: list[dict[str, Any]] = []
    used_fronts: set[tuple[int, ...]] = set()
    while len(tickets) < count:
        if game == "DLT":
            front = tuple(sorted(rng.sample(range(1, 36), 5)))
            if front in used_fronts:
                continue
            used_fronts.add(front)
            back = sorted(rng.sample(range(1, 13), 2))
            tickets.append({"front": list(front), "back": back})
        else:
            red = tuple(sorted(rng.sample(range(1, 34), 6)))
            if red in used_fronts:
                continue
            used_fronts.add(red)
            tickets.append({"red": list(red), "blue": rng.randint(1, 16)})
    result = {
        "game": game,
        "tickets": tickets,
        "optimization": {
            "strategy_version": "random-full-control-0.1",
            "seed": seed,
            "preserved_front_combinations": False,
            "rationale": "完整随机对照：同注数，独立随机生成前区/红球与后区/蓝球。",
        },
    }
    validate_portfolio(result)
    return result


def lock_comparison_set(
    data: dict[str, Any], issue: str, draw_time: str, seed: int, locked_at: str | None = None
) -> dict[str, dict[str, Any]]:
    """Lock raw, balanced, same-front random and full-random controls for one issue."""
    validate_portfolio(data)
    game = data["game"].upper()
    variants = {
        "model_raw": data,
        "balanced": optimize_portfolio(data, seed),
        "same_front_random": random_second_zone(data, seed + 1),
        "full_random": random_full_portfolio(game, len(data["tickets"]), seed + 2),
    }
    return {
        name: lock_snapshot(portfolio, issue, draw_time, locked_at, variant=name)
        for name, portfolio in variants.items()
    }


def optimize_portfolio(data: dict[str, Any], seed: int = 20261226) -> dict[str, Any]:
    validate_portfolio(data)
    game = data["game"].upper()
    tickets = [dict(ticket) for ticket in data["tickets"]]
    if game == "DLT":
        assignments = balanced_dlt_back_pairs(len(tickets), seed)
        for ticket, pair in zip(tickets, assignments):
            ticket["back"] = pair
        rationale = (
            "保留全部不同前区组合；后区对子不重复，并用贪心算法均衡12个后区号码的出现次数。"
            "这只是在既定前区下改善低奖级覆盖结构的候选启发式，不保证全局最优。"
        )
    else:
        assignments = balanced_ssq_blues(len(tickets), seed)
        for ticket, blue in zip(tickets, assignments):
            ticket["blue"] = blue
        rationale = (
            "保留全部不同红球组合；尽可能先覆盖不同蓝球，再均衡重复次数。"
            "蓝球覆盖可改善六等奖覆盖，但不提高一等奖、二等奖概率，也不保证盈利。"
        )
    result = {
        "game": game,
        "tickets": tickets,
        "optimization": {
            "strategy_version": STRATEGY_VERSION,
            "seed": seed,
            "preserved_front_combinations": True,
            "rationale": rationale,
            "requires_exact_coverage_audit": True,
        },
    }
    validate_portfolio(result)
    return result


def lock_snapshot(data: dict[str, Any], issue: str, draw_time: str, locked_at: str | None = None, variant: str = "model_raw") -> dict[str, Any]:
    validate_portfolio(data)
    locked_at = locked_at or utc_now()
    if parse_time(locked_at) >= parse_time(draw_time):
        raise ValueError("预测锁定时间必须早于开奖时间")
    payload = {
        "schema_version": 1,
        "game": data["game"].upper(),
        "issue": str(issue),
        "rule_version": RULES[data["game"].upper()],
        "strategy_version": data.get("optimization", {}).get("strategy_version", "user-supplied"),
        "variant": variant,
        "locked_at": locked_at,
        "scheduled_draw_time": draw_time,
        "ticket_count": len(data["tickets"]),
        "virtual_cost_cny": 2 * len(data["tickets"]),
        "purchase_status": "paper_simulation",
        "tickets": data["tickets"],
    }
    payload["snapshot_sha256"] = sha256_json(payload)
    return payload


def verify_snapshot(snapshot: dict[str, Any]) -> None:
    expected = snapshot.get("snapshot_sha256")
    payload = {key: value for key, value in snapshot.items() if key != "snapshot_sha256"}
    if not expected or sha256_json(payload) != expected:
        raise ValueError("预测快照哈希不匹配，文件可能被修改")


def dlt_prize(front: list[int], back: list[int], draw_front: list[int], draw_back: list[int]) -> int | None:
    f = len(set(front) & set(draw_front))
    b = len(set(back) & set(draw_back))
    if f == 5:
        return 1 if b == 2 else 2 if b == 1 else 3
    if f == 4:
        return 3 if b == 2 else 4 if b == 1 else 5
    if f == 3:
        return 5 if b == 2 else 6 if b == 1 else 7 if b == 0 else None
    if f == 2:
        return 6 if b == 2 else 7 if b == 1 else None
    if b == 2:
        return 7
    return None


def ssq_prize(red: list[int], blue: int, draw_red: list[int], draw_blue: int, special_fuyun: bool = False) -> int | None:
    hits = len(set(red) & set(draw_red))
    blue_hit = blue == draw_blue
    if hits == 6:
        return 1 if blue_hit else 2
    if hits == 5:
        return 3 if blue_hit else 4
    if hits == 4:
        return 4 if blue_hit else 5
    if hits == 3 and blue_hit:
        return 5
    if blue_hit:
        return 6
    if special_fuyun and hits >= 3:
        return 7
    return None


def grade_snapshot(snapshot: dict[str, Any], draw: dict[str, Any]) -> dict[str, Any]:
    verify_snapshot(snapshot)
    if parse_time(snapshot["locked_at"]) >= parse_time(draw["draw_time"]):
        raise ValueError("开奖时间不晚于预测锁定时间，不能计入前瞻实盘")
    game = snapshot["game"]
    if game == "DLT":
        draw_front, draw_back = draw["front"], draw["back"]
        prizes = [dlt_prize(t["front"], t["back"], draw_front, draw_back) for t in snapshot["tickets"]]
        tier_count = 7
    else:
        draw_red, draw_blue = draw["red"], draw["blue"]
        special = bool(draw.get("special_fuyun_active", False))
        prizes = [ssq_prize(t["red"], t["blue"], draw_red, draw_blue, special) for t in snapshot["tickets"]]
        tier_count = 7 if special else 6
    counts = {str(tier): prizes.count(tier) for tier in range(1, tier_count + 1)}
    payout_by_tier = draw.get("payout_by_tier_cny")
    total_payout = None
    if payout_by_tier is not None:
        total_payout = sum(float(payout_by_tier.get(str(prize), 0)) for prize in prizes if prize is not None)
    return {
        "forecast_hash": snapshot["snapshot_sha256"],
        "game": game,
        "issue": snapshot["issue"],
        "variant": snapshot.get("variant", "model_raw"),
        "strategy_version": snapshot.get("strategy_version", "user-supplied"),
        "draw_time": draw["draw_time"],
        "ticket_count": snapshot["ticket_count"],
        "prize_tier_by_ticket": prizes,
        "prize_ticket_counts": counts,
        "virtual_cost_cny": snapshot["virtual_cost_cny"],
        "total_payout_cny": total_payout,
        "virtual_net_cny": None if total_payout is None else total_payout - snapshot["virtual_cost_cny"],
        "real_purchase_status": "not_purchased",
    }


def summarize_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    if not results:
        raise ValueError("至少需要一条已核奖记录")
    complete = [item for item in results if item.get("total_payout_cny") is not None]
    total_cost = sum(item["virtual_cost_cny"] for item in results)
    total_payout = sum(item["total_payout_cny"] for item in complete)
    all_payouts_known = len(complete) == len(results)
    net = total_payout - total_cost if all_payouts_known else None
    return {
        "graded_draws": len(results),
        "draws_with_official_payout": len(complete),
        "virtual_cost_cny": total_cost,
        "total_payout_cny": total_payout if all_payouts_known else None,
        "virtual_net_cny": net,
        "real_betting_recommendation": "PAUSE" if net is not None and net < 0 else "NO_REAL_BETTING_DURING_PAPER_TEST",
        "note": "纸面模拟收益不等于真实盈利；只要有一期奖金未核实，就不计算累计净收益。",
    }



def summarize_by_variant(results: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in results:
        grouped.setdefault(item.get("variant", "model_raw"), []).append(item)
    return {name: summarize_results(items) for name, items in sorted(grouped.items())}


def read_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: str, value: Any) -> None:
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def self_test() -> None:
    dlt = {"game": "DLT", "tickets": [
        {"front": [1, 2, 3, 4, 5], "back": [1, 2]},
        {"front": [6, 7, 8, 9, 10], "back": [1, 3]},
        {"front": [11, 12, 13, 14, 15], "back": [2, 3]},
        {"front": [16, 17, 18, 19, 20], "back": [4, 5]},
        {"front": [21, 22, 23, 24, 25], "back": [6, 7]},
        {"front": [26, 27, 28, 29, 30], "back": [8, 9]},
        {"front": [1, 6, 11, 16, 21], "back": [10, 11]},
        {"front": [2, 7, 12, 17, 22], "back": [3, 12]},
        {"front": [3, 8, 13, 18, 23], "back": [4, 12]},
        {"front": [4, 9, 14, 19, 24], "back": [5, 12]},
    ]}
    optimized_dlt = optimize_portfolio(dlt, seed=20261228)
    pairs = [tuple(t["back"]) for t in optimized_dlt["tickets"]]
    degrees = [sum(number in pair for pair in pairs) for number in range(1, 13)]
    assert len(set(pairs)) == 10
    assert max(degrees) - min(degrees) <= 1
    assert [t["front"] for t in optimized_dlt["tickets"]] == [t["front"] for t in dlt["tickets"]]

    ssq = {"game": "SSQ", "tickets": [
        {"red": list(range(i + 1, i + 7)), "blue": (i % 16) + 1} for i in range(20)
    ]}
    optimized_ssq = optimize_portfolio(ssq, seed=20261228)
    blues = [t["blue"] for t in optimized_ssq["tickets"]]
    assert set(blues) == set(range(1, 17))
    blue_degrees = [blues.count(number) for number in range(1, 17)]
    assert max(blue_degrees) - min(blue_degrees) <= 1

    assert dlt_prize([1, 2, 3, 4, 5], [1, 2], [1, 2, 3, 4, 5], [1, 2]) == 1
    assert dlt_prize([1, 2, 3, 4, 5], [1, 2], [1, 2, 3, 4, 5], [1, 3]) == 2
    assert dlt_prize([1, 2, 3, 4, 5], [1, 2], [1, 2, 3, 4, 6], [1, 2]) == 3
    assert dlt_prize([1, 2, 3, 4, 5], [1, 2], [1, 2, 3, 6, 7], [1, 2]) == 5
    assert ssq_prize([1, 2, 3, 4, 5, 6], 1, [1, 2, 3, 4, 5, 6], 1) == 1
    assert ssq_prize([1, 2, 3, 4, 5, 6], 1, [1, 2, 3, 4, 5, 6], 2) == 2
    assert ssq_prize([1, 2, 3, 4, 5, 6], 1, [1, 2, 3, 4, 5, 8], 1) == 3
    assert ssq_prize([1, 2, 3, 4, 5, 6], 1, [1, 2, 3, 7, 8, 9], 2, True) == 7

    snapshot = lock_snapshot(ssq, "TEST001", "2030-01-01T21:00:00+08:00", "2030-01-01T20:00:00+08:00")
    verify_snapshot(snapshot)
    tampered = dict(snapshot)
    tampered["tickets"] = list(snapshot["tickets"][:-1])
    try:
        verify_snapshot(tampered)
    except ValueError:
        pass
    else:
        raise AssertionError("snapshot tampering was not detected")
    print("PORTFOLIO_LAB_SELF_TEST_OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    optimize = sub.add_parser("optimize", help="仅均衡后区/蓝球，保留前区/红球组合")
    optimize.add_argument("input")
    optimize.add_argument("output")
    optimize.add_argument("--seed", type=int, default=20261226)
    lock = sub.add_parser("lock", help="创建开奖前不可变预测快照")
    lock.add_argument("input")
    lock.add_argument("output")
    lock.add_argument("--issue", required=True)
    lock.add_argument("--draw-time", required=True)
    grade = sub.add_parser("grade", help="开奖后核奖，不修改预测快照")
    grade.add_argument("snapshot")
    grade.add_argument("draw")
    grade.add_argument("output")
    summary = sub.add_parser("summary", help="汇总20期单一策略纸面模拟盈亏")
    summary.add_argument("results", nargs="+")
    compare_lock = sub.add_parser("compare-lock", help="为同一期锁定原模型、均衡、同前区随机和完整随机四套方案")
    compare_lock.add_argument("input")
    compare_lock.add_argument("output")
    compare_lock.add_argument("--issue", required=True)
    compare_lock.add_argument("--draw-time", required=True)
    compare_lock.add_argument("--seed", type=int, default=20261226)
    compare_lock.add_argument("--locked-at")
    compare_summary = sub.add_parser("compare-summary", help="按策略汇总多期纸面模拟盈亏")
    compare_summary.add_argument("results", nargs="+")
    sub.add_parser("self-test", help="运行规则、均衡与快照回归测试")
    args = parser.parse_args()

    if args.command == "optimize":
        result = optimize_portfolio(read_json(args.input), args.seed)
        write_json(args.output, result)
    elif args.command == "lock":
        snapshot = lock_snapshot(read_json(args.input), args.issue, args.draw_time)
        write_json(args.output, snapshot)
    elif args.command == "grade":
        result = grade_snapshot(read_json(args.snapshot), read_json(args.draw))
        write_json(args.output, result)
    elif args.command == "summary":
        result = summarize_results([read_json(path) for path in args.results])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.command == "compare-lock":
        result = lock_comparison_set(
            read_json(args.input), args.issue, args.draw_time, args.seed, args.locked_at
        )
        write_json(args.output, result)
    elif args.command == "compare-summary":
        result = summarize_by_variant([read_json(path) for path in args.results])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        self_test()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
