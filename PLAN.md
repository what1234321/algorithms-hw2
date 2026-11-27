# 구현 계획

SPEC.md를 읽고 세운 계획이다. 구현은 이 계획대로, **테스트를 먼저** 쓴다.

## 지킬 것

- `src/`에서 사전·집합·내장 `hash()`를 쓰지 않는다. URL→코드 저장은 직접 만든 해시 테이블로 한다.
- 코드는 URL의 해시값이 아니라 **순번을 Base62로 인코딩**해서 만든다 (해시로 만들면 다른 URL이 같은 코드를 받을 수 있다).
- 테스트가 실패하면 테스트의 기대값이 아니라 코드를 고친다. 원인은 실패 출력으로 확인한다.
- 단계마다 develop에서 `feature/<이슈번호>-<이름>` 브랜치를 따고, 끝나면 커밋·머지·push한다.

## 파일

| 파일 | 하는 일 |
|------|---------|
| `src/base62.py` | `encode`, `decode` |
| `src/horner.py` | 호너 해시, 글자별 계산 과정 |
| `src/table_base.py` | `Lookup`, 크기·키 검사 |
| `src/hash_table.py` | 개별 체이닝 `HashTable` |
| `src/linear_table.py` | 선형 탐지 `LinearProbingTable`, `TableFullError` |
| `src/shortener.py` | URL 검사, `Shortener(mode)` |
| `src/server.py` | `http.server` 웹 서비스, `/table` |
| `experiments/probe_experiment.py` | 적재율 실험, CSV·SVG |

## 순서

1. **base62** — `tests/test_base62.py`를 먼저 쓰고 실패를 본 뒤 `src/base62.py`. `encode(0) == "0"` 확인.
2. **명세** — SPEC.md 초안을 읽고 ✏️ 항목을 직접 정한다. (커밋은 내가 고친 뒤에)
3. **계획** — 이 파일. 명세와 어긋난 곳(사전 사용, 해시로 코드 만들기, 테스트를 마지막에 쓰기)을 찾아 고친다.
4. **테스트 먼저** — SPEC.md 6절을 `tests/test_hash_table.py`, `tests/test_shortener.py`(와 선형 탐지, 웹, 규칙 테스트)로 옮긴다. 읽고 빠진 사례를 더한 뒤 `make test`가 **실패**하는 것을 확인한다.
   그다음 `horner.py` → `hash_table.py` → `linear_table.py` → `shortener.py` 순서로 구현해 통과시킨다.
5. **규칙** — `.github/copilot-instructions.md`를 직접 쓰고, `grep -n "dict\|set(\|hash(" src/*.py`와 `tests/test_rules.py`로 위반을 검사한다.
6. **실험** — `make experiment`. 체이닝 단독(4093칸, α 0.25~4)과 두 방식 비교(α 0.1~0.9)를 CSV·SVG로 만들고 이론값과 비교한다.
7. **웹** — `src/server.py`와 `make serve`. 휴대폰으로 짧은 링크를 열어 보고, 끝나면 서버를 끄고 포트를 Private으로 돌린다.
8. **선형 탐지·비교** — 같은 인터페이스로 `/table`까지 확인하고, 보고서는 내가 쓴다.

## 위험

- 선형 탐지 실패 탐색은 적재율 0.9 근처에서 시행마다 편차가 크다. 시행을 여러 번 돌려 평균을 낸다.
- Codespaces에서 짧은 링크가 `localhost`로 찍히면 `X-Forwarded-Host`를 읽지 못한 것이다.
- 가득 찬 선형 탐지에서 없는 키를 찾을 때 무한 반복하지 않도록 칸 수만큼만 본다.
