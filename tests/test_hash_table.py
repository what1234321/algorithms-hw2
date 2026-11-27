"""해시 테이블 테스트. TableContract는 두 구현(체이닝, 선형 탐지)이 함께 지켜야 하는 규칙이고,
test_linear_table.py가 이 규칙을 선형 탐지에도 그대로 돌린다."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from hash_table import HashTable
from horner import horner

DEMO = (
    "https://naver.com",
    "https://google.com",
    "https://yonsei.ac.kr",
    "https://github.com",
)


def keys_with_home(size, home, count):
    """호너 해시 칸 번호가 home인 서로 다른 문자열 count개 (결정적으로 만든다)."""
    keys = []
    n = 0
    while len(keys) < count:
        key = "key-%d" % n
        if horner(key, size) == home:
            keys.append(key)
        n += 1
    return keys


class TableContract:
    """self.make(size, max_load)로 빈 테이블을 만드는 클래스가 섞어 쓴다."""

    def make(self, size=11, max_load=None):
        raise NotImplementedError

    def test_empty_table(self):
        t = self.make()
        self.assertEqual(len(t), 0)
        self.assertEqual(t.load_factor, 0.0)
        self.assertNotIn("a", t)
        self.assertIsNone(t.get("a"))
        self.assertEqual(t.get("a", 5), 5)
        result = t.find("a")
        self.assertFalse(result.found)
        self.assertIsNone(result.value)

    def test_put_and_get(self):
        t = self.make()
        self.assertTrue(t.put("a", 1))
        self.assertEqual(t.get("a"), 1)
        self.assertIn("a", t)
        self.assertEqual(len(t), 1)

    def test_put_existing_key_updates_value(self):
        t = self.make()
        self.assertTrue(t.put("a", 1))
        self.assertFalse(t.put("a", 2))
        self.assertEqual(t.get("a"), 2)
        self.assertEqual(len(t), 1)

    def test_none_is_a_valid_value(self):
        t = self.make()
        t.put("k", None)
        self.assertIn("k", t)
        self.assertTrue(t.find("k").found)
        self.assertIsNone(t.get("k", "default"))

    def test_many_keys_round_trip(self):
        t = self.make(size=101)
        for i in range(80):
            t.put("url-%d" % i, i)
        self.assertEqual(len(t), 80)
        for i in range(80):
            self.assertEqual(t.get("url-%d" % i), i)
        self.assertNotIn("url-80", t)

    def test_size_and_load_factor(self):
        t = self.make(size=8)
        self.assertEqual(t.size, 8)
        for key in keys_with_home(8, 0, 1) + keys_with_home(8, 1, 1) + \
                keys_with_home(8, 2, 1) + keys_with_home(8, 3, 1):
            t.put(key, 1)
        self.assertEqual(len(t), 4)
        self.assertEqual(t.load_factor, 0.5)

    def test_successful_find_costs_at_least_one(self):
        t = self.make()
        t.put("a", 1)
        self.assertGreaterEqual(t.find("a").probes, 1)

    def test_invalid_size(self):
        for bad in (0, -1):
            with self.assertRaises(ValueError):
                self.make(size=bad)
        for bad in (2.5, "8", True, None):
            with self.assertRaises(TypeError):
                self.make(size=bad)

    def test_invalid_max_load(self):
        for bad in (0, -1, 0.0):
            with self.assertRaises(ValueError):
                self.make(max_load=bad)
        for bad in ("1", True):
            with self.assertRaises(TypeError):
                self.make(max_load=bad)

    def test_keys_must_be_str(self):
        t = self.make()
        with self.assertRaises(TypeError):
            t.put(1, "x")
        with self.assertRaises(TypeError):
            t.get(1)
        with self.assertRaises(TypeError):
            t.find(None)
        with self.assertRaises(TypeError):
            1 in t

    def test_fixed_size_when_max_load_is_none(self):
        t = self.make(size=11, max_load=None)
        for i in range(8):
            t.put("k%d" % i, i)
        self.assertEqual(t.size, 11)

    def test_grows_and_keeps_every_key(self):
        t = self.make(size=4, max_load=0.5)
        for i in range(60):
            t.put("url-%d" % i, i)
            self.assertLessEqual(t.load_factor, 0.5)
        self.assertGreater(t.size, 4)
        self.assertEqual(len(t), 60)
        for i in range(60):
            self.assertEqual(t.get("url-%d" % i), i)

    def test_update_does_not_grow(self):
        t = self.make(size=4, max_load=0.5)
        t.put("a", 1)
        t.put("b", 2)
        size = t.size
        for i in range(10):
            t.put("a", i)
        self.assertEqual(t.size, size)
        self.assertEqual(len(t), 2)


class ChainingTest(TableContract, unittest.TestCase):
    def make(self, size=11, max_load=None):
        return HashTable(size, max_load=max_load)

    def test_default_max_load_is_one(self):
        t = HashTable(4)
        for i in range(4):
            t.put("k%d" % i, i)
        self.assertEqual(t.size, 4)   # 적재율 1.0은 넘지 않는다
        t.put("k4", 4)
        self.assertEqual(t.size, 9)   # 2*4+1

    def test_max_load_above_one_is_allowed(self):
        t = HashTable(2, max_load=3.0)
        for i in range(6):
            t.put("k%d" % i, i)
        self.assertEqual(t.size, 2)

    def test_bucket_is_horner_index(self):
        t = HashTable(8, max_load=None)
        for url in DEMO:
            t.put(url, 1)
            self.assertEqual(t.find(url).index, horner(url, 8))

    def test_collision_demo_size_8(self):
        t = HashTable(8, max_load=None)
        for url in DEMO:
            t.put(url, 1)
        self.assertEqual([n.key for n in t.chain(3)],
                         ["https://google.com", "https://yonsei.ac.kr"])
        self.assertEqual([n.key for n in t.chain(4)], ["https://naver.com"])
        self.assertEqual([n.key for n in t.chain(5)], ["https://github.com"])
        for index in (0, 1, 2, 6, 7):
            self.assertEqual(t.chain(index), [])

    def test_new_nodes_are_appended_to_the_tail(self):
        t = HashTable(5, max_load=None)
        a, b, c = keys_with_home(5, 2, 3)
        for key in (a, b, c):
            t.put(key, 1)
        self.assertEqual([n.key for n in t.chain(2)], [a, b, c])

    def test_successful_cost_is_position_in_chain(self):
        t = HashTable(5, max_load=None)
        a, b, c = keys_with_home(5, 2, 3)
        for key in (a, b, c):
            t.put(key, 1)
        self.assertEqual(t.find(a).probes, 1)
        self.assertEqual(t.find(b).probes, 2)
        self.assertEqual(t.find(c).probes, 3)

    def test_unsuccessful_cost_is_chain_length(self):
        t = HashTable(5, max_load=None)
        a, b, missing = keys_with_home(5, 2, 3)
        t.put(a, 1)
        t.put(b, 1)
        result = t.find(missing)
        self.assertFalse(result.found)
        self.assertEqual(result.probes, 2)
        empty_bucket_key = keys_with_home(5, 4, 1)[0]
        self.assertEqual(t.find(empty_bucket_key).probes, 0)

    def test_everything_can_share_one_bucket(self):
        t = HashTable(1, max_load=None)
        for i in range(50):
            t.put("k%d" % i, i)
        self.assertEqual(len(t.chain(0)), 50)
        self.assertEqual(t.find("k49").probes, 50)
        self.assertEqual(t.get("k0"), 0)

    def test_chain_index_out_of_range(self):
        t = HashTable(4)
        with self.assertRaises(IndexError):
            t.chain(4)
        with self.assertRaises(IndexError):
            t.chain(-1)

    def test_grow_rehashes_into_new_buckets(self):
        t = HashTable(4, max_load=0.5)
        for i in range(10):
            t.put("k%d" % i, i)
        for i in range(10):
            result = t.find("k%d" % i)
            self.assertEqual(result.index, horner("k%d" % i, t.size))


if __name__ == "__main__":
    unittest.main()
