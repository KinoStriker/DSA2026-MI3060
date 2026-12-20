import itertools
import unittest

from shared.CTDL.graph import Graph
from shared.algorithms.dijkstra import INF, dijkstra, shortest_path, build_path, path_string
from shared.algorithms.knapsack_dp import knapsack_01, matrix_string
from shared.algorithms.tsp_nearest_neighbor import (
    nearest_neighbor_route,
    held_karp_route,
    fill_table,
    route_string,
    table_string,
)


def brute_force_knapsack(weights, values, capacity):
    best = 0
    n = len(weights)
    for mask in range(1 << n):
        w = sum(weights[i] for i in range(n) if (mask >> i) & 1)
        if w <= capacity:
            v = sum(values[i] for i in range(n) if (mask >> i) & 1)
            if v > best:
                best = v
    return best


def brute_force_tsp(cost, m, start, end):
    mids = [i for i in range(m) if i != start and i != end]
    best = INF
    for perm in itertools.permutations(mids):
        seq = (start,) + perm + (end,)
        total = 0
        ok = True
        for i in range(len(seq) - 1):
            c = cost[seq[i]][seq[i + 1]]
            if c == INF:
                ok = False
                break
            total += c
        if ok and total < best:
            best = total
    return best


class TestDijkstra(unittest.TestCase):
    def _sample_graph(self):
        g = Graph(5)
        for u, v, w in [(0, 1, 4), (0, 2, 1), (2, 1, 2), (1, 3, 1), (2, 3, 5), (3, 4, 3)]:
            g.add_edge(u, v, w, two_way=True)
        g.add_edge(4, 0, 7, two_way=False)
        return g

    def test_shortest_path_and_lazy_deletion(self):
        g = self._sample_graph()
        dist, prev = dijkstra(g, 0)
        self.assertEqual(dist, [0, 3, 1, 4, 7])
        self.assertEqual(prev, [-1, 2, 0, 1, 3])

        cost, path, count = shortest_path(g, 0, 4)
        self.assertEqual(cost, 7)
        self.assertEqual(path[:count], [0, 2, 1, 3, 4])
        self.assertEqual(path_string(path, count), "0 -> 2 -> 1 -> 3 -> 4")

    def test_one_way_and_blocked_edge(self):
        g = self._sample_graph()
        # Direct one-way 4 -> 0 has cost 7 (same as reverse path 4->3->1->2->0 = 7)
        cost, _, _ = shortest_path(g, 4, 0)
        self.assertEqual(cost, 7)

        # Block 2 - 1 forces detour 0 -> 2 -> 3 -> 1 or 0 -> 1
        g.block_edge(2, 1)
        cost2, path2, cnt2 = shortest_path(g, 0, 1)
        self.assertEqual(cost2, 4)
        self.assertEqual(path2[:cnt2], [0, 1])

        # Block both outgoing from 0 -> target unreachable
        g.block_edge(0, 1)
        g.block_edge(0, 2)
        cost3, path3, cnt3 = shortest_path(g, 0, 4)
        self.assertEqual(cost3, INF)
        self.assertIsNone(path3)
        self.assertEqual(cnt3, 0)

    def test_source_equals_target(self):
        g = self._sample_graph()
        cost, path, cnt = shortest_path(g, 2, 2)
        self.assertEqual(cost, 0)
        self.assertEqual(path[:cnt], [2])

    def test_negative_weight_and_invalid_vertex(self):
        g = Graph(2)
        g.add_edge(0, 1, -1)
        with self.assertRaises(ValueError):
            dijkstra(g, 0)

        with self.assertRaises(IndexError):
            dijkstra(g, -1)
        with self.assertRaises(IndexError):
            dijkstra(g, 2)
        with self.assertRaises(IndexError):
            shortest_path(g, 0, 5)


class TestKnapsackDP(unittest.TestCase):
    def test_classic_example_and_matrix(self):
        weights = [2, 3, 4, 1]
        values = [18, 28, 40, 5]
        best, chosen, count, F = knapsack_01(weights, values, 4, 5)

        self.assertEqual(best, 46)
        self.assertEqual(chosen[:count], [0, 1])
        self.assertEqual(sum(weights[chosen[i]] for i in range(count)), 5)
        self.assertEqual(F[4][5], 46)
        self.assertIn("46", matrix_string(F, 4, 5))

    def test_edge_cases(self):
        # 0 items
        best, chosen, count, F = knapsack_01([], [], 0, 10)
        self.assertEqual((best, count), (0, 0))
        self.assertEqual(len(F), 1)

        # 0 capacity
        best, chosen, count, _ = knapsack_01([2, 3], [10, 20], 2, 0)
        self.assertEqual((best, count), (0, 0))

        # All items too heavy
        best, chosen, count, _ = knapsack_01([6, 7, 8], [10, 20, 30], 3, 5)
        self.assertEqual((best, count), (0, 0))

        # Zero-weight item with positive value is selected
        best, chosen, count, _ = knapsack_01([0, 3], [5, 10], 2, 3)
        self.assertEqual(best, 15)
        self.assertEqual(chosen[:count], [0, 1])

    def test_matches_brute_force(self):
        cases = [
            ([2, 3, 4, 5], [3, 4, 5, 6], 5),
            ([1, 2, 3, 4, 5], [10, 15, 40, 50, 60], 7),
            ([60, 100, 110, 75, 50], [70, 120, 95, 100, 85], 60),
            ([3, 3, 4, 2, 1], [12, 13, 20, 9, 5], 6),
        ]
        for weights, values, cap in cases:
            best, chosen, count, _ = knapsack_01(weights, values, len(weights), cap)
            expected = brute_force_knapsack(weights, values, cap)
            self.assertEqual(best, expected)
            self.assertLessEqual(sum(weights[chosen[i]] for i in range(count)), cap)
            self.assertEqual(sum(values[chosen[i]] for i in range(count)), best)
            # Chosen indices strictly ascending
            self.assertEqual(chosen[:count], sorted(chosen[:count]))

    def test_invalid_inputs_including_bool(self):
        with self.assertRaises(ValueError):
            knapsack_01([1], [10], -1, 5)
        with self.assertRaises(ValueError):
            knapsack_01([1], [10], 1, -5)
        with self.assertRaises(ValueError):
            knapsack_01([1.5], [10], 1, 5)
        with self.assertRaises(ValueError):
            knapsack_01([1], [10], 1, 5.5)
        with self.assertRaises(ValueError):
            knapsack_01([True], [10], 1, 5)
        with self.assertRaises(ValueError):
            knapsack_01([1], [10], 1, True)
        with self.assertRaises(ValueError):
            knapsack_01([1], [10], True, 5)


class TestTSP(unittest.TestCase):
    def test_hanoi_4_node_closed_and_open(self):
        cost = [
            [0, 3.5, 4.0, 8.5],
            [3.5, 0, 4.2, 5.0],
            [4.0, 4.2, 0, 5.5],
            [8.5, 5.0, 5.5, 0],
        ]
        # Closed tour from 0
        route_hk, cnt_hk, total_hk = held_karp_route(cost, 4, 0, 0)
        self.assertEqual(cnt_hk, 5)
        self.assertEqual(route_hk[0], 0)
        self.assertEqual(route_hk[-1], 0)
        self.assertAlmostEqual(total_hk, brute_force_tsp(cost, 4, 0, 0), places=9)
        self.assertAlmostEqual(total_hk, 18.0, places=9)

        # Verify table_string works
        mids, k, g, _ = fill_table(cost, 4, 0, 0)
        self.assertEqual(k, 3)
        self.assertIn("Tầng 3:", table_string(mids, k, g))

        # Open path from 1 to 0
        route_open, cnt_open, total_open = held_karp_route(cost, 4, 1, 0)
        self.assertEqual(cnt_open, 4)
        self.assertEqual((route_open[0], route_open[-1]), (1, 0))
        self.assertAlmostEqual(total_open, brute_force_tsp(cost, 4, 1, 0), places=9)
        self.assertIn("->", route_string(route_open, cnt_open))

    def test_held_karp_strictly_beats_nearest_neighbor(self):
        # Asymmetric / trap matrix where greedy Nearest Neighbor picks 0->1->2->3->0 (cost 1+2+10+1=14? let's make classic)
        # 0 -> 1 (1), 1 -> 2 (1), 2 -> 3 (100), 3 -> 0 (1) => NN = 103
        # 0 -> 2 (2), 2 -> 1 (1), 1 -> 3 (2), 3 -> 0 (1) => HK = 6
        cost = [
            [0, 1, 2, 10],
            [10, 0, 1, 2],
            [10, 1, 0, 100],
            [1, 100, 10, 0],
        ]
        _, _, nn_total = nearest_neighbor_route(cost, 4, 0, 0)
        _, _, hk_total = held_karp_route(cost, 4, 0, 0)
        self.assertEqual(nn_total, 103)
        self.assertEqual(hk_total, 6)
        self.assertEqual(hk_total, brute_force_tsp(cost, 4, 0, 0))

    def test_k_zero_and_unreachable_cases(self):
        # m = 2, start=0, end=1 -> k=0
        cost = [[0, 7], [9, 0]]
        route, cnt, total = held_karp_route(cost, 2, 0, 1)
        self.assertEqual((route[:cnt], total), ([0, 1], 7))

        # No edge start -> end
        cost_inf = [[0, INF], [9, 0]]
        self.assertEqual(held_karp_route(cost_inf, 2, 0, 1), (None, 0, INF))
        self.assertEqual(nearest_neighbor_route(cost_inf, 2, 0, 1), (None, 0, INF))

        # Stuck intermediate node
        cost_stuck = [
            [0, 1, INF],
            [1, 0, INF],
            [1, 1, 0],
        ]
        self.assertEqual(held_karp_route(cost_stuck, 3, 0, 0), (None, 0, INF))
        self.assertEqual(nearest_neighbor_route(cost_stuck, 3, 0, 0), (None, 0, INF))

    def test_invalid_start_end(self):
        cost = [[0, 1], [1, 0]]
        for fn in (nearest_neighbor_route, held_karp_route):
            with self.assertRaises(IndexError):
                fn(cost, 2, -1, 0)
            with self.assertRaises(IndexError):
                fn(cost, 2, 0, 2)


if __name__ == "__main__":
    unittest.main()
