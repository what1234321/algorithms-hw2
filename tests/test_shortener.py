import functools
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from base62 import encode
from hash_table import HashTable
from linear_table import LinearProbingTable, TableFullError
from shortener import DEMO_URLS, MAX_URL_LENGTH, MODES, Shortener


def each_mode(test):
    """같은 테스트를 개별 체이닝("chain")과 선형 탐지("linear") 모두에서 돌린다."""
    @functools.wraps(test)
    def wrapper(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                test(self, mode)
    return wrapper


class ShortenerTest(unittest.TestCase):
    def test_mode_selects_table_type(self):
        self.assertIsInstance(Shortener("chain").by_url, HashTable)
        self.assertIsInstance(Shortener("chain").by_code, HashTable)
        self.assertIsInstance(Shortener("linear").by_url, LinearProbingTable)
        self.assertIsInstance(Shortener("linear").by_code, LinearProbingTable)

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            Shortener("quadratic")

    @each_mode
    def test_codes_follow_the_sequence_in_base62(self, mode):
        s = Shortener(mode)
        codes = [s.shorten("https://example.com/%d" % i) for i in range(62)]
        self.assertEqual(codes[:3], ["1", "2", "3"])
        self.assertEqual(codes[8], "9")
        self.assertEqual(codes[9], "a")
        self.assertEqual(codes[60], "Z")
        self.assertEqual(codes[61], "10")
        for i, code in enumerate(codes):
            self.assertEqual(code, encode(i + 1))

    @each_mode
    def test_same_url_gets_same_code(self, mode):
        s = Shortener(mode)
        first = s.shorten("https://example.com/a")
        other = s.shorten("https://example.com/b")
        again = s.shorten("https://example.com/a")
        self.assertEqual(first, again)
        self.assertNotEqual(first, other)
        self.assertEqual(len(s), 2)

    @each_mode
    def test_repeating_a_url_does_not_use_up_a_number(self, mode):
        s = Shortener(mode)
        self.assertEqual(s.shorten("https://a.com"), "1")
        self.assertEqual(s.shorten("https://a.com"), "1")
        self.assertEqual(s.shorten("https://b.com"), "2")

    @each_mode
    def test_expand_returns_original_url(self, mode):
        s = Shortener(mode)
        code = s.shorten("https://example.com/path?q=1#frag")
        self.assertEqual(s.expand(code), "https://example.com/path?q=1#frag")

    @each_mode
    def test_expand_unknown_code_is_none(self, mode):
        s = Shortener(mode)
        s.shorten("https://a.com")
        for code in ("2", "zzz", "", "!", "01", "1 ", None, 1, b"1"):
            self.assertIsNone(s.expand(code), repr(code))

    @each_mode
    def test_surrounding_whitespace_is_stripped(self, mode):
        s = Shortener(mode)
        a = s.shorten("https://a.com")
        self.assertEqual(s.shorten("  https://a.com\n"), a)
        self.assertEqual(s.expand(a), "https://a.com")

    @each_mode
    def test_invalid_urls_raise_value_error(self, mode):
        s = Shortener(mode)
        too_long = "https://a.com/" + "x" * MAX_URL_LENGTH
        bad_urls = [
            "", "   ", "\n", "example.com", "www.example.com", "ftp://example.com",
            "javascript:alert(1)", "//example.com", "https:/example.com",
            "https://", "http://", "https:///path", "https://?q=1", "https://#top",
            "https://exa mple.com", "https://a.com/a b", "https://a.com/\nSet-Cookie: x=1",
            "https://a.com/\x00", "https://a.com/\ta", too_long,
        ]
        for bad in bad_urls:
            with self.assertRaises(ValueError, msg=repr(bad[:40])):
                s.shorten(bad)
        self.assertEqual(len(s), 0)

    @each_mode
    def test_non_string_urls_raise_type_error(self, mode):
        s = Shortener(mode)
        for bad in (None, 123, b"https://a.com", ["https://a.com"]):
            with self.assertRaises(TypeError):
                s.shorten(bad)

    @each_mode
    def test_failed_shorten_does_not_use_up_a_number(self, mode):
        s = Shortener(mode)
        with self.assertRaises(ValueError):
            s.shorten("not a url")
        self.assertEqual(s.shorten("https://a.com"), "1")

    @each_mode
    def test_url_at_maximum_length_is_accepted(self, mode):
        s = Shortener(mode)
        url = "https://a.com/" + "x" * (MAX_URL_LENGTH - len("https://a.com/"))
        self.assertEqual(len(url), MAX_URL_LENGTH)
        self.assertEqual(s.expand(s.shorten(url)), url)

    @each_mode
    def test_scheme_is_case_insensitive_and_urls_are_not_normalized(self, mode):
        s = Shortener(mode)
        upper = s.shorten("HTTPS://Example.com")
        lower = s.shorten("https://example.com")
        slash = s.shorten("https://example.com/")
        self.assertEqual([upper, lower, slash], ["1", "2", "3"])
        self.assertEqual(s.expand(upper), "HTTPS://Example.com")

    @each_mode
    def test_non_ascii_url_round_trip(self, mode):
        s = Shortener(mode)
        url = "https://ko.wikipedia.org/wiki/한글"
        self.assertEqual(s.expand(s.shorten(url)), url)

    @each_mode
    def test_many_urls_with_growth(self, mode):
        s = Shortener(mode, size=4)
        codes = [s.shorten("https://example.com/page/%d" % i) for i in range(300)]
        self.assertEqual(len(s), 300)
        for i, code in enumerate(codes):
            self.assertEqual(code, encode(i + 1))
            self.assertEqual(s.expand(code), "https://example.com/page/%d" % i)
        self.assertGreater(s.by_url.size, 4)
        self.assertEqual(s.by_url.size, s.by_code.size)

    @each_mode
    def test_fixed_size_table_never_grows(self, mode):
        s = Shortener(mode, size=16, resize=False)
        for i in range(10):
            s.shorten("https://example.com/%d" % i)
        self.assertEqual(s.by_url.size, 16)

    def test_full_fixed_table_rejects_new_url_but_keeps_old_ones(self):
        s = Shortener("linear", size=4, resize=False)
        codes = [s.shorten("https://example.com/%d" % i) for i in range(4)]
        with self.assertRaises(TableFullError):
            s.shorten("https://example.com/new")
        self.assertEqual(len(s), 4)
        self.assertEqual(s.shorten("https://example.com/2"), codes[2])   # 이미 있는 URL은 된다
        self.assertEqual(s.expand(codes[3]), "https://example.com/3")
        self.assertIsNone(s.expand("5"))

    def test_chaining_never_gets_full(self):
        s = Shortener("chain", size=2, resize=False)
        for i in range(30):
            s.shorten("https://example.com/%d" % i)
        self.assertEqual(len(s), 30)

    def test_collision_demo_chaining(self):
        s = Shortener("chain", size=8, resize=False)
        for url in DEMO_URLS:
            s.shorten(url)
        self.assertEqual([n.key for n in s.by_url.chain(3)],
                         ["https://google.com", "https://yonsei.ac.kr"])

    def test_collision_demo_linear_probing(self):
        s = Shortener("linear", size=8, resize=False)
        for url in DEMO_URLS:
            s.shorten(url)
        yonsei = s.by_url.slot(5)
        self.assertEqual((yonsei.key, yonsei.home, yonsei.probes),
                         ("https://yonsei.ac.kr", 3, 3))
        github = s.by_url.slot(6)
        self.assertEqual((github.key, github.home, github.probes),
                         ("https://github.com", 5, 2))


if __name__ == "__main__":
    unittest.main()
