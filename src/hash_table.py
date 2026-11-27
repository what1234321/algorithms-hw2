"""개별 체이닝 해시 테이블. 칸(버킷)마다 연결 리스트를 둔다.

파이썬 내장 사전, 집합, 내장 해시 함수는 쓰지 않는다.
해시 위치는 horner.py의 호너 해시로 계산한다.
"""

from horner import horner
from table_base import Lookup, check_key, check_max_load, check_size


class Node:
    __slots__ = ("key", "value", "next")

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.next = None


class HashTable:
    def __init__(self, size=16, max_load=1.0):
        """size: 처음 버킷 수. max_load: 적재율이 이 값을 넘으려 하면 버킷을 2*size+1로
        늘린다. None이면 크기를 고정한다."""
        check_size(size)
        check_max_load(max_load)
        self._size = size
        self._max_load = max_load
        self._heads = [None] * size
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
        """탐색 결과(Lookup)를 돌려준다. probes는 비교한 노드 수.
        성공이면 체인에서 그 노드의 순서(1부터), 실패면 체인 길이다."""
        check_key(key)
        index = horner(key, self._size)
        node = self._heads[index]
        probes = 0
        while node is not None:
            probes += 1
            if node.key == key:
                return Lookup(True, node.value, probes, index)
            node = node.next
        return Lookup(False, None, probes, index)

    def put(self, key, value):
        """새 키면 체인 끝에 붙이고 True, 이미 있으면 값만 바꾸고 False."""
        check_key(key)
        node = self._find_node(key)
        if node is not None:
            node.value = value
            return False
        if self._max_load is not None:
            while (self._count + 1) / self._size > self._max_load:
                self._grow()
        self._append(Node(key, value))
        self._count += 1
        return True

    def chain(self, index):
        """index번 버킷의 노드를 앞에서부터 담은 리스트. /table 화면용."""
        if not 0 <= index < self._size:
            raise IndexError("버킷 번호 범위 밖: %d" % index)
        nodes = []
        node = self._heads[index]
        while node is not None:
            nodes.append(node)
            node = node.next
        return nodes

    def _find_node(self, key):
        node = self._heads[horner(key, self._size)]
        while node is not None:
            if node.key == key:
                return node
            node = node.next
        return None

    def _append(self, new):
        index = horner(new.key, self._size)
        node = self._heads[index]
        if node is None:
            self._heads[index] = new
            return
        while node.next is not None:
            node = node.next
        node.next = new

    def _grow(self):
        old = []
        for index in range(self._size):
            old.extend(self.chain(index))
        self._size = 2 * self._size + 1
        self._heads = [None] * self._size
        for node in old:
            self._append(Node(node.key, node.value))
