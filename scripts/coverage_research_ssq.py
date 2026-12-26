#!/usr/bin/env python3
"""Exact SSQ portfolio-coverage experiment; no historical-draw prediction is involved."""
import itertools
import random
import math
import statistics

RED_TOTAL = math.comb(33, 6)
TOTAL = RED_TOTAL * 16
FRONT_POOL = list(itertools.combinations(range(1, 34), 6))


def red_union_count(fronts):
    covered = set()
    for front in fronts:
        front_set = set(front)
        outside = [n for n in range(1, 34) if n not in front_set]
        for hits in (4, 5, 6):
            for kept in itertools.combinations(front, hits):
                for added in itertools.combinations(outside, 6 - hits):
                    covered.add(tuple(sorted(kept + added)))
    return len(covered)


def any_prize_percent(distinct_blues, red_covered):
    # A matching blue ball alone guarantees at least sixth prize.
    # If a ticket matches >=4 red balls, every blue outcome earns a prize.
    outcomes = distinct_blues * RED_TOTAL + (16 - distinct_blues) * red_covered
    return outcomes * 100.0 / TOTAL


def main():
    for count in (5, 10, 20, 30):
        random_scores = []
        balanced_scores = []
        wins = ties = 0
        for seed in range(100):
            rng = random.Random(30000 + seed)
            fronts = rng.sample(FRONT_POOL, count)
            random_blues = [rng.randrange(1, 17) for _ in range(count)]
            balanced_blues = list(range(1, 17))
            rng.shuffle(balanced_blues)
            balanced_blues = [balanced_blues[i % 16] for i in range(count)]

            red_covered = red_union_count(fronts)
            random_score = any_prize_percent(len(set(random_blues)), red_covered)
            balanced_score = any_prize_percent(len(set(balanced_blues)), red_covered)
            random_scores.append(random_score)
            balanced_scores.append(balanced_score)
            if balanced_score > random_score + 1e-12:
                wins += 1
            elif abs(balanced_score - random_score) <= 1e-12:
                ties += 1

        random_mean = statistics.mean(random_scores)
        balanced_mean = statistics.mean(balanced_scores)
        print(
            f"{count} random={random_mean:.4f}% "
            f"balanced={balanced_mean:.4f}% "
            f"diff_pp={balanced_mean-random_mean:.4f} "
            f"wins={wins}/100 ties={ties}/100"
        )


if __name__ == "__main__":
    main()
