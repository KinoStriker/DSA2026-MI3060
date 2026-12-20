import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from order.order import DELIVERED, FAILED, PENDING
from top.stat import DayStat, ratio
from top.top import Top

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestDayStat(unittest.TestCase):
    def test_ratio_zero_denominator(self):
        self.assertEqual(ratio(5, 0), 0)
        self.assertAlmostEqual(ratio(3, 6), 0.5)

    def test_empty_report_no_division_by_zero(self):
        stat = DayStat(25)
        report = stat.report(0, 0, 0)
        self.assertIn("THỐNG KÊ CUỐI NGÀY", report)
        self.assertIn("Doanh thu", report)


class TestTopIntegration(unittest.TestCase):
    def _run_top_with_inputs(self, inputs):
        top = Top()
        with patch("builtins.input", side_effect=inputs):
            return top, None

    def test_full_day_normal_flow(self):
        # Receive defaults (Enter, Enter, Enter) -> 4 trips (Enter start, y to go, Enter legs, y orders) -> End of day
        answers = ["", "", ""]  # hub=CG, cap=25, max_retries=1

        # Trip 1: 7 stops (CG at start has no drive prompt), 6 drives + back = 7 drive prompts, 7 orders
        trip1_inputs = ["", "y", "y", "", "y", "", "y", "", "y", "", "y", "", "y", "", "y", ""]
        # Trip 2: 4 stops, 4 drives + back = 5 drive prompts, 4 orders
        trip2_inputs = ["", "y", "", "y", "", "y", "", "y", "", "y", ""]
        # Trip 3: 2 stops (CG at start), 1 drive + back = 2 drive prompts, 2 orders
        trip3_inputs = ["", "y", "y", "", "y", ""]
        # Trip 4: 1 stop, 1 drive + back = 2 drive prompts, 2 orders
        trip4_inputs = ["", "y", "", "y", "y", ""]

        top = Top()
        with patch("builtins.input", side_effect=answers + trip1_inputs + trip2_inputs + trip3_inputs + trip4_inputs):
            top.receive_goods()
            for _ in range(4):
                top.find_route()

        self.assertEqual(top._book.pending_count(), 0)
        self.assertEqual(top._book.count_status(DELIVERED), 15)
        self.assertEqual(top._stat.trips, 4)
        self.assertAlmostEqual(top._stat.km, 72.1, places=6)
        self.assertEqual(top._stat.revenue, 1355000)
        self.assertEqual(top._stat.reroutes, 0)

    def test_mid_trip_stop_block_and_reroute(self):
        # Trip 1 route: CG (0km) -> NTL (3.5) -> HD (5.0) -> HBT (9.7) -> HK (2.5) -> BD (2.8) -> TH (3.2) -> CG (4.5)
        # Deliver at CG, drive to NTL & deliver, drive to HD & deliver, THEN STOP ("d") before HD -> TX -> HBT!
        # Block edge HD - TX, then re-run find_route from HD for remaining stops [HBT, HK, BD, TH]
        top = Top()
        with patch("builtins.input", side_effect=["", "", ""]):
            top.receive_goods()

        with patch("builtins.input", side_effect=["", "y", "y", "", "y", "", "y", "d"]):
            top.find_route()

        self.assertEqual(top._position, "HD")
        self.assertIsNotNone(top._trip)
        self.assertEqual(top._left_count, 4)

        # Block HD - TX and exit menu 3
        with patch("builtins.input", side_effect=["1", "HD", "TX", "0"]):
            top.change_route()
        self.assertTrue(top._planner.is_blocked("HD", "TX"))

        # Reroute from HD, complete remaining 4 stops and return to CG
        with patch("builtins.input", side_effect=[
            "", "y",
            "", "y", "", "y", "", "y", "", "y", "",
        ]):
            top.find_route()

        self.assertEqual(top._stat.reroutes, 1)
        self.assertIsNone(top._trip)
        self.assertEqual(top._position, "CG")
        self.assertEqual(top._stat.delivered, 7)

    def test_unreachable_district_auto_fails_and_retry(self):
        top = Top()
        with patch("builtins.input", side_effect=["", "", ""]):
            top.receive_goods()

        # Isolate HD completely before Trip 1
        with patch("builtins.input", side_effect=[
            "1", "TX", "HD",
            "1", "NTL", "HD",
            "1", "HM", "HD",
            "0",
        ]):
            top.change_route()

        # Complete Trip 1: HD is unreachable, so HN_ORD_115 fails automatically and returns to PENDING (retry 1)
        with patch("builtins.input", side_effect=[
            "", "y",
            "y",      # CG: HN_ORD_113
            "", "y",  # NTL: HN_ORD_114
            "", "y",  # TH: HN_ORD_109
            "", "y",  # BD: HN_ORD_104
            "", "y",  # HK: HN_ORD_101
            "", "y",  # HBT: HN_ORD_102
            "",       # back to CG
        ]):
            top.find_route()

        o115 = top._book.find("HN_ORD_115")
        self.assertEqual(o115.status, PENDING)
        self.assertEqual(o115.retry_count, 1)
        self.assertEqual(top._stat.failed_attempts, 1)

        # Run Trip 2 with HD still isolated -> HN_ORD_115 fails permanently (FAILED)
        with patch("builtins.input", side_effect=[
            "", "y",
            "", "y",  # first reachable stop
            "", "y",
            "", "y",
            "", "y",
            "",
        ]):
            top.find_route()

        self.assertEqual(top._book.find("HN_ORD_115").status, FAILED)
        self.assertEqual(top._book.count_status(FAILED), 1)

    def test_load_orders_rejects_json_null_fields(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            for fname in ("hanoi_districts.json", "hanoi_graph.json"):
                src = os.path.join(PROJECT_ROOT, "data", fname)
                with open(src, encoding="utf-8") as fin, open(os.path.join(tmpdir, fname), "w", encoding="utf-8") as fout:
                    fout.write(fin.read())
            bad_orders = {
                "orders": [
                    {
                        "order_id": None,
                        "receiver_district": "CG",
                        "weight_kg": 1.0,
                        "shipping_fee_vnd": 20000,
                        "priority_level": 1,
                    },
                    {
                        "order_id": "OK_1",
                        "receiver_district": None,
                        "weight_kg": 1.0,
                        "shipping_fee_vnd": 20000,
                        "priority_level": 1,
                    },
                    {
                        "order_id": "OK_2",
                        "receiver_district": "CG",
                        "weight_kg": 1.0,
                        "shipping_fee_vnd": 20000,
                        "priority_level": 1,
                    },
                ]
            }
            with open(os.path.join(tmpdir, "sample_orders.json"), "w", encoding="utf-8") as f:
                json.dump(bad_orders, f)

            top = Top()
            top._read_map(tmpdir)
            from order.order_book import OrderBook
            top._book = OrderBook(top._codes, top._district_count, 25, 1)
            top._stat = DayStat(25)
            top._load_orders(tmpdir)
            self.assertEqual(top._stat.received, 1)
            self.assertEqual(top._stat.rejected, 2)

    def test_cli_subprocess_full_day(self):
        lines = [
            "1", "", "", "",
            "2", "", "y", "y", "", "y", "", "y", "", "y", "", "y", "", "y", "", "y", "",
            "2", "", "y", "", "y", "", "y", "", "y", "", "y", "",
            "2", "", "y", "y", "", "y", "",
            "2", "", "y", "", "y", "y", "",
            "4",
            "0",
        ]
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(
            [sys.executable, "-m", "top.menu"],
            input="\n".join(lines) + "\n",
            text=True,
            encoding="utf-8",
            capture_output=True,
            cwd=PROJECT_ROOT,
            env=env,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("Nhận 15/15 đơn", proc.stdout)
        self.assertIn("THỐNG KÊ CUỐI NGÀY", proc.stdout)
        self.assertIn("Đã giao               : 15 (100.0% số đơn nhận)", proc.stdout)
        self.assertIn("Tổng                  : 72.1 km", proc.stdout)
        self.assertIn("Doanh thu             : 1,355,000đ", proc.stdout)


if __name__ == "__main__":
    unittest.main()
