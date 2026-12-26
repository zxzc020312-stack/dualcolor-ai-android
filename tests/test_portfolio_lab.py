import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "portfolio_lab.py"
spec = importlib.util.spec_from_file_location("portfolio_lab", MODULE_PATH)
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)


class PortfolioLabTests(unittest.TestCase):
    def test_dlt_pairs_are_unique_and_degree_balanced(self):
        pairs = lab.balanced_dlt_back_pairs(10, 20261228)
        self.assertEqual(len(pairs), 10)
        self.assertEqual(len({tuple(pair) for pair in pairs}), 10)
        degree = [sum(number in pair for pair in pairs) for number in range(1, 13)]
        self.assertLessEqual(max(degree) - min(degree), 1)

    def test_ssq_blues_cover_all_before_repeating(self):
        blues = lab.balanced_ssq_blues(20, 20261228)
        self.assertEqual(set(blues), set(range(1, 17)))
        degree = [blues.count(number) for number in range(1, 17)]
        self.assertLessEqual(max(degree) - min(degree), 1)

    def test_rules(self):
        self.assertEqual(lab.dlt_prize([1,2,3,4,5],[1,2],[1,2,3,4,5],[1,2]), 1)
        self.assertEqual(lab.dlt_prize([1,2,3,4,5],[1,2],[1,2,3,4,5],[1,3]), 2)
        self.assertEqual(lab.dlt_prize([1,2,3,4,5],[1,2],[1,2,3,4,6],[1,2]), 3)
        self.assertEqual(lab.dlt_prize([1,2,3,4,5],[1,2],[1,2,3,6,7],[1,2]), 5)
        self.assertEqual(lab.ssq_prize([1,2,3,4,5,6],1,[1,2,3,4,5,6],1), 1)
        self.assertEqual(lab.ssq_prize([1,2,3,4,5,6],1,[1,2,3,4,5,6],2), 2)
        self.assertEqual(lab.ssq_prize([1,2,3,4,5,6],1,[1,2,3,4,5,8],1), 3)
        self.assertEqual(lab.ssq_prize([1,2,3,4,5,6],1,[1,2,3,7,8,9],2,True), 7)


    def test_twenty_draw_paper_ledger_never_claims_profit_with_missing_payout(self):
        results = [
            {"virtual_cost_cny": 20, "total_payout_cny": 0},
            {"virtual_cost_cny": 20, "total_payout_cny": None},
        ]
        summary = lab.summarize_results(results)
        self.assertEqual(summary["graded_draws"], 2)
        self.assertEqual(summary["virtual_cost_cny"], 40)
        self.assertIsNone(summary["virtual_net_cny"])
        self.assertEqual(summary["real_betting_recommendation"], "NO_REAL_BETTING_DURING_PAPER_TEST")

    def test_negative_paper_net_pauses_real_betting(self):
        results = [
            {"virtual_cost_cny": 20, "total_payout_cny": 0},
            {"virtual_cost_cny": 20, "total_payout_cny": 5},
        ]
        summary = lab.summarize_results(results)
        self.assertEqual(summary["virtual_net_cny"], -35)
        self.assertEqual(summary["real_betting_recommendation"], "PAUSE")


    def test_four_way_same_issue_comparison_lock(self):
        portfolio = {"game":"DLT","tickets":[
            {"front":[1,2,3,4,5],"back":[1,2]},
            {"front":[6,7,8,9,10],"back":[1,3]},
        ]}
        snapshots = lab.lock_comparison_set(
            portfolio, "TEST002", "2030-01-01T21:00:00+08:00", 20261228,
            "2030-01-01T20:00:00+08:00"
        )
        self.assertEqual(set(snapshots), {"model_raw","balanced","same_front_random","full_random"})
        self.assertEqual(len({s["snapshot_sha256"] for s in snapshots.values()}), 4)
        for snapshot in snapshots.values():
            lab.verify_snapshot(snapshot)
            self.assertEqual(snapshot["issue"], "TEST002")
            self.assertEqual(snapshot["ticket_count"], 2)
        original_fronts = [t["front"] for t in snapshots["model_raw"]["tickets"]]
        for variant in ("balanced","same_front_random"):
            self.assertEqual([t["front"] for t in snapshots[variant]["tickets"]], original_fronts)

    def test_strategy_comparison_summary_groups_separately(self):
        results = [
            {"variant":"balanced","virtual_cost_cny":20,"total_payout_cny":5},
            {"variant":"balanced","virtual_cost_cny":20,"total_payout_cny":0},
            {"variant":"model_raw","virtual_cost_cny":20,"total_payout_cny":10},
        ]
        summary = lab.summarize_by_variant(results)
        self.assertEqual(summary["balanced"]["virtual_net_cny"], -35)
        self.assertEqual(summary["balanced"]["real_betting_recommendation"], "PAUSE")
        self.assertEqual(summary["model_raw"]["virtual_net_cny"], -10)

    def test_snapshot_is_immutable_and_time_ordered(self):
        portfolio = {"game":"SSQ","tickets":[{"red":[1,2,3,4,5,6],"blue":1}]}
        snapshot = lab.lock_snapshot(portfolio,"TEST","2030-01-01T21:00:00+08:00","2030-01-01T20:00:00+08:00")
        lab.verify_snapshot(snapshot)
        changed = dict(snapshot)
        changed["tickets"] = []
        with self.assertRaises(ValueError):
            lab.verify_snapshot(changed)
        with self.assertRaises(ValueError):
            lab.lock_snapshot(portfolio,"TEST","2030-01-01T20:00:00+08:00","2030-01-01T21:00:00+08:00")


if __name__ == "__main__":
    unittest.main()
