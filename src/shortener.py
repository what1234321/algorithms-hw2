"""URL 단축기. 순번을 Base62로 인코딩해 코드를 발급하고, 두 해시 테이블로 저장한다.

by_url  : URL  -> 코드   (같은 URL을 다시 줄이면 기존 코드를 돌려주기 위해)
by_code : 코드 -> URL    (코드로 원래 주소를 찾기 위해)
두 테이블은 mode에 따라 개별 체이닝("chain") 또는 선형 탐지("linear")이다.
"""

from base62 import encode
from hash_table import HashTable
from linear_table import LinearProbingTable

MODES = ("chain", "linear")
MAX_URL_LENGTH = 2048

# 크기 8 테이블에서 충돌을 보여 주는 시연용 URL (이 순서대로 넣는다).
DEMO_URLS = (
    "https://naver.com",
    "https://google.com",
    "https://yonsei.ac.kr",
    "https://github.com",
)


def validate_url(url):
    """앞뒤 공백을 뗀 URL을 돌려준다. 문자열이 아니면 TypeError, 규칙에 어긋나면 ValueError."""
    if not isinstance(url, str):
        raise TypeError("URL은 문자열이어야 한다")
    url = url.strip()
    if url == "":
        raise ValueError("URL이 비어 있다")
    if len(url) > MAX_URL_LENGTH:
        raise ValueError("URL이 너무 길다 (최대 %d자)" % MAX_URL_LENGTH)
    for ch in url:
        if ch.isspace() or ord(ch) < 32 or ord(ch) == 127:
            raise ValueError("URL 안에 공백이나 제어 문자가 있다")
    lower = url.lower()
    if lower.startswith("https://"):
        rest = url[len("https://"):]
    elif lower.startswith("http://"):
        rest = url[len("http://"):]
    else:
        raise ValueError("URL은 http:// 또는 https://로 시작해야 한다")
    host = rest
    for separator in "/?#":
        cut = host.find(separator)
        if cut >= 0:
            host = host[:cut]
    if host == "":
        raise ValueError("URL에 호스트가 없다")
    return url


def make_table(mode, size=16, resize=True):
    """mode에 맞는 빈 해시 테이블. resize=False면 크기를 고정한다."""
    if mode == "chain":
        cls = HashTable
    elif mode == "linear":
        cls = LinearProbingTable
    else:
        raise ValueError("mode는 %s 중 하나여야 한다: %r" % (", ".join(MODES), mode))
    if resize:
        return cls(size)
    return cls(size, max_load=None)


class Shortener:
    def __init__(self, mode="chain", size=16, resize=True):
        self.mode = mode
        self.by_url = make_table(mode, size, resize)
        self.by_code = make_table(mode, size, resize)
        self._next = 1  # 다음에 발급할 순번 (코드 "1"부터)

    def __len__(self):
        return len(self.by_url)

    def shorten(self, url):
        """URL의 코드를 돌려준다. 이미 줄인 URL이면 같은 코드, 새 URL이면 새 코드를 발급한다.
        잘못된 URL이면 예외가 나고 순번은 소모되지 않는다."""
        url = validate_url(url)
        found = self.by_url.find(url)
        if found.found:
            return found.value
        code = encode(self._next)
        # 두 테이블은 항상 같은 개수·같은 크기이므로, 첫 put이 성공하면 둘째도 성공한다.
        self.by_code.put(code, url)
        self.by_url.put(url, code)
        self._next += 1
        return code

    def expand(self, code):
        """코드의 원래 URL. 없는 코드이거나 문자열이 아니면 None."""
        if not isinstance(code, str):
            return None
        found = self.by_code.find(code)
        return found.value if found.found else None
