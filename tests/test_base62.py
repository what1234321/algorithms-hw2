import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from base62 import ALPHABET, decode, encode


class Base62Test(unittest.TestCase):
    def test_alphabet_order(self):
        self.assertEqual(len(ALPHABET), 62)
        self.assertEqual(ALPHABET[:10], "0123456789")
        self.assertEqual(ALPHABET[10:36], "abcdefghijklmnopqrstuvwxyz")
        self.assertEqual(ALPHABET[36:], "ABCDEFGHIJKLMNOPQRSTUVWXYZ")

    def test_encode_zero_is_zero_character(self):
        self.assertEqual(encode(0), "0")

    def test_encode_known_values(self):
        self.assertEqual(encode(1), "1")
        self.assertEqual(encode(9), "9")
        self.assertEqual(encode(10), "a")
        self.assertEqual(encode(35), "z")
        self.assertEqual(encode(36), "A")
        self.assertEqual(encode(61), "Z")
        self.assertEqual(encode(62), "10")
        self.assertEqual(encode(3843), "ZZ")
        self.assertEqual(encode(3844), "100")

    def test_decode_known_values(self):
        self.assertEqual(decode("0"), 0)
        self.assertEqual(decode("a"), 10)
        self.assertEqual(decode("Z"), 61)
        self.assertEqual(decode("10"), 62)
        self.assertEqual(decode("100"), 3844)

    def test_round_trip(self):
        for n in range(0, 5000):
            self.assertEqual(decode(encode(n)), n)
        for n in (2 ** 32, 2 ** 64 + 12345, 10 ** 30):
            self.assertEqual(decode(encode(n)), n)

    def test_encode_has_no_leading_zero(self):
        for n in range(1, 5000):
            self.assertNotEqual(encode(n)[0], "0")

    def test_encode_rejects_negative(self):
        with self.assertRaises(ValueError):
            encode(-1)

    def test_encode_rejects_non_int(self):
        for bad in (1.5, "1", None, True):
            with self.assertRaises(TypeError):
                encode(bad)

    def test_decode_rejects_empty(self):
        with self.assertRaises(ValueError):
            decode("")

    def test_decode_rejects_invalid_characters(self):
        for bad in ("-", "a b", "a_b", "한", "a!", " "):
            with self.assertRaises(ValueError):
                decode(bad)

    def test_decode_rejects_non_str(self):
        for bad in (None, 5, b"a"):
            with self.assertRaises(TypeError):
                decode(bad)

    def test_decode_accepts_leading_zeros(self):
        # SPEC D9: 선행 0은 허용한다 (shortener가 발급하는 코드는 항상 선행 0이 없다).
        self.assertEqual(decode("01"), 1)


if __name__ == "__main__":
    unittest.main()
