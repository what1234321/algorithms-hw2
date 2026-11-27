import http.client
import os
import sys
import threading
import unittest
from urllib.parse import urlencode

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from server import make_server
from shortener import DEMO_URLS, MODES


class ServerTest(unittest.TestCase):
    def start(self, mode, size=16, resize=True):
        server = make_server("127.0.0.1", 0, mode, size, resize, quiet=True)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                                  daemon=True)
        thread.start()

        def cleanup():
            server.shutdown()
            server.server_close()
            thread.join(5)
        self.addCleanup(cleanup)
        return server

    def request(self, server, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.getheader("Location"), response.read().decode("utf-8")
        finally:
            conn.close()

    def post_url(self, server, url, headers=None):
        all_headers = [("Content-Type", "application/x-www-form-urlencoded")]
        if headers:
            all_headers.extend(headers)
        body = urlencode([("url", url)])
        return self.request(server, "POST", "/shorten", body, dict(all_headers))

    def test_form_page(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                status, _, text = self.request(self.start(mode), "GET", "/")
                self.assertEqual(status, 200)
                self.assertIn("<form", text)
                self.assertIn('name="url"', text)

    def test_shorten_then_redirect(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                server = self.start(mode)
                status, _, text = self.post_url(server, "https://example.com/a?b=1")
                self.assertEqual(status, 200)
                self.assertIn("http://127.0.0.1:%d/1" % server.server_address[1], text)
                status, location, _ = self.request(server, "GET", "/1")
                self.assertEqual(status, 302)
                self.assertEqual(location, "https://example.com/a?b=1")

    def test_same_url_gets_same_link(self):
        server = self.start("chain")
        _, _, first = self.post_url(server, "https://example.com/a")
        _, _, again = self.post_url(server, "https://example.com/a")
        self.assertIn("/1", first)
        self.assertIn("/1", again)
        self.assertNotIn("/2", again)

    def test_unknown_code_is_404(self):
        server = self.start("chain")
        for path in ("/zzz", "/1", "/favicon.ico", "/a/b", "/%00"):
            status, _, _ = self.request(server, "GET", path)
            self.assertEqual(status, 404, path)

    def test_invalid_url_is_400(self):
        server = self.start("chain")
        for bad in ("", "example.com", "ftp://example.com", "https://", "https://a b.com"):
            status, _, text = self.post_url(server, bad)
            self.assertEqual(status, 400, repr(bad))
            self.assertIn("<form", text)
        status, location, _ = self.request(server, "GET", "/1")
        self.assertEqual(status, 404)

    def test_missing_field_and_wrong_path(self):
        server = self.start("chain")
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        status, _, _ = self.request(server, "POST", "/shorten", "other=1", headers)
        self.assertEqual(status, 400)
        status, _, _ = self.request(server, "POST", "/elsewhere", "url=https://a.com", headers)
        self.assertEqual(status, 404)

    def test_oversized_body_is_413(self):
        server = self.start("chain")
        status, _, _ = self.request(server, "POST", "/shorten", "url=" + "a" * 9000,
                                    {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 413)

    def test_forwarded_headers_build_the_short_link(self):
        server = self.start("chain")
        _, _, text = self.post_url(server, "https://example.com", [
            ("X-Forwarded-Host", "abc-8000.app.github.dev"),
            ("X-Forwarded-Proto", "https"),
        ])
        self.assertIn("https://abc-8000.app.github.dev/1", text)

    def test_non_ascii_url_redirects_with_percent_encoding(self):
        server = self.start("chain")
        self.post_url(server, "https://ko.wikipedia.org/wiki/한글")
        status, location, _ = self.request(server, "GET", "/1")
        self.assertEqual(status, 302)
        self.assertEqual(location, "https://ko.wikipedia.org/wiki/%ED%95%9C%EA%B8%80")

    def test_html_is_escaped(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                server = self.start(mode)
                self.post_url(server, "https://a.com/<script>alert(1)</script>")
                for path in ("/table",):
                    _, _, text = self.request(server, "GET", path)
                    self.assertNotIn("<script>", text)
                    self.assertIn("&lt;script&gt;", text)

    def row(self, text, row_id):
        """id가 row_id인 행의 HTML. 행 안에 호너 계산 표가 중첩되어 있으므로 다음 행 시작까지 자른다."""
        start = text.index('<tr id="%s"' % row_id)
        end = text.find('<tr id="', start + 1)
        return text[start:] if end < 0 else text[start:end]

    def load_demo(self, mode):
        server = self.start(mode, size=8, resize=False)
        for url in DEMO_URLS:
            status, _, _ = self.post_url(server, url)
            self.assertEqual(status, 200)
        status, _, text = self.request(server, "GET", "/table")
        self.assertEqual(status, 200)
        return text

    def test_table_chaining_demo(self):
        text = self.load_demo("chain")
        bucket3 = self.row(text, "b3")
        self.assertIn("https://google.com", bucket3)
        self.assertIn("https://yonsei.ac.kr", bucket3)
        self.assertLess(bucket3.index("google.com"), bucket3.index("yonsei.ac.kr"))
        self.assertIn("NULL", bucket3)
        self.assertIn("호너 해시 계산", bucket3)
        self.assertIn("(31 × 0 + 104) mod 8", bucket3)     # 첫 글자 'h' = 104
        self.assertIn("https://naver.com", self.row(text, "b4"))
        self.assertIn("https://github.com", self.row(text, "b5"))
        self.assertNotIn("https://", self.row(text, "b0"))

    def test_table_linear_probing_demo(self):
        text = self.load_demo("linear")
        slot5 = self.row(text, "s5")
        self.assertIn("https://yonsei.ac.kr", slot5)
        self.assertIn("3→4→5", slot5)
        self.assertIn("3칸", slot5)
        self.assertIn("호너 해시 계산", slot5)
        slot6 = self.row(text, "s6")
        self.assertIn("https://github.com", slot6)
        self.assertIn("5→6", slot6)
        self.assertIn("2칸", slot6)
        self.assertIn("최초 해시 위치", text)
        self.assertIn("실제 저장 위치", text)
        self.assertIn("(빈 칸)", self.row(text, "s0"))

    def test_full_linear_table_is_507(self):
        server = self.start("linear", size=2, resize=False)
        self.assertEqual(self.post_url(server, "https://a.com")[0], 200)
        self.assertEqual(self.post_url(server, "https://b.com")[0], 200)
        self.assertEqual(self.post_url(server, "https://c.com")[0], 507)
        self.assertEqual(self.request(server, "GET", "/table")[0], 200)

    def test_table_page_works_when_empty(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                status, _, text = self.request(self.start(mode), "GET", "/table")
                self.assertEqual(status, 200)
                self.assertIn("적재율", text)


if __name__ == "__main__":
    unittest.main()
