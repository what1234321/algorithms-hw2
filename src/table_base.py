"""두 해시 테이블이 함께 쓰는 검사 함수와 탐색 결과 타입."""

from collections import namedtuple

# found: 찾았는가, value: 값(없으면 None),
# probes: 비교한 노드 수(체이닝) 또는 들여다본 칸 수(선형 탐지),
# index: 키가 있는(또는 있어야 할) 칸 번호. 선형 탐지에서 가득 찬 테이블이면 None.
Lookup = namedtuple("Lookup", "found value probes index")


def check_size(size):
    if isinstance(size, bool) or not isinstance(size, int):
        raise TypeError("size는 정수여야 한다")
    if size < 1:
        raise ValueError("size는 1 이상이어야 한다")


def check_max_load(max_load, upper=None):
    """max_load는 None(크기를 늘리지 않음)이거나 0보다 큰 수. upper가 있으면 그 이하."""
    if max_load is None:
        return
    if isinstance(max_load, bool) or not isinstance(max_load, (int, float)):
        raise TypeError("max_load는 수 또는 None이어야 한다")
    if not max_load > 0:
        raise ValueError("max_load는 0보다 커야 한다")
    if upper is not None and max_load > upper:
        raise ValueError("max_load는 %s 이하여야 한다" % upper)


def check_key(key):
    if not isinstance(key, str):
        raise TypeError("키는 문자열이어야 한다")
