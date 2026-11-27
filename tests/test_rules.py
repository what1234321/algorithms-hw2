r"""src/ 가 SPEC.md 3절의 금지 규칙을 지키는지 검사한다: 사전(dict), 집합(set), 내장 해시 함수 금지.
공식 안내문의 확인 명령  grep -n "dict\|set(\|hash(" src/*.py  와 같은 글자 검사에 더해,
문법 트리로 리터럴과 이름도 본다."""
import ast
import glob
import os
import re
import unittest

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
FORBIDDEN_NAMES = ("dict", "set", "frozenset", "hash", "defaultdict", "OrderedDict", "Counter")
GREP = re.compile(r"dict|set\(|hash\(")


def source_files():
    files = sorted(glob.glob(os.path.join(SRC, "*.py")))
    return files


class SourceRulesTest(unittest.TestCase):
    def test_there_are_source_files(self):
        self.assertGreater(len(source_files()), 0)

    def test_grep_finds_nothing(self):
        for path in source_files():
            with open(path, encoding="utf-8") as f:
                for number, line in enumerate(f, 1):
                    self.assertIsNone(GREP.search(line),
                                      "%s:%d: %s" % (os.path.basename(path), number, line.strip()))

    def test_no_dict_or_set_in_syntax_tree(self):
        for path in source_files():
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read(), path)
            for node in ast.walk(tree):
                where = "%s:%s" % (os.path.basename(path), getattr(node, "lineno", "?"))
                self.assertNotIsInstance(node, (ast.Dict, ast.DictComp, ast.Set, ast.SetComp), where)
                if isinstance(node, ast.Name):
                    self.assertNotIn(node.id, FORBIDDEN_NAMES, where)
                if isinstance(node, ast.ImportFrom) or isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name, FORBIDDEN_NAMES, where)


if __name__ == "__main__":
    unittest.main()
