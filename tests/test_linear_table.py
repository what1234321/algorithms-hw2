import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from horner import horner
from linear_table import LinearProbingTable, TableFullError
from test_hash_table import DEMO, TableContract, keys_with_home


class LinearContractTest(TableContract, unittest.TestCase):
    """test_hash_table.py의 공통 규칙을 선형 탐지에도 그대로 돌린다."""

    def make(self, size=11, max_load=None):
        return LinearProbingTable(size, max_load=max_load)


class LinearProbingTest(unittest.TestCase):
    def test_default_max_load_is_half(self):
        t = LinearProbingTable(8)
        for i in range(4):
            t.put("k%d" % i, i)
        self.assertEqual(t.size, 8)    # 4/8 = 0.5는 넘지 않는다
        t.put("k4", 4)
        self.assertEqual(t.size, 17)   # 2*8+1

    def test_max_load_above_one_is_rejected(self):
        with self.assertRaises(ValueError):
            LinearProbingTable(8, max_load=1.5)
        LinearProbingTable(8, max_load=1)   # 1은 허용

    def test_collision_demo_size_8(self):
        t = LinearProbingTable(8, max_load=None)
        for url in DEMO:
            t.put(url, 1)
        expected = [
            # (칸, 키, 최초 해시 위치, 들여다본 칸 수)
            (3, "https://google.com", 3, 1),
            (4, "https://naver.com", 4, 1),
            (5, "https://yonsei.ac.kr", 3, 3),   # 3 -> 4 -> 5
            (6, "https://github.com", 5, 2),     # 5 -> 6
        ]
        for index, key, home, probes in expected:
            entry = t.slot(index)
            self.assertEqual((entry.key, entry.home, entry.probes), (key, home, probes))
        for index in (0, 1, 2, 7):
            self.assertIsNone(t.slot(index))

    def test_find_reports_slot_and_probes(self):
        t = LinearProbingTable(8, max_load=None)
        for url in DEMO:
            t.put(url, 1)
        yonsei = t.find("https://yonsei.ac.kr")
        self.assertTrue(yonsei.found)
        self.assertEqual((yonsei.index, yonsei.probes), (5, 3))
        github = t.find("https://github.com")
        self.assertEqual((github.index, github.probes), (6, 2))

    def test_wraps_from_last_slot_to_slot_zero(self):
        t = LinearProbingTable(8, max_load=None)
        a, b, c = keys_with_home(8, 7, 3)
        for key in (a, b, c):
            t.put(key, 1)
        self.assertEqual(t.slot(7).key, a)
        self.assertEqual(t.slot(0).key, b)
        self.assertEqual(t.slot(1).key, c)
        self.assertEqual(t.slot(0).home, 7)
        self.assertEqual(t.slot(0).probes, 2)
        self.assertEqual(t.slot(1).probes, 3)
        found = t.find(c)
        self.assertEqual((found.found, found.index, found.probes), (True, 1, 3))

    def test_unsuccessful_search_counts_the_empty_slot(self):
        t = LinearProbingTable(8, max_load=None)
        a, b = keys_with_home(8, 3, 2)
        miss = t.find(a)
        self.assertEqual((miss.found, miss.index, miss.probes), (False, 3, 1))
        t.put(a, 1)
        miss = t.find(b)
        self.assertEqual((miss.found, miss.index, miss.probes), (False, 4, 2))

    def test_full_table_raises_for_new_key(self):
        t = LinearProbingTable(4, max_load=None)
        for i in range(4):
            t.put("k%d" % i, i)
        self.assertEqual(len(t), 4)
        self.assertEqual(t.load_factor, 1.0)
        with self.assertRaises(TableFullError):
            t.put("another", 1)
        self.assertEqual(len(t), 4)
        self.assertNotIn("another", t)
        for i in range(4):
            self.assertEqual(t.get("k%d" % i), i)

    def test_full_table_still_updates_existing_key(self):
        t = LinearProbingTable(4, max_load=None)
        for i in range(4):
            t.put("k%d" % i, i)
        self.assertFalse(t.put("k2", "new"))
        self.assertEqual(t.get("k2"), "new")
        self.assertEqual(len(t), 4)

    def test_search_in_full_table_terminates(self):
        t = LinearProbingTable(4, max_load=None)
        for i in range(4):
            t.put("k%d" % i, i)
        miss = t.find("missing")
        self.assertFalse(miss.found)
        self.assertIsNone(miss.index)
        self.assertEqual(miss.probes, 4)
        self.assertNotIn("missing", t)

    def test_full_table_found_key_costs_at_most_size(self):
        t = LinearProbingTable(4, max_load=None)
        for i in range(4):
            t.put("k%d" % i, i)
        for i in range(4):
            self.assertLessEqual(t.find("k%d" % i).probes, 4)

    def test_growing_table_never_becomes_full(self):
        t = LinearProbingTable(1, max_load=1)
        for i in range(30):
            t.put("k%d" % i, i)
        self.assertEqual(len(t), 30)
        self.assertLessEqual(t.load_factor, 1.0)

    def test_grow_recomputes_home_and_probes(self):
        t = LinearProbingTable(4, max_load=0.5)
        for i in range(12):
            t.put("k%d" % i, i)
        for index in range(t.size):
            entry = t.slot(index)
            if entry is None:
                continue
            self.assertEqual(entry.home, horner(entry.key, t.size))
            walked = (index - entry.home) % t.size + 1
            self.assertEqual(entry.probes, walked)

    def test_slot_index_out_of_range(self):
        t = LinearProbingTable(4)
        with self.assertRaises(IndexError):
            t.slot(4)
        with self.assertRaises(IndexError):
            t.slot(-1)


if __name__ == "__main__":
    unittest.main()
