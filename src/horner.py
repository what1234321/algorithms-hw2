"""호너 방식 문자열 해시.

h = 0 에서 시작해 글자마다 h = (31 * h + ord(글자)) % size 를 계산한다.
매 단계에서 나머지를 취해도 마지막 값은 전체 다항식을 size로 나눈 나머지와 같다.
"""

BASE = 31


def horner(key, size):
    """key가 놓일 칸 번호(0 이상 size 미만)를 돌려준다."""
    h = 0
    for ch in key:
        h = (BASE * h + ord(ch)) % size
    return h


def horner_trace(key, size):
    """글자마다 (글자, 글자 코드, 이전 h, 새 h) 튜플을 모은 리스트. /table 화면용."""
    steps = []
    h = 0
    for ch in key:
        new = (BASE * h + ord(ch)) % size
        steps.append((ch, ord(ch), h, new))
        h = new
    return steps
