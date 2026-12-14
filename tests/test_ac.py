"""正向验收：仓库当前状态必须全部通过，并锁定关键数量。"""

import unittest
from pathlib import Path

from handoff_research.model import all_data, cjk_count
from handoff_research.validate import validate_all

ROOT = Path(__file__).resolve().parents[1]


class AcceptanceTest(unittest.TestCase):
    def test_all_findings_pass(self):
        failed = [item.line() for item in validate_all(ROOT) if not item.ok]
        self.assertEqual(failed, [], "\n".join(failed))

    def test_matrix_shape(self):
        data = all_data(ROOT)
        products = data["products"]["products"]
        categories = data["matrix"]["categories"]
        cells = data["matrix"]["cells"]
        self.assertEqual(len(products), 3)
        self.assertGreaterEqual(len(categories), 5)
        self.assertEqual(len(cells), len(products) * len(categories))

    def test_prohibited_contains_hard_boundaries(self):
        items = all_data(ROOT)["prohibited"]["items"]
        self.assertGreaterEqual(len(items), 8)
        tags = {tag for item in items for tag in item["tags"]}
        self.assertTrue({"报价", "金额计算", "合同条款"} <= tags)

    def test_borrowings_map_to_every_target(self):
        items = all_data(ROOT)["borrowings"]["items"]
        self.assertGreaterEqual(len(items), 6)
        covered = {target for item in items for target in item["applies_to"]}
        self.assertEqual(covered, {"管家", "员工助手", "转人工"})

    def test_sources_have_access_dates(self):
        sources = all_data(ROOT)["sources"]["sources"]
        self.assertGreaterEqual(len(sources), 8)
        for item in sources:
            self.assertRegex(item["accessed"], r"^\d{4}-\d{2}-\d{2}$")

    def test_memo_within_word_budget(self):
        text = (ROOT / "docs" / "memo.md").read_text(encoding="utf-8")
        self.assertGreaterEqual(cjk_count(text), 3000)
        self.assertLessEqual(cjk_count(text), 5000)

    def test_build_is_deterministic(self):
        from handoff_research.render import render_all

        first = render_all(ROOT)
        second = render_all(ROOT)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
