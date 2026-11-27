"""선형 탐지 해시 테이블. 충돌하면 다음 칸으로 한 칸씩 넘어가고, 끝 칸 다음은 0번이다.

HashTable과 같은 인터페이스(put, get, find, len, in, size, load_factor)를 가진다.
삭제 기능은 없다. 파이썬 내장 사전, 집합, 내장 해시 함수는 쓰지 않는다.
"""

from horner import horner
from table_base import Lookup, check_key, check_max_load, check_size


class TableFullError(Exception):
    """크기를 늘리지 않는 테이블이 가득 찼는데 새 키를 넣으려 할 때."""


class Entry:
    __slots__ = ("key", "value", "home", "probes")

    def __init__(self, key, value, home, probes):
        self.key = key
        self.value = value
        self.home = home      # 최초 해시 위치
        self.probes = probes  # 넣을 때 들여다본 칸 수(비어 있던 마지막 칸 포함)


class LinearProbingTable:
    def __init__(self, size=16, max_load=0.5):
        """size: 처음 칸 수. max_load: 적재율이 이 값(1 이하)을 넘으려 하면 칸을 2*size+1로
        늘린다. None이면 크기를 고정하고, 가득 차면 새 키에서 TableFullError가 난다."""
        check_size(size)
        check_max_load(max_load, upper=1)
        self._size = size
        self._max_load = max_load
        self._slots = [None] * size
        self._count = 0

    @property
    def size(self):
        return self._size

    @property
    def load_factor(self):
        return self._count / self._size

    def __len__(self):
        return self._count

    def __contains__(self, key):
        return self.find(key).found

    def get(self, key, default=None):
        result = self.find(key)
        return result.value if result.found else default

    def find(self, key):
        """탐색 결과(Lookup)를 돌려준다. probes는 들여다본 칸 수.
        성공이면 키를 찾을 때까지, 실패면 빈 칸을 만날 때까지(그 칸 포함)다.
        가득 찬 테이블에서 실패하면 모든 칸(size개)을 본다."""
        check_key(key)
        found, index, probes = self._scan(key)
        value = self._slots[index].value if found else None
        return Lookup(found, value, probes, index)

    def put(self, key, value):
        """새 키면 True, 이미 있으면 값만 바꾸고 False.
        크기를 고정한 테이블이 가득 찼으면 새 키에서 TableFullError."""
        check_key(key)
        found, index, _ = self._scan(key)
        if found:
            self._slots[index].value = value
            return False
        if self._max_load is not None:
            while (self._count + 1) / self._size > self._max_load:
                self._grow()
        self._store(key, value)
        return True

    def slot(self, index):
        """index번 칸의 Entry, 비었으면 None. /table 화면용."""
        if not 0 <= index < self._size:
            raise IndexError("칸 번호 범위 밖: %d" % index)
        return self._slots[index]

    def _scan(self, key):
        """(찾았는가, 칸 번호, 들여다본 칸 수). 못 찾았으면 칸 번호는 멈춘 빈 칸,
        가득 찬 테이블이면 None."""
        home = horner(key, self._size)
        for step in range(self._size):
            index = (home + step) % self._size
            entry = self._slots[index]
            if entry is None:
                return False, index, step + 1
            if entry.key == key:
                return True, index, step + 1
        return False, None, self._size

    def _store(self, key, value):
        found, index, probes = self._scan(key)
        if index is None:
            raise TableFullError("테이블이 가득 찼다 (size=%d)" % self._size)
        self._slots[index] = Entry(key, value, horner(key, self._size), probes)
        self._count += 1

    def _grow(self):
        old = []
        for entry in self._slots:
            if entry is not None:
                old.append(entry)
        self._size = 2 * self._size + 1
        self._slots = [None] * self._size
        self._count = 0
        for entry in old:
            self._store(entry.key, entry.value)
