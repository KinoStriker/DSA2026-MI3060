import json
import math
import os
import unittest

from order.order import Order, PENDING, ASSIGNED, DELIVERED, FAILED, priority_name, status_name
from order.order_book import OrderBook, weight_units
from delivery.route_planner import RoutePlanner

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")


def load_hanoi_data():
    with open(os.path.join(DATA_DIR, "hanoi_districts.json"), encoding="utf-8") as f:
        codes = [d["id"] for d in json.load(f)["districts"]]
    with open(os.path.join(DATA_DIR, "hanoi_graph.json"), encoding="utf-8") as f:
        roads = [
            (e["from"], e["to"], e["distance_km"], e.get("bidirectional", True))
            for e in json.load(f)["edges"]
        ]
    with open(os.path.join(DATA_DIR, "sample_orders.json"), encoding="utf-8") as f:
        orders = [
            Order(
                o["order_id"],
                o["receiver_name"],
                o["receiver_district"],
                o["receiver_address"],
                o["package_type"],
                o["weight_kg"],
                o["shipping_fee_vnd"],
                o["priority_level"],
            )
            for o in json.load(f)["orders"]
        ]
    return codes, roads, orders


class TestOrderAndWeightUnits(unittest.TestCase):
    def test_weight_units_rounds_up_safely(self):
        self.assertEqual(weight_units(0.3), 3)
        self.assertEqual(weight_units(3.2), 32)
        self.assertEqual(weight_units(25.0), 250)
        self.assertEqual(weight_units(12.54), 126)
        self.assertEqual(weight_units(0.01), 1)
        self.assertEqual(weight_units(0.1), 1)

    def test_order_comparison_and_helpers(self):
        o1 = Order("O1", "A", "CG", "Addr", "Doc", 1.0, 20000, 1)
        o2 = Order("O2", "B", "HK", "Addr", "Doc", 1.0, 20000, 3)
        o3 = Order("O3", "C", "BD", "Addr", "Doc", 1.0, 20000, 3)
        self.assertTrue(o2 < o3)  # same priority, smaller ID first
        self.assertTrue(o2 < o1)  # higher priority first
        self.assertEqual(priority_name(3), "Hỏa tốc")
        self.assertEqual(priority_name(True), "?")
        self.assertEqual(priority_name(0), "?")
        self.assertEqual(status_name(PENDING), "Chờ giao")
        self.assertEqual(status_name("UNKNOWN"), "?")


class TestOrderBook(unittest.TestCase):
    def setUp(self):
        self.codes = ["CG", "HK", "BD", "DD", "HBT", "TX", "HD", "TH", "LB", "HM", "NTL", "BTL"]

    def test_init_validation(self):
        for bad_args in [
            (0, 25, 1),
            (12, 0, 1),
            (12, 0.05, 1),
            (12, -5, 1),
            (12, True, 1),
            (12, math.inf, 1),
            (12, math.nan, 1),
            (12, 25, -1),
            (12, 25, True),
            (True, 25, 1),
        ]:
            with self.assertRaises(ValueError):
                OrderBook(self.codes, *bad_args)

    def test_receive_validation_rejects_bad_orders(self):
        book = OrderBook(self.codes, len(self.codes), 25, 1)
        bad_orders = [
            Order("", "A", "CG", "Addr", "P", 1.0, 10000, 1),
            Order("O1", "A", "ZZ", "Addr", "P", 1.0, 10000, 1),
            Order("O1", "A", "CG", "Addr", "P", 0, 10000, 1),
            Order("O1", "A", "CG", "Addr", "P", -2, 10000, 1),
            Order("O1", "A", "CG", "Addr", "P", True, 10000, 1),
            Order("O1", "A", "CG", "Addr", "P", math.inf, 10000, 1),
            Order("O1", "A", "CG", "Addr", "P", 25.01, 10000, 1),  # rounds to 251 > 250
            Order("O1", "A", "CG", "Addr", "P", 1.0, 0, 1),
            Order("O1", "A", "CG", "Addr", "P", 1.0, True, 1),
            Order("O1", "A", "CG", "Addr", "P", 1.0, 10000.5, 1),
            Order("O1", "A", "CG", "Addr", "P", 1.0, 10000, 0),
            Order("O1", "A", "CG", "Addr", "P", 1.0, 10000, 4),
            Order("O1", "A", "CG", "Addr", "P", 1.0, 10000, True),
        ]
        for bad in bad_orders:
            with self.assertRaises(ValueError):
                book.receive(bad)

        # Valid then duplicate ID
        book.receive(Order("DUP", "A", "CG", "Addr", "P", 1.0, 10000, 1))
        with self.assertRaises(ValueError):
            book.receive(Order("DUP", "B", "HK", "Addr", "P", 2.0, 20000, 2))
        self.assertEqual(book.size(), 1)

    def test_sample_data_four_trips_exact(self):
        codes, _, orders = load_hanoi_data()
        book = OrderBook(codes, len(codes), 25, 1)
        for o in orders:
            book.receive(o)

        expected = [
            (["HN_ORD_101", "HN_ORD_102", "HN_ORD_104", "HN_ORD_109", "HN_ORD_113", "HN_ORD_115", "HN_ORD_114"], 24.0, 635000),
            (["HN_ORD_105", "HN_ORD_107", "HN_ORD_111", "HN_ORD_103"], 24.7, 320000),
            (["HN_ORD_112", "HN_ORD_106"], 23.0, 225000),
            (["HN_ORD_108", "HN_ORD_110"], 23.0, 175000),
        ]

        for exp_ids, exp_kg, exp_fee in expected:
            trip = book.prepare_trip()
            ids = [trip.orders[i].order_id for i in range(trip.order_count)]
            self.assertEqual(ids, exp_ids)
            self.assertAlmostEqual(trip.total_weight_kg, exp_kg, places=9)
            self.assertEqual(trip.total_fee, exp_fee)

            # Cannot prepare next trip while orders are still ASSIGNED
            with self.assertRaises(ValueError):
                book.prepare_trip()

            for oid in ids:
                book.mark_delivered(oid)

        self.assertEqual(book.pending_count(), 0)
        self.assertEqual(book.count_status(DELIVERED), 15)
        self.assertEqual(book.total_fee(DELIVERED), 1355000)

        # Empty trip when no pending orders
        empty = book.prepare_trip()
        self.assertEqual(empty.order_count, 0)

    def test_retry_cycle_and_exhaustion(self):
        book = OrderBook(["CG"], 1, 25, 1)
        book.receive(Order("R1", "A", "CG", "Addr", "Doc", 1.0, 20000, 1))

        trip1 = book.prepare_trip()
        self.assertEqual(trip1.order_count, 1)
        self.assertEqual(book.mark_failed("R1"), PENDING)
        self.assertEqual(book.find("R1").retry_count, 1)
        self.assertEqual(book.pending_count(), 1)

        trip2 = book.prepare_trip()
        self.assertEqual(trip2.order_count, 1)
        self.assertEqual(book.mark_failed("R1"), FAILED)
        self.assertEqual(book.count_status(FAILED), 1)
        self.assertEqual(book.pending_count(), 0)

        # Already FAILED -> cannot mark delivered again
        with self.assertRaises(ValueError):
            book.mark_delivered("R1")


class TestRoutePlanner(unittest.TestCase):
    def test_init_validation(self):
        with self.assertRaises(ValueError):
            RoutePlanner([], 0, [], 0, "CG")
        with self.assertRaises(ValueError):
            RoutePlanner(["CG", "CG"], 2, [], 0, "CG")
        with self.assertRaises(ValueError):
            RoutePlanner(["CG"], 1, [], 0, "BD")
        for bad_km in (0, -3, True, math.inf, math.nan):
            with self.assertRaises(ValueError):
                RoutePlanner(["CG", "BD"], 2, [("CG", "BD", bad_km, True)], 1, "CG")

    def test_hanoi_all_four_trips_optimal_routes(self):
        codes, roads, orders = load_hanoi_data()
        planner = RoutePlanner(codes, len(codes), roads, len(roads), "CG")
        book = OrderBook(codes, len(codes), 25, 1)
        for o in orders:
            book.receive(o)

        expected_routes = [
            (["CG", "NTL", "HD", "HBT", "HK", "BD", "TH"], 31.2),
            (["BD", "HK", "DD", "NTL"], 20.3),
            (["CG", "HBT"], 12.6),
            (["TX"], 8.0),
        ]

        total_km = 0.0
        for exp_stops, exp_km in expected_routes:
            trip = book.prepare_trip()
            route = planner.plan_route(trip.districts, trip.district_count)
            self.assertEqual(route.stops[:route.stop_count], exp_stops)
            self.assertAlmostEqual(route.total_km, exp_km, places=6)
            self.assertEqual(route.unreachable_count, 0)
            total_km += route.total_km
            for i in range(trip.order_count):
                book.mark_delivered(trip.orders[i].order_id)

        self.assertAlmostEqual(total_km, 72.1, places=6)

    def test_rerouting_after_blocking_road(self):
        codes, roads, _ = load_hanoi_data()
        planner = RoutePlanner(codes, len(codes), roads, len(roads), "CG")

        # Block direct CG - BD road; reroute from BD to [HK, DD] back to CG
        self.assertTrue(planner.block_road("CG", "BD"))
        self.assertTrue(planner.is_blocked("CG", "BD"))
        route = planner.plan_route(["HK", "DD"], 2, start="BD")
        self.assertEqual(route.start, "BD")
        self.assertEqual(route.hub, "CG")
        self.assertEqual(route.stops[:route.stop_count], ["HK", "DD"])
        self.assertAlmostEqual(route.total_km, 9.3, places=6)
        self.assertNotIn("CG -> BD", str(route))
        self.assertNotIn("BD -> CG", str(route))

    def test_at_start_at_hub_unreachable_and_one_way(self):
        # One-way CG -> HD with no return path; HD must be marked unreachable
        planner = RoutePlanner(
            ["CG", "BD", "HK", "HD"],
            4,
            [("CG", "BD", 4, True), ("BD", "HK", 3, True), ("HK", "CG", 5, True), ("CG", "HD", 2, False)],
            4,
            "CG",
        )
        route = planner.plan_route(["BD", "CG", "HK", "HD"], 4, start="BD")
        self.assertEqual(route.stops[:route.stop_count], ["BD", "HK", "CG"])
        self.assertEqual(route.back.km, 0)
        self.assertEqual(route.unreachable[:route.unreachable_count], ["HD"])

        # Empty stops with start != hub still computes return leg
        ret_only = planner.plan_route([], 0, start="HK")
        self.assertEqual(ret_only.stop_count, 0)
        self.assertEqual(ret_only.total_km, 5)


if __name__ == "__main__":
    unittest.main()
