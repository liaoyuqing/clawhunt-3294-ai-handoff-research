"""把 data/ 下的事实源渲染为可读文档；build 与 check 共用同一套渲染函数。"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from .model import all_data

STATUS_LABEL = {
    "supported": "支持",
    "configurable": "可配置",
    "partial": "部分",
    "not_public": "未公开",
}

SEVERITY_LABEL = {"high": "高", "medium": "中"}


def _refs(refs: list[str]) -> str:
    return "、".join(refs)


def _yes(flag: bool) -> str:
    return "符合" if flag else "不符合"


def render_matrix(data: dict) -> str:
    products = data["products"]["products"]
    categories = data["matrix"]["categories"]
    cells = {(item["product"], item["category"]): item for item in data["matrix"]["cells"]}
    counts = {key: 0 for key in STATUS_LABEL}
    for item in data["matrix"]["cells"]:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    lines = [
        "# 转人工触发规则对照表",
        "",
        "> 本文件由 `python -m handoff_research build` 从 `data/matrix.json` 生成，请勿手改。",
        "> 图例：支持＝官方文档给出明确机制；可配置＝需在流程或参数中自行编排；部分＝只有间接机制；未公开＝官方文档未给出该条件。",
        "> 单元格末尾的 S 编号对应 `docs/sources.csv`，括号内为该格结论的出处。",
        "",
        "| 触发条件 | " + " | ".join(item["name"] for item in products) + " |",
        "| --- | " + " | ".join("---" for _ in products) + " |",
    ]
    for category in categories:
        row = [f"{category['id']} {category['name']}"]
        for product in products:
            item = cells.get((product["id"], category["id"]))
            if item is None:
                row.append("未登记")
                continue
            summary = item["summary"]
            row.append(f"{summary}（{_refs(item['sources'])}）")
        lines.append("| " + " | ".join(row) + " |")
    lines += [
        "",
        "## 覆盖度",
        "",
        f"- 产品：{len(products)} 款（" + "、".join(item["name"] for item in products) + "）",
        f"- 触发条件：{len(categories)} 类",
        f"- 单元格：{len(data['matrix']['cells'])} 格，均带来源编号",
        f"- 官方明确支持 {counts['supported']} 格；可配置 {counts['configurable']} 格；部分 {counts['partial']} 格；未公开 {counts['not_public']} 格",
        "",
        "## 读法",
        "",
        "1. 先看“支持”格，这些是产品文档里可以逐条核对的行为。",
        "2. “未公开”不等于产品没有能力，只表示公开文档没有给出该触发条件，落地前需向厂商确认。",
        "3. 跨产品比较时以类别为行，不要用单款产品的完整度替代需求判断。",
        "",
    ]
    return "\n".join(lines)


def render_prohibited(data: dict) -> str:
    items = data["prohibited"]["items"]
    lines = [
        "# AI 禁止事项清单",
        "",
        "> 本文件由 `python -m handoff_research build` 从 `data/prohibited.json` 生成，请勿手改。",
        "> 适用对象：会员端管家、员工侧 AI 助手、转人工前的自动应答。三条硬边界：报价、金额计算、合同条款。",
        "",
        "| 编号 | 禁止事项 | 边界说明 | 依据 | 严重度 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in items:
        lines.append(
            f"| {item['id']} | {item['topic']} | {item['rule']} | {_refs(item['sources'])} | {SEVERITY_LABEL.get(item['severity'], item['severity'])} |"
        )
    high = sum(1 for item in items if item["severity"] == "high")
    lines += [
        "",
        f"共 {len(items)} 条，其中高风险 {high} 条。清单只约束 AI 的输出，不替代人工审批链。",
        "",
    ]
    return "\n".join(lines)


def render_borrowings(data: dict) -> str:
    items = data["borrowings"]["items"]
    keys = ("review_queue", "no_direct_send", "no_amount_calc")
    full = sum(1 for item in items if all(item.get("principles", {}).get(key) is True for key in keys))
    lines = [
        "# 可借鉴点与三原则核对",
        "",
        "> 本文件由 `python -m handoff_research build` 从 `data/borrowings.json` 生成，请勿手改。",
        "> 三原则：AI 输出进复核队列、不直接对外发送、不计算金额。",
        "",
        "| 编号 | 可借鉴做法 | 映射 | 复核队列 | 不直接发送 | 不计算金额 | 说明 | 来源 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in items:
        p = item["principles"]
        lines.append(
            f"| {item['id']} | {item['title']} | {_refs(item['applies_to'])} | {_yes(p.get('review_queue') is True)} | {_yes(p.get('no_direct_send') is True)} | {_yes(p.get('no_amount_calc') is True)} | {item['note']} | {_refs(item['sources'])} |"
        )
    lines += [
        "",
        f"共 {len(items)} 条，其中 {full} 条三项全部符合，其余条目标注了差异与改造方式。",
        "",
    ]
    return "\n".join(lines)


def render_sources_csv(data: dict) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["编号", "标题", "发布方", "链接", "访问日期", "类型"])
    for item in data["sources"]["sources"]:
        writer.writerow([item["id"], item["title"], item["publisher"], item["url"], item["accessed"], item["kind"]])
    return buffer.getvalue()


def render_all(root: Path) -> dict[str, str]:
    data = all_data(root)
    return {
        "docs/handoff-matrix.md": render_matrix(data),
        "docs/prohibited-list.md": render_prohibited(data),
        "docs/borrowings.md": render_borrowings(data),
        "docs/sources.csv": render_sources_csv(data),
    }
