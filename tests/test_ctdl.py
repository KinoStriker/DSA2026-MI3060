import math
import unittest

from shared.CTDL.hashtable import HashTable
from shared.CTDL.heap import MinHeap
from shared.CTDL.graph import Graph


class TestHashTable(unittest.TestCase):
    def test_invalid_capacity(self):
        for cap in (0, -1, -10):
            with self.assertRaises(ValueError):
                HashTable(cap)

    def test_prime_capacity_initialization(self):
        ht = HashTable(10)
        self.assertEqual(ht.capacity(), 11)
        self.assertTrue(ht.is_empty())
        self.assertEqual(ht.size(), 0)

        ht_small = HashTable(1)
        self.assertEqual(ht_small.capacity(), 2)

    def test_put_get_contains_overwrite(self):
        ht = HashTable(5)
        ht.put("CG", 0)
        ht.put("BD", 1)
        ht.put("HK", 2)

        self.assertEqual(ht.size(), 3)
        self.assertFalse(ht.is_empty())
        self.assertEqual(ht.get("CG"), 0)
        self.assertEqual(ht.get("BD"), 1)
        self.assertEqual(ht.get("HK"), 2)
        self.assertIsNone(ht.get("UNKNOWN"))
        self.assertTrue(ht.contains("CG"))
        self.assertFalse(ht.contains("UNKNOWN"))

        # Overwrite does not increase size
        ht.put("CG", 99)
        self.assertEqual(ht.get("CG"), 99)
        self.assertEqual(ht.size(), 3)

    def test_remove_head_middle_tail_and_missing(self):
        ht = HashTable(1)
        # Capacity 2 guarantees collisions across 6 keys
        keys = ["k0", "k1", "k2", "k3", "k4", "k5"]
        for i, k in enumerate(keys):
            ht.put(k, i)

        # Delete missing
        self.assertIsNone(ht.remove("nope"))
        self.assertEqual(ht.size(), 6)

        # Delete every key and confirm gone
        for i, k in enumerate(keys):
            self.assertEqual(ht.remove(k), i)
            self.assertFalse(ht.contains(k))
            self.assertIsNone(ht.get(k))
        self.assertEqual(ht.size(), 0)
        self.assertTrue(ht.is_empty())

    def test_int_and_str_keys_are_distinct(self):
        ht = HashTable(11)
        ht.put(1, "integer_one")
        ht.put("1", "string_one")
        ht.put((1, 2), "tuple_key")

        self.assertEqual(ht.size(), 3)
        self.assertEqual(ht.get(1), "integer_one")
        self.assertEqual(ht.get("1"), "string_one")
        self.assertEqual(ht.get((1, 2)), "tuple_key")

        self.assertEqual(ht.remove(1), "integer_one")
        self.assertIsNone(ht.get(1))
        self.assertEqual(ht.get("1"), "string_one")

    def test_rehash_at_load_factor_threshold(self):
        ht = HashTable(5)  # capacity = 5, threshold = 0.75 * 5 = 3.75
        for i in range(3):
            ht.put(f"key_{i}", i)
        self.assertEqual(ht.capacity(), 5)  # 3/5 = 0.60 < 0.75

        ht.put("key_3", 3)  # 4/5 = 0.80 >= 0.75 -> rehash to next_prime(10) = 11
        self.assertEqual(ht.capacity(), 11)
        self.assertLess(ht.load_factor(), 0.75)

        # Insert more to trigger second rehash: 9/11 >= 0.75 -> next_prime(22) = 23
        for i in range(4, 9):
            ht.put(f"key_{i}", i)
        self.assertEqual(ht.capacity(), 23)

        # All entries remain intact after multiple rehashes
        for i in range(9):
            self.assertEqual(ht.get(f"key_{i}"), i)

    def test_keys_values_items_and_string_helpers(self):
        ht = HashTable(5)
        expected = {"CG": 0, "BD": 1, "HK": 2, "DD": 3}
        for k, v in expected.items():
            ht.put(k, v)

        keys, nk = ht.keys()
        vals, nv = ht.values()
        pairs, np = ht.items()

        self.assertEqual(nk, 4)
        self.assertEqual(nv, 4)
        self.assertEqual(np, 4)
        self.assertEqual(set(keys[:nk]), set(expected.keys()))
        self.assertEqual(set(vals[:nv]), set(expected.values()))
        self.assertEqual(dict(pairs[:np]), expected)
        self.assertGreaterEqual(ht.collision_count(), 0)
        self.assertIn("CG", str(ht))
        self.assertIn(":", ht.bucket_string())


class TestMinHeap(unittest.TestCase):
    def test_invalid_capacity(self):
        for cap in (0, -5):
            with self.assertRaises(ValueError):
                MinHeap(cap)

    def test_empty_errors(self):
        h = MinHeap()
        self.assertTrue(h.is_empty())
        self.assertEqual(h.size(), 0)
        with self.assertRaises(IndexError):
            h.pop()
        with self.assertRaises(IndexError):
            h.peek()

    def test_push_peek_pop_and_resize(self):
        h = MinHeap(2)
        values = [50, 20, 40, 10, 30, 5, 25, 10, 100, -3]
        for v in values:
            h.push(v)

        self.assertEqual(h.size(), len(values))
        self.assertEqual(h.peek(), -3)
        self.assertGreaterEqual(h._capacity, len(values))

        popped = [h.pop() for _ in range(len(values))]
        self.assertEqual(popped, sorted(values))
        self.assertTrue(h.is_empty())

    def test_build_floyd_heapify_and_pop_all(self):
        h = MinHeap()
        items = [42, 7, 19, 3, 25, 7, 1, 14]
        h.build(items, len(items))
        self.assertEqual(h.size(), len(items))
        self.assertEqual(h.peek(), 1)

        out, n = h.pop_all()
        self.assertEqual(n, len(items))
        self.assertEqual(out[:n], sorted(items))
        self.assertTrue(h.is_empty())

    def test_build_empty_and_negative(self):
        h = MinHeap()
        h.build([], 0)
        self.assertTrue(h.is_empty())
        with self.assertRaises(ValueError):
            h.build([1, 2], -1)

    def test_tuple_ordering_for_dijkstra(self):
        h = MinHeap()
        h.push((5.5, 2))
        h.push((2.0, 3))
        h.push((2.0, 1))
        self.assertEqual(h.pop(), (2.0, 1))
        self.assertEqual(h.pop(), (2.0, 3))
        self.assertEqual(h.pop(), (5.5, 2))


class TestGraph(unittest.TestCase):
    def test_invalid_vertex_count(self):
        for bad in (-1, -100, True, False, 3.5, "5"):
            with self.assertRaises(ValueError):
                Graph(bad)

    def test_invalid_weights_and_vertices(self):
        g = Graph(3)
        for bad_w in (True, False, math.inf, -math.inf, math.nan, "4"):
            with self.assertRaises(ValueError):
                g.add_edge(0, 1, bad_w)

        with self.assertRaises(ValueError):
            g.add_edge(1, 1, 5)  # self-loop

        with self.assertRaises(IndexError):
            g.add_edge(-1, 1, 5)
        with self.assertRaises(IndexError):
            g.add_edge(0, 3, 5)
        with self.assertRaises(IndexError):
            g.neighbors(3)

    def test_bidirectional_shared_edge_and_one_way_upgrade(self):
        g = Graph(4)
        g.add_edge(0, 1, 4.5, two_way=True)
        self.assertEqual(g.vertex_count(), 4)
        self.assertEqual(g.edge_count(), 1)
        self.assertEqual(g.arc_count(), 2)
        self.assertTrue(g.has_edge(0, 1))
        self.assertTrue(g.has_edge(1, 0))
        self.assertEqual(g.weight(0, 1), 4.5)
        self.assertEqual(g.weight(1, 0), 4.5)
        self.assertIsNone(g.weight(0, 2))

        # One-way edge
        g.add_edge(2, 3, 7.0, two_way=False)
        self.assertEqual(g.edge_count(), 2)
        self.assertEqual(g.arc_count(), 3)
        self.assertTrue(g.has_edge(2, 3))
        self.assertFalse(g.has_edge(3, 2))
        self.assertIn("2 -> 3 (7.0)", g.edges_string())

        # Conflicting weight rejected
        with self.assertRaises(ValueError):
            g.add_edge(3, 2, 9.0, two_way=False)

        # Adding reverse one-way with SAME weight upgrades to bidirectional
        g.add_edge(3, 2, 7.0, two_way=False)
        self.assertEqual(g.edge_count(), 2)
        self.assertEqual(g.arc_count(), 4)
        self.assertTrue(g.has_edge(3, 2))
        self.assertIn("2 - 3 (7.0)", g.edges_string())

    def test_block_unblock_clear_blocks_and_neighbors(self):
        g = Graph(3)
        g.add_edge(0, 1, 2.0, two_way=True)
        g.add_edge(0, 2, 5.0, two_way=True)

        self.assertFalse(g.block_edge(1, 2))  # non-existent edge
        self.assertFalse(g.unblock_edge(1, 2))
        self.assertFalse(g.is_blocked(1, 2))

        self.assertTrue(g.block_edge(0, 1))
        self.assertTrue(g.is_blocked(0, 1))
        self.assertTrue(g.is_blocked(1, 0))  # shared Edge blocks both directions
        self.assertTrue(g.has_edge(0, 1))    # structural edge still exists
        self.assertEqual(g.weight(0, 1), 2.0)

        nbrs, cnt = g.neighbors(0)
        self.assertEqual(cnt, 1)
        self.assertEqual(nbrs[0], (2, 5.0))

        nbrs1, cnt1 = g.neighbors(1)
        self.assertEqual(cnt1, 0)

        self.assertTrue(g.unblock_edge(1, 0))
        self.assertFalse(g.is_blocked(0, 1))
        _, cnt_after = g.neighbors(0)
        self.assertEqual(cnt_after, 2)

        g.block_edge(0, 1)
        g.block_edge(0, 2)
        g.clear_blocks()
        self.assertFalse(g.is_blocked(0, 1))
        self.assertFalse(g.is_blocked(0, 2))


if __name__ == "__main__":
    unittest.main()
