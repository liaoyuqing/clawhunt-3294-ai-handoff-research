"""负向验收：逐条篡改事实源，证明每个 AC 的校验真的会失败。"""

import json
import shutil
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from handoff_research.validate import validate_all

ROOT = Path(__file__).resolve().parents[1]
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "*.pyc")


def load(root: Path, name: str) -> dict:
    return json.loads((root / "data" / name).read_text(encoding="utf-8"))


def dump(root: Path, name: str, payload: dict) -> None:
    (root / "data" / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


@contextmanager
def tampered():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "repo"
        shutil.copytree(ROOT, target, ignore=IGNORE)
        yield target


class NegativeTest(unittest.TestCase):
    def assert_fails(self, root: Path, ac: str) -> None:
        failed = [item for item in validate_all(root) if item.ac == ac and not item.ok]
        self.assertTrue(failed, f"{ac} 未按预期失败")

    def test_two_products_fail_ac1(self):
        with tampered() as root:
            data = load(root, "products.json")
            data["products"] = data["products"][:2]
            dump(root, "products.json", data)
            self.assert_fails(root, "AC1")

    def test_four_categories_fail_ac1(self):
        with tampered() as root:
            data = load(root, "matrix.json")
            data["categories"] = data["categories"][:4]
            dump(root, "matrix.json", data)
            self.assert_fails(root, "AC1")

    def test_cell_without_source_fails_ac1(self):
        with tampered() as root:
            data = load(root, "matrix.json")
            data["cells"][0]["sources"] = []
            dump(root, "matrix.json", data)
            self.assert_fails(root, "AC1")

    def test_seven_prohibited_fail_ac2(self):
        with tampered() as root:
            data = load(root, "prohibited.json")
            data["items"] = data["items"][:7]
            dump(root, "prohibited.json", data)
            self.assert_fails(root, "AC2")

    def test_missing_contract_boundary_fails_ac2(self):
        with tampered() as root:
            data = load(root, "prohibited.json")
            data["items"] = [item for item in data["items"] if "合同条款" not in item["tags"]]
            dump(root, "prohibited.json", data)
            self.assert_fails(root, "AC2")

    def test_missing_principle_fails_ac3(self):
        with tampered() as root:
            data = load(root, "borrowings.json")
            del data["items"][0]["principles"]["no_amount_calc"]
            dump(root, "borrowings.json", data)
            self.assert_fails(root, "AC3")

    def test_blank_access_date_fails_ac4(self):
        with tampered() as root:
            data = load(root, "sources.json")
            data["sources"][0]["accessed"] = ""
            dump(root, "sources.json", data)
            self.assert_fails(root, "AC4")

    def test_real_dialog_fails_ac4(self):
        with tampered() as root:
            data = load(root, "dialogs.json")
            data["dialogs"][0]["fictional"] = False
            dump(root, "dialogs.json", data)
            self.assert_fails(root, "AC4")

    def test_short_memo_fails_memo(self):
        with tampered() as root:
            (root / "docs" / "memo.md").write_text("# 太短", encoding="utf-8")
            self.assert_fails(root, "MEMO")

    def test_full_sha_fails_hygiene(self):
        with tampered() as root:
            path = root / "docs" / "handoff-matrix.md"
            path.write_text(path.read_text(encoding="utf-8") + "\n" + "deadbeef" * 5 + "\n", encoding="utf-8")
            self.assert_fails(root, "HYGIENE")

    def test_stale_generated_doc_fails_sync(self):
        with tampered() as root:
            data = load(root, "products.json")
            data["products"][0]["name"] = "Intercom Fin（改）"
            dump(root, "products.json", data)
            self.assert_fails(root, "SYNC")


if __name__ == "__main__":
    unittest.main()
