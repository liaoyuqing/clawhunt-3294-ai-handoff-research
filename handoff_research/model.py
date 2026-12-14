"""研究包的数据模型、路径约定与通用工具。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DATA_DIR = "data"
DOCS_DIR = "docs"
MEMO_NAME = "memo.md"


@dataclass(frozen=True)
class Finding:
    """一条自检结果。ac 为对应的验收项或检查名。"""

    ac: str
    ok: bool
    title: str
    detail: str = ""

    def line(self) -> str:
        state = "PASS" if self.ok else "FAIL"
        text = f"[{self.ac}] {state} {self.title}"
        return text if not self.detail else f"{text} :: {self.detail}"


def read_json(root: Path, name: str) -> dict:
    path = root / DATA_DIR / name
    return json.loads(path.read_text(encoding="utf-8"))


def all_data(root: Path) -> dict:
    names = ("config", "sources", "products", "matrix", "prohibited", "borrowings", "dialogs")
    return {name: read_json(root, f"{name}.json") for name in names}


def cjk_count(text: str) -> int:
    """统计中日韩统一表意文字个数，作为字数的判定口径。"""
    return sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")


def source_ids(sources: list[dict]) -> set[str]:
    return {str(item["id"]) for item in sources}
