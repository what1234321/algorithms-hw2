"""적재율에 따른 탐색 비용 실험. 실행: make experiment

실험 A (개별 체이닝 단독): 칸 수 4093 고정, 적재율 0.25 ~ 4.
실험 B (두 방식 비교)     : 같은 키, 같은 칸 수(4093), 적재율 0.1 ~ 0.9.

탐색 비용을 이렇게 센다.
  개별 체이닝 : 키를 찾거나 체인 끝에 닿을 때까지 비교한 노드 수
                성공 = 체인에서 그 노드의 순서, 실패 = 체인 길이
  선형 탐지   : 키를 찾거나 빈 칸을 만날 때까지 들여다본 칸 수 (빈 칸 포함)
이론값: 체이닝 성공 1+a/2, 실패 a / 선형 탐지 성공 (1+1/(1-a))/2, 실패 (1+1/(1-a)^2)/2.

무작위 URL은 시드를 고정해 만들므로 실행할 때마다 같은 결과가 나온다.
결과: results.csv, results.svg (실험 A) / compare.csv, compare.svg (실험 B)
"""

import os
import random
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from base62 import ALPHABET
from hash_table import HashTable
from linear_table import LinearProbingTable

SIZE = 4093                      # 칸 수 (소수)
TRIALS_A = 5                     # 시드가 다른 시행 횟수. 시행마다 새 무작위 URL을 만들고 평균을 낸다.
TRIALS_B = 20                    # 선형 탐지의 실패 탐색은 적재율 0.9에서 시행마다 편차가 커서 더 많이 돈다.
SEEDS = [2026 + i for i in range(max(TRIALS_A, TRIALS_B))]
FAIL_QUERIES = 5000              # 실패 탐색에 쓰는, 넣지 않은 URL 개수
ALPHAS_A = [i / 4 for i in range(1, 17)]          # 0.25, 0.5, ..., 4.0
ALPHAS_B = [i / 10 for i in range(1, 10)]         # 0.1, 0.2, ..., 0.9


# ---------------------------------------------------------------- 이론값
def chain_success_theory(a):
    return 1 + a / 2


def chain_fail_theory(a):
    return a


def linear_success_theory(a):
    return (1 + 1 / (1 - a)) / 2


def linear_fail_theory(a):
    return (1 + 1 / (1 - a) ** 2) / 2


# ---------------------------------------------------------------- 실험 도우미
def random_urls(rng, count):
    """서로 다른 무작위 URL count개 (같은 시드면 같은 목록)."""
    urls = []
    while len(urls) < count:
        for _ in range(count - len(urls)):
            host = "".join(rng.choice(ALPHABET) for _ in range(rng.randint(5, 10)))
            path = "".join(rng.choice(ALPHABET) for _ in range(rng.randint(3, 12)))
            urls.append("https://" + host + ".com/" + path)
        urls.sort()
        unique = [urls[0]]
        for url in urls[1:]:
            if url != unique[-1]:
                unique.append(url)
        urls = unique
    rng.shuffle(urls)
    return urls


def average_cost(table, keys):
    total = 0
    for key in keys:
        total += table.find(key).probes
    return total / len(keys)


def measure(make_table, alphas, seed):
    """한 시행. 같은 테이블에 키를 순서대로 넣어 가며 각 적재율에서 성공·실패 탐색을 잰다.
    돌려주는 값: 적재율마다 (n, 성공 평균 비용, 실패 평균 비용)."""
    rng = random.Random(seed)
    n_max = round(max(alphas) * SIZE)
    pool = random_urls(rng, n_max + FAIL_QUERIES)
    keys, queries = pool[:n_max], pool[n_max:]     # queries는 끝까지 넣지 않는 URL
    table = make_table()
    inserted = 0
    rows = []
    for alpha in alphas:
        n = round(alpha * SIZE)
        while inserted < n:
            table.put(keys[inserted], inserted)
            inserted += 1
        rows.append((n, average_cost(table, keys[:n]), average_cost(table, queries)))
    return rows


def average_trials(make_table, alphas, trials):
    sums = [[0, 0.0, 0.0] for _ in alphas]
    for seed in SEEDS[:trials]:
        for i, (n, success, fail) in enumerate(measure(make_table, alphas, seed)):
            sums[i][0] = n
            sums[i][1] += success
            sums[i][2] += fail
    return [(n, s / trials, f / trials) for n, s, f in sums]


def new_chain():
    return HashTable(SIZE, max_load=None)


def new_linear():
    return LinearProbingTable(SIZE, max_load=None)


# ---------------------------------------------------------------- 파일 쓰기
def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(header) + "\n")
        for row in rows:
            f.write(",".join(cell if isinstance(cell, str) else
                             (str(cell) if isinstance(cell, int) else "%.4f" % cell)
                             for cell in row) + "\n")


def nice_ticks(low, high, count):
    step = (high - low) / count
    return [low + step * i for i in range(count + 1)]


def svg_chart(path, title, xlabel, ylabel, xs, series, xticks, yticks, ylog=False):
    """series: (이름, y 목록, 색, 실선이면 True/점선이면 False). 점선은 이론값, 실선+점은 실측값."""
    import math
    width, height = 940, 520
    left, right, top, bottom = 76, 250, 48, 62
    pw, ph = width - left - right, height - top - bottom
    x_low, x_high = xticks[0], xticks[-1]
    y_low, y_high = yticks[0], yticks[-1]

    def sx(x):
        return left + (x - x_low) / (x_high - x_low) * pw

    def sy(y):
        if ylog:
            frac = (math.log10(y) - math.log10(y_low)) / (math.log10(y_high) - math.log10(y_low))
        else:
            frac = (y - y_low) / (y_high - y_low)
        return top + ph - frac * ph

    out = []
    out.append('<?xml version="1.0" encoding="UTF-8"?>')
    out.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
               'font-family="\'Noto Sans KR\', \'Malgun Gothic\', \'Apple SD Gothic Neo\', sans-serif" font-size="13">' % (width, height, width, height))
    out.append('<rect width="%d" height="%d" fill="#ffffff"/>' % (width, height))
    out.append('<text x="%d" y="28" font-size="16" font-weight="bold">%s</text>' % (left, escape(title)))
    for y in yticks:
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="#dddddd"/>'
                   % (left, sy(y), left + pw, sy(y)))
        label = ("%g" % y)
        out.append('<text x="%d" y="%.1f" text-anchor="end" fill="#333333">%s</text>'
                   % (left - 8, sy(y) + 4, label))
    for x in xticks:
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#eeeeee"/>'
                   % (sx(x), top, sx(x), top + ph))
        out.append('<text x="%.1f" y="%d" text-anchor="middle" fill="#333333">%g</text>'
                   % (sx(x), top + ph + 20, x))
    out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#888888"/>'
               % (left, top, pw, ph))
    out.append('<text x="%.1f" y="%d" text-anchor="middle">%s</text>'
               % (left + pw / 2, height - 16, escape(xlabel)))
    out.append('<text transform="translate(18 %.1f) rotate(-90)" text-anchor="middle">%s</text>'
               % (top + ph / 2, escape(ylabel)))
    legend_y = top + 8
    for name, ys, color, measured in series:
        points = " ".join("%.1f,%.1f" % (sx(x), sy(y)) for x, y in zip(xs, ys))
        dash = "" if measured else ' stroke-dasharray="6 4"'
        out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2"%s/>'
                   % (points, color, dash))
        if measured:
            for x, y in zip(xs, ys):
                out.append('<circle cx="%.1f" cy="%.1f" r="3.5" fill="%s"/>' % (sx(x), sy(y), color))
        lx = left + pw + 18
        out.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="2"%s/>'
                   % (lx, legend_y, lx + 28, legend_y, color, dash))
        if measured:
            out.append('<circle cx="%d" cy="%d" r="3.5" fill="%s"/>' % (lx + 14, legend_y, color))
        out.append('<text x="%d" y="%d" fill="#222222">%s</text>' % (lx + 36, legend_y + 4, escape(name)))
        legend_y += 24
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


# ---------------------------------------------------------------- 실험 실행
def print_table(title, header, rows):
    print(title)
    print("  " + "  ".join("%12s" % h for h in header))
    for row in rows:
        print("  " + "  ".join("%12s" % (c if isinstance(c, str) else
                                        (str(c) if isinstance(c, int) else "%.4f" % c))
                               for c in row))
    print()


def experiment_a():
    measured = average_trials(new_chain, ALPHAS_A, TRIALS_A)
    rows = []
    for alpha, (n, success, fail) in zip(ALPHAS_A, measured):
        a = n / SIZE
        rows.append((alpha, n, success, chain_success_theory(a), fail, chain_fail_theory(a)))
    header = ("alpha", "n", "chain_success", "success_theory", "chain_fail", "fail_theory")
    write_csv(os.path.join(HERE, "results.csv"), header, rows)
    print_table("실험 A: 개별 체이닝, 칸 수 %d, %d회 시행 평균" % (SIZE, TRIALS_A), header, rows)
    xs = [r[0] for r in rows]
    series = [
        ("체이닝 성공 (실측)", [r[2] for r in rows], "#1f5fbf", True),
        ("체이닝 성공 (이론 1+α/2)", [r[3] for r in rows], "#1f5fbf", False),
        ("체이닝 실패 (실측)", [r[4] for r in rows], "#d2691e", True),
        ("체이닝 실패 (이론 α)", [r[5] for r in rows], "#d2691e", False),
    ]
    svg_chart(os.path.join(HERE, "results.svg"),
              "개별 체이닝 탐색 비용 (칸 수 %d, 평균 %d회)" % (SIZE, TRIALS_A),
              "적재율 α = n / %d" % SIZE, "비교한 노드 수 (평균)", xs, series,
              [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.5, 4], nice_ticks(0, 5, 5))


def experiment_b():
    chain = average_trials(new_chain, ALPHAS_B, TRIALS_B)
    linear = average_trials(new_linear, ALPHAS_B, TRIALS_B)
    rows = []
    for alpha, (n, cs, cf), (_, ls, lf) in zip(ALPHAS_B, chain, linear):
        a = n / SIZE
        rows.append((alpha, n, cs, chain_success_theory(a), cf, chain_fail_theory(a),
                     ls, linear_success_theory(a), lf, linear_fail_theory(a)))
    header = ("alpha", "n", "chain_success", "chain_success_theory", "chain_fail", "chain_fail_theory",
              "linear_success", "linear_success_theory", "linear_fail", "linear_fail_theory")
    write_csv(os.path.join(HERE, "compare.csv"), header, rows)
    short = ("alpha", "n", "ch_succ", "ch_succ_th", "ch_fail", "ch_fail_th",
             "lin_succ", "lin_succ_th", "lin_fail", "lin_fail_th")
    print_table("실험 B: 같은 키, 같은 칸 수 %d, %d회 시행 평균" % (SIZE, TRIALS_B), short, rows)
    xs = [r[0] for r in rows]
    series = [
        ("체이닝 성공 (실측)", [r[2] for r in rows], "#1f5fbf", True),
        ("체이닝 성공 (이론)", [r[3] for r in rows], "#1f5fbf", False),
        ("체이닝 실패 (실측)", [r[4] for r in rows], "#2a9d8f", True),
        ("체이닝 실패 (이론)", [r[5] for r in rows], "#2a9d8f", False),
        ("선형 탐지 성공 (실측)", [r[6] for r in rows], "#d2691e", True),
        ("선형 탐지 성공 (이론)", [r[7] for r in rows], "#d2691e", False),
        ("선형 탐지 실패 (실측)", [r[8] for r in rows], "#b3261e", True),
        ("선형 탐지 실패 (이론)", [r[9] for r in rows], "#b3261e", False),
    ]
    svg_chart(os.path.join(HERE, "compare.svg"),
              "체이닝 vs 선형 탐지 탐색 비용 (칸 수 %d, 평균 %d회, y축 로그)" % (SIZE, TRIALS_B),
              "적재율 α = n / %d" % SIZE, "비교한 노드 수 / 들여다본 칸 수 (평균)", xs, series,
              [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9], [0.1, 1, 10, 100], ylog=True)


def main():
    experiment_a()
    experiment_b()
    print("저장: results.csv, results.svg, compare.csv, compare.svg (experiments/)")


if __name__ == "__main__":
    main()
