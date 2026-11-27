"""Base62 인코딩. 글자 순서는 0-9, a-z, A-Z 이다."""

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
BASE = 62


def encode(n):
    """0 이상의 정수 n을 62진법 문자열로 바꾼다. encode(0)은 "0"이다."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n은 정수여야 한다")
    if n < 0:
        raise ValueError("n은 0 이상이어야 한다")
    if n == 0:
        return ALPHABET[0]
    digits = []
    while n > 0:
        n, r = divmod(n, BASE)
        digits.append(ALPHABET[r])
    return "".join(reversed(digits))


def decode(s):
    """62진법 문자열 s를 정수로 되돌린다. 빈 문자열과 잘못된 글자는 ValueError."""
    if not isinstance(s, str):
        raise TypeError("s는 문자열이어야 한다")
    if s == "":
        raise ValueError("빈 문자열은 디코딩할 수 없다")
    n = 0
    for ch in s:
        value = ALPHABET.find(ch)
        if value < 0:
            raise ValueError("base62에 없는 글자: %r" % ch)
        n = n * BASE + value
    return n
