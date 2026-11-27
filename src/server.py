"""표준 라이브러리 http.server 로 만든 URL 단축 웹 서비스.

  GET  /          URL 입력 폼
  POST /shorten   폼의 url 값을 줄여서 짧은 링크를 보여 준다
  GET  /<코드>    원래 URL로 302 리다이렉트 (없는 코드는 404)
  GET  /table     현재 해시 테이블 (체이닝: 연결 리스트, 선형 탐지: 칸별 탐지 경로) + 호너 해시 계산

실행: python3 src/server.py --port 8000 --mode chain|linear   (make serve MODE=linear)
"""

import argparse
import html
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote_plus

from base62 import ALPHABET
from horner import BASE, horner_trace
from linear_table import TableFullError
from shortener import DEMO_URLS, MODES, Shortener

MAX_BODY = 8192

CSS = """
:root { color-scheme: light dark; --fg: #1d2330; --bg: #ffffff; --muted: #5d6676;
  --line: #d5d9e0; --accent: #1456b8; --panel: #f3f5f8; }
@media (prefers-color-scheme: dark) {
  :root { --fg: #e6e9ef; --bg: #14171d; --muted: #9aa3b2; --line: #343a46;
    --accent: #7db0ff; --panel: #1d222b; } }
* { box-sizing: border-box; }
body { margin: 0; padding: 1rem; background: var(--bg); color: var(--fg);
  font: 16px/1.55 system-ui, -apple-system, "Segoe UI", "Noto Sans KR", sans-serif; }
main { max-width: 64rem; margin: 0 auto; }
h1 { font-size: 1.4rem; margin: 0 0 .25rem; }
h2 { font-size: 1.1rem; margin: 1.5rem 0 .5rem; }
a { color: var(--accent); }
.muted { color: var(--muted); }
form { display: flex; gap: .5rem; flex-wrap: wrap; margin: 1rem 0; }
input[type=text] { flex: 1 1 16rem; min-width: 0; padding: .6rem .7rem; font: inherit;
  color: inherit; background: var(--bg); border: 1px solid var(--line); border-radius: 4px; }
button { padding: .6rem 1rem; font: inherit; color: #fff; background: var(--accent);
  border: 0; border-radius: 4px; cursor: pointer; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.error { padding: .6rem .8rem; border: 1px solid #b3261e; border-radius: 4px; color: #b3261e; }
@media (prefers-color-scheme: dark) { .error { color: #ff9c94; border-color: #ff9c94; } }
.result { padding: .8rem; background: var(--panel); border-radius: 4px; word-break: break-all; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid var(--line); padding: .35rem .5rem; text-align: left; vertical-align: top; }
th { background: var(--panel); font-weight: 600; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.mono, code { font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; font-size: .9em; }
.url { word-break: break-all; }
.node { display: inline-block; vertical-align: top; max-width: 22rem; margin: .1rem 0;
  padding: .4rem .5rem; border: 1px solid var(--accent); border-radius: 4px; }
.arrow, .nil { display: inline-block; margin: 0 .3rem; vertical-align: top; padding-top: .4rem; }
.nil { color: var(--muted); }
details { margin-top: .3rem; }
summary { cursor: pointer; color: var(--accent); }
.trace td, .trace th { font-size: .85em; padding: .15rem .4rem; }
dl.stats { display: flex; flex-wrap: wrap; gap: .25rem 1.5rem; margin: .5rem 0 1rem; }
dl.stats div { display: flex; gap: .4rem; }
dl.stats dt { color: var(--muted); }
dl.stats dd { margin: 0; font-weight: 600; }
"""


def page(title, body):
    return ("<!doctype html>\n<html lang=\"ko\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>" + html.escape(title) + "</title><style>" + CSS + "</style></head>"
            "<body><main>" + body + "</main></body></html>\n").encode("utf-8")


def esc(text):
    return html.escape(str(text), quote=True)


def mode_label(mode):
    if mode == "chain":
        return "개별 체이닝"
    return "선형 탐지"


def nav(mode):
    return ("<p class=\"muted\">저장 방식: <b>" + mode_label(mode) + "</b> · "
            "<a href=\"/\">URL 줄이기</a> · <a href=\"/table\">해시 테이블 보기</a></p>")


def form_html(value=""):
    return ("<form method=\"post\" action=\"/shorten\">"
            "<input type=\"text\" name=\"url\" value=\"" + esc(value) + "\" "
            "placeholder=\"https://example.com/긴/주소\" aria-label=\"줄일 URL\" "
            "autocomplete=\"off\" autofocus required>"
            "<button type=\"submit\">줄이기</button></form>")


def form_value(body, name):
    """application/x-www-form-urlencoded 본문에서 name의 값을 꺼낸다. 없으면 None.
    파이썬 내장 사전을 만들지 않으려고 직접 자른다."""
    text = body.decode("utf-8", errors="replace")
    for part in text.split("&"):
        pair = part.split("=", 1)
        if unquote_plus(pair[0]) == name:
            return unquote_plus(pair[1]) if len(pair) == 2 else ""
    return None


def first_value(header):
    if header is None:
        return None
    value = header.split(",")[0].strip()
    return value or None


def trace_html(key, size):
    """호너 해시를 글자별로 계산한 과정을 접었다 펼 수 있는 표로 만든다."""
    rows = []
    last = 0
    for ch, code, before, after in horner_trace(key, size):
        raw = BASE * before + code
        rows.append("<tr><td>" + esc(ch) + "</td><td class=\"num\">%d</td>"
                    "<td class=\"num\">%d</td>"
                    "<td class=\"mono\">(%d × %d + %d) mod %d = %d mod %d</td>"
                    "<td class=\"num\">%d</td></tr>"
                    % (code, before, BASE, before, code, size, raw, size, after))
        last = after
    return ("<details><summary>호너 해시 계산 (칸 번호 %d)</summary>"
            "<div class=\"scroll\"><table class=\"trace\"><tr><th>글자</th><th class=\"num\">코드</th>"
            "<th class=\"num\">이전 h</th><th>계산</th><th class=\"num\">새 h</th></tr>%s</table></div>"
            "<p class=\"muted\">h는 0에서 시작하고, 마지막 h가 칸 번호이다.</p></details>"
            % (last, "".join(rows)))


def stats_html(table, mode):
    return ("<dl class=\"stats\"><div><dt>저장 방식</dt><dd>%s</dd></div>"
            "<div><dt>칸 수</dt><dd>%d</dd></div>"
            "<div><dt>저장된 URL</dt><dd>%d</dd></div>"
            "<div><dt>적재율</dt><dd>%.3f</dd></div></dl>"
            % (mode_label(mode), table.size, len(table), table.load_factor))


def chain_table_html(table, base):
    rows = []
    for index in range(table.size):
        nodes = table.chain(index)
        cells = []
        for node in nodes:
            link = base + "/" + node.value
            cells.append("<div class=\"node\"><div class=\"url mono\">%s</div>"
                         "<div>코드 <b class=\"mono\">%s</b> · <a href=\"%s\">%s</a></div>%s</div>"
                         % (esc(node.key), esc(node.value), esc(link), esc(link),
                            trace_html(node.key, table.size)))
        chain = "<span class=\"arrow\">→</span>".join(cells)
        if cells:
            chain += "<span class=\"arrow\">→</span>"
        chain += "<span class=\"nil mono\">NULL</span>"
        rows.append("<tr id=\"b%d\"><th class=\"num\">%d</th><td class=\"num\">%d</td><td>%s</td></tr>"
                    % (index, index, len(nodes), chain))
    return ("<div class=\"scroll\"><table><tr><th class=\"num\">버킷</th><th class=\"num\">체인 길이</th>"
            "<th>연결 리스트 (앞 → 뒤)</th></tr>%s</table></div>" % "".join(rows))


def linear_table_html(table, base):
    rows = []
    for index in range(table.size):
        entry = table.slot(index)
        if entry is None:
            rows.append("<tr id=\"s%d\"><th class=\"num\">%d</th>"
                        "<td colspan=\"5\" class=\"muted\">(빈 칸)</td></tr>" % (index, index))
            continue
        path = "→".join(str((entry.home + step) % table.size) for step in range(entry.probes))
        link = base + "/" + entry.value
        rows.append("<tr id=\"s%d\"><th class=\"num\">%d</th>"
                    "<td><div class=\"url mono\">%s</div>"
                    "<div>코드 <b class=\"mono\">%s</b> · <a href=\"%s\">%s</a></div></td>"
                    "<td class=\"num\">%d</td><td class=\"num\">%d</td>"
                    "<td>%d칸 <span class=\"mono\">(%s)</span></td><td>%s</td></tr>"
                    % (index, index, esc(entry.key), esc(entry.value), esc(link), esc(link),
                       entry.home, index, entry.probes, path, trace_html(entry.key, table.size)))
    return ("<div class=\"scroll\"><table><tr><th class=\"num\">칸</th><th>URL · 코드</th>"
            "<th class=\"num\">최초 해시 위치</th><th class=\"num\">실제 저장 위치</th>"
            "<th>탐지한 칸 수 (경로)</th><th>호너 해시 계산</th></tr>%s</table></div>"
            "<p class=\"muted\">탐지한 칸 수는 URL을 넣을 때 들여다본 칸의 수이고, 마지막 칸이 "
            "비어 있어서 저장된 칸이다. 끝 칸 다음은 0번 칸이다.</p>" % "".join(rows))


class Handler(BaseHTTPRequestHandler):
    server_version = "HW2Shortener/1.0"

    def log_message(self, fmt, *args):
        if not self.server.quiet:
            super().log_message(fmt, *args)

    # ---- 응답 도우미 ----
    def send_page(self, status, body, location=None):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if location is not None:
            self.send_header("Location", location)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def error_page(self, status, message, value=""):
        body = page("오류", "<h1>URL 단축기</h1>" + nav(self.server.shortener.mode)
                    + "<p class=\"error\" role=\"alert\">" + esc(message) + "</p>" + form_html(value))
        self.send_page(status, body)

    def base_url(self):
        """짧은 링크의 앞부분. Codespaces 같은 프록시 뒤에서는 X-Forwarded-* 헤더를 따른다."""
        forwarded_host = first_value(self.headers.get("X-Forwarded-Host"))
        host = forwarded_host or self.headers.get("Host") or "localhost"
        proto = first_value(self.headers.get("X-Forwarded-Proto"))
        if proto not in ("http", "https"):
            proto = "https" if forwarded_host else "http"
        return proto + "://" + host

    # ---- 요청 처리 ----
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        shortener = self.server.shortener
        if path == "/":
            body = page("URL 단축기", "<h1>URL 단축기</h1>" + nav(shortener.mode) + form_html())
            self.send_page(200, body)
        elif path == "/table":
            self.send_table()
        else:
            self.redirect(path[1:])

    def redirect(self, code):
        valid = code != "" and all(ch in ALPHABET for ch in code)
        url = None
        if valid:
            with self.server.lock:
                url = self.server.shortener.expand(code)
        if url is None:
            self.error_page(404, "없는 코드이다: " + code[:40])
            return
        # 한글처럼 ASCII가 아닌 글자는 퍼센트 인코딩한다. 이미 있는 %XX는 건드리지 않는다.
        location = quote(url, safe="%:/?#[]@!$&'()*+,;=-._~")
        self.send_page(302, b"", location=location)

    def send_table(self):
        shortener = self.server.shortener
        base = self.base_url()
        with self.server.lock:
            table = shortener.by_url
            if shortener.mode == "chain":
                inner = chain_table_html(table, base)
            else:
                inner = linear_table_html(table, base)
            head = stats_html(table, shortener.mode)
        body = page("해시 테이블", "<h1>해시 테이블 (URL → 코드)</h1>" + nav(shortener.mode)
                    + head + inner)
        self.send_page(200, body)

    def do_POST(self):
        shortener = self.server.shortener
        if self.path.split("?", 1)[0] != "/shorten":
            self.error_page(404, "없는 주소이다")
            return
        length_text = self.headers.get("Content-Length")
        if length_text is None or not length_text.isdigit():
            self.close_connection = True
            self.error_page(400, "요청 본문의 길이를 알 수 없다")
            return
        length = int(length_text)
        if length > MAX_BODY:
            self.close_connection = True
            self.error_page(413, "요청이 너무 크다 (최대 %d바이트)" % MAX_BODY)
            return
        url = form_value(self.rfile.read(length), "url")
        if url is None:
            self.error_page(400, "url 값이 없다")
            return
        try:
            with self.server.lock:
                code = shortener.shorten(url)
        except ValueError as error:
            self.error_page(400, str(error), url)
            return
        except TableFullError as error:
            self.error_page(507, str(error), url)
            return
        link = self.base_url() + "/" + code
        body = page("짧은 링크", "<h1>URL 단축기</h1>" + nav(shortener.mode)
                    + "<div class=\"result\"><p>짧은 링크</p><p><a class=\"mono\" href=\"" + esc(link)
                    + "\">" + esc(link) + "</a></p><p class=\"muted\">원래 주소</p><p class=\"mono\">"
                    + esc(url.strip()) + "</p></div><h2>다른 URL 줄이기</h2>" + form_html())
        self.send_page(200, body)


def make_server(host="127.0.0.1", port=0, mode="chain", size=16, resize=True, quiet=False):
    """서버 객체를 만든다 (아직 serve_forever는 하지 않는다). port=0이면 빈 포트를 고른다."""
    server = ThreadingHTTPServer((host, port), Handler)
    server.shortener = Shortener(mode, size, resize)
    server.lock = threading.Lock()
    server.quiet = quiet
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description="URL 단축 웹 서비스")
    parser.add_argument("--host", default="0.0.0.0", help="기본 0.0.0.0 (Codespaces 포트 포워딩용)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--mode", choices=MODES, default="chain",
                        help="chain: 개별 체이닝, linear: 선형 탐지")
    parser.add_argument("--size", type=int, default=16, help="처음 칸 수")
    parser.add_argument("--no-resize", action="store_true", help="칸 수를 늘리지 않는다")
    parser.add_argument("--demo", action="store_true",
                        help="크기 8, 크기 고정으로 시작하고 충돌 시연용 URL 4개를 미리 넣는다")
    args = parser.parse_args(argv)

    size, resize = args.size, not args.no_resize
    if args.demo:
        size, resize = 8, False
    server = make_server(args.host, args.port, args.mode, size, resize)
    if args.demo:
        for url in DEMO_URLS:
            server.shortener.shorten(url)
    print("저장 방식: %s, 칸 수: %d, 크기 %s" % (mode_label(args.mode), size,
                                           "고정" if not resize else "자동 확장"))
    print("http://localhost:%d  (끝내려면 Ctrl+C)" % server.server_address[1])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n서버를 끈다")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
