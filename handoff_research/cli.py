"""命令行入口：build 生成文档，check 跑验收自检，report 输出统计。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .model import all_data, cjk_count
from .render import render_all
from .validate import validate_all


def _root(value: str) -> Path:
    return Path(value).resolve()


def cmd_build(args: argparse.Namespace) -> int:
    root = _root(args.root)
    count = 0
    for rel, content in sorted(render_all(root).items()):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        count += 1
        print(f"WROTE {rel}  {len(content)} chars")
    print(f"构建完成：{count} 个文件")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    root = _root(args.root)
    findings = validate_all(root)
    wanted = {item.strip().upper() for item in args.ac.split(",") if item.strip()}
    if wanted:
        findings = [item for item in findings if item.ac in wanted]
    for finding in findings:
        print(finding.line())
    failed = [item for item in findings if not item.ok]
    print()
    state = "PASS" if not failed else "FAIL"
    print(f"结果：{state}，检查项 {len(findings)}，失败 {len(failed)}")
    return 0 if not failed else 1


def cmd_report(args: argparse.Namespace) -> int:
    root = _root(args.root)
    data = all_data(root)
    memo = root / "docs" / "memo.md"
    payload = {
        "products": len(data["products"]["products"]),
        "categories": len(data["matrix"]["categories"]),
        "matrix_cells": len(data["matrix"]["cells"]),
        "prohibited": len(data["prohibited"]["items"]),
        "borrowings": len(data["borrowings"]["items"]),
        "sources": len(data["sources"]["sources"]),
        "dialogs": len(data["dialogs"]["dialogs"]),
        "memo_cjk": cjk_count(memo.read_text(encoding="utf-8")) if memo.exists() else 0,
        "findings": len(validate_all(root)),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="handoff_research", description="客服 AI 转人工研究包的构建与验收工具")
    parser.add_argument("--root", default=".", help="仓库根目录，默认当前目录")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("build", help="从 data/ 生成对照表、清单与来源 CSV")
    check = sub.add_parser("check", help="逐条自检，失败时以非零码退出")
    check.add_argument("--ac", default="", help="只跑指定验收项，多个用逗号分隔，如 AC1,AC4")
    sub.add_parser("report", help="输出统计 JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {"build": cmd_build, "check": cmd_check, "report": cmd_report}
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
