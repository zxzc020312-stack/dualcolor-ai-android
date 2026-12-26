# DUAL AI Mathematical Portfolio Coverage Research

Date: 2026-12-26

## Scope

This phase measures exact portfolio coverage under the published lottery rules. It does not predict future draw numbers and does not claim positive expected value.

## Complete outcome spaces

- Super Lotto (DLT): C(35,5) * C(12,2) = 324,632 * 66 = 21,425,712 outcomes.
- Double Color Ball (SSQ): C(33,6) * 16 = 1,107,568 * 16 = 17,721,088 outcomes.

The exact engines enumerate every possible draw outcome and calculate the union of tickets reaching at least each prize tier. They are separate from historical backtests and model scores.

## Portfolio invariants

- With N distinct complete tickets, first-prize coverage is exactly N outcomes.
- DLT: keeping all N front combinations distinct maximizes first/second-prize outcome coverage for a fixed N. Back-pair reassignment does not change first- or second-prize coverage when the front combinations remain distinct.
- SSQ: keeping all N red combinations distinct maximizes first/second-prize outcome coverage for a fixed N. Blue reassignment does not change first- or second-prize coverage when red combinations remain distinct.
- A portfolio can improve lower-tier 'at least one prize' coverage without improving first- or second-prize odds.

## Candidate secondary objectives

- DLT: after preserving distinct front combinations, test unique back pairs with balanced per-number degrees. Compare against random pairs and random unique pairs using the exact DLT engine.
- SSQ: after preserving distinct red combinations, cover distinct blue numbers before repeating them. This increases the chance of at least a sixth-prize blue match; it does not imply profit.
- Do not use 'any-prize coverage' as a proxy for net return. Display first prize, exact second prize, any-prize coverage, expected payout, and net result separately.

## Financial and scientific safeguards

- Fixed ticket count and budget; no chase betting.
- Keep paper/simulated forecasts separate from purchased tickets.
- Lock every forecast before the draw.
- Compare against same-ticket-count random baselines.
- Do not promote a heuristic unless it is reproducible and improves its declared metric out of sample.
- A change in lower-tier coverage must never be described as an increase in first-prize probability.

## Regression checks

The DLT exact engine checks all 21,425,712 outcomes and known single-ticket prize-tier counts.

The SSQ exact engine checks all 17,721,088 outcomes and known single-ticket prize-tier counts.

The lightweight CI workflow compiles both engines with warnings as errors and runs the exact regression tests.