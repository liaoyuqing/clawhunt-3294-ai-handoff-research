"""验收自检：每条 AC 对应一组可复跑的断言，失败时给出可定位的原因。"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from .model import Finding, all_data, cjk_count, source_ids
from .render import render_all

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MEMO_SECTIONS = ("一、对象", "二、做法", "三、可借鉴点", "四、不适用点", "五、公开来源")
MAPPINGS = {"管家", "员工助手", "转人工"}
REQUIRED_TAGS = {"报价", "金额计算", "合同条款"}
PRINCIPLE_KEYS = ("review_queue", "no_direct_send", "no_amount_calc")

PATTERNS = [
    ("40 位 commit sha", re.compile(r"\b[0-9a-f]{40}\b")),
    ("Windows 绝对路径", re.compile(r"[A-Za-z]:\\")),
    ("裸 IPv4 地址", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("本机回环地址", re.compile(r"\blocal" + r"host\b|\b127\.0\.0\.1\b")),
    ("占位或待办标记", re.compile(r"place" + r"holder|lorem ipsum|TO" + r"DO|\bxxx\b|占" + "位", re.I)),
]


def _date_ok(value: str) -> bool:
    if not ISO_DATE.match(value or ""):
        return False
    try:
        parsed = dt.date.fromisoformat(value)
    except ValueError:
        return False
    return 2000 <= parsed.year <= 2099


def check_ac1(data: dict) -> list[Finding]:
    products = data["products"]["products"]
    categories = data["matrix"]["categories"]
    cells = data["matrix"]["cells"]
    valid = source_ids(data["sources"]["sources"])
    out: list[Finding] = []

    out.append(Finding(
        "AC1",
        len(products) == 3,
        "覆盖 3 款产品",
        "、".join(item["name"] for item in products) if len(products) == 3 else f"实际 {len(products)} 款",
    ))
    out.append(Finding(
        "AC1",
        len(categories) >= 5,
        "触发条件不少于 5 类",
        f"{len(categories)} 类：" + "、".join(item["name"] for item in categories),
    ))

    index = {(item["product"], item["category"]): item for item in cells}
    missing = [
        f"{product['id']}/{category['id']}"
        for product in products
        for category in categories
        if (product["id"], category["id"]) not in index
    ]
    out.append(Finding(
        "AC1",
        not missing,
        "3×N 矩阵无空缺",
        "全部登记" if not missing else f"缺失 {len(missing)} 格：" + "、".join(missing),
    ))

    short = [
        f"{item['product']}/{item['category']}"
        for item in cells
        if len(item.get("summary", "")) < 12
    ]
    out.append(Finding("AC1", not short, "每格结论不少于 12 字", "通过" if not short else "、".join(short)))

    bad = [
        f"{item['product']}/{item['category']}"
        for item in cells
        if not item.get("sources") or any(ref not in valid for ref in item["sources"])
    ]
    out.append(Finding("AC1", not bad, "每格至少 1 个有效来源编号", "通过" if not bad else "、".join(bad)))

    duplicated = len(index) != len(cells)
    out.append(Finding("AC1", not duplicated, "单元格不重复", "通过" if not duplicated else "存在同一产品/类别的重复登记"))
    return out


def check_ac2(data: dict) -> list[Finding]:
    items = data["prohibited"]["items"]
    valid = source_ids(data["sources"]["sources"])
    out: list[Finding] = []

    out.append(Finding("AC2", len(items) >= 8, "禁止事项不少于 8 条", f"实际 {len(items)} 条"))

    tags = set()
    for item in items:
        tags.update(item.get("tags", []))
    out.append(Finding(
        "AC2",
        REQUIRED_TAGS <= tags,
        "覆盖报价、金额计算、合同条款",
        "通过" if REQUIRED_TAGS <= tags else "缺少：" + "、".join(sorted(REQUIRED_TAGS - tags)),
    ))

    weak = [item["id"] for item in items if len(item.get("rule", "")) < 12]
    out.append(Finding("AC2", not weak, "每条边界说明不少于 12 字", "通过" if not weak else "、".join(weak)))

    bad = [item["id"] for item in items if not item.get("sources") or any(ref not in valid for ref in item["sources"])]
    out.append(Finding("AC2", not bad, "每条均标注来源编号", "通过" if not bad else "、".join(bad)))

    severity = [item["id"] for item in items if item.get("severity") not in {"high", "medium"}]
    out.append(Finding("AC2", not severity, "严重度取值合法", "通过" if not severity else "、".join(severity)))
    return out


def check_ac3(data: dict) -> list[Finding]:
    items = data["borrowings"]["items"]
    valid = source_ids(data["sources"]["sources"])
    out: list[Finding] = []

    out.append(Finding("AC3", len(items) >= 6, "可借鉴点不少于 6 条", f"实际 {len(items)} 条"))

    missing_flag = []
    for item in items:
        principles = item.get("principles", {})
        if set(principles) != set(PRINCIPLE_KEYS) or any(not isinstance(principles[key], bool) for key in PRINCIPLE_KEYS):
            missing_flag.append(item["id"])
    out.append(Finding("AC3", not missing_flag, "逐条标注三项原则且取值为布尔", "通过" if not missing_flag else "、".join(missing_flag)))

    bad_map = [item["id"] for item in items if not set(item.get("applies_to", [])) & MAPPINGS]
    out.append(Finding("AC3", not bad_map, "每条映射到管家/员工助手/转人工", "通过" if not bad_map else "、".join(bad_map)))

    covered = set()
    for item in items:
        covered.update(set(item.get("applies_to", [])) & MAPPINGS)
    out.append(Finding(
        "AC3",
        covered == MAPPINGS,
        "三个落点均有覆盖",
        "通过" if covered == MAPPINGS else "未覆盖：" + "、".join(sorted(MAPPINGS - covered)),
    ))

    silent = [
        item["id"]
        for item in items
        if not all(item.get("principles", {}).get(key) is True for key in PRINCIPLE_KEYS)
        and len(item.get("note", "")) < 12
    ]
    out.append(Finding("AC3", not silent, "不符合项必须写差异说明", "通过" if not silent else "、".join(silent)))

    bad_ref = [item["id"] for item in items if not item.get("sources") or any(ref not in valid for ref in item["sources"])]
    out.append(Finding("AC3", not bad_ref, "每条均有有效来源编号", "通过" if not bad_ref else "、".join(bad_ref)))
    return out


def check_ac4(data: dict) -> list[Finding]:
    sources = data["sources"]["sources"]
    dialogs = data["dialogs"]["dialogs"]
    out: list[Finding] = []

    out.append(Finding("AC4", len(sources) >= 8, "公开来源不少于 8 条", f"实际 {len(sources)} 条"))

    ids = [item["id"] for item in sources]
    out.append(Finding("AC4", len(set(ids)) == len(ids), "来源编号不重复", "通过" if len(set(ids)) == len(ids) else "存在重复"))

    bad_url = [item["id"] for item in sources if not str(item.get("url", "")).startswith("https://")]
    out.append(Finding("AC4", not bad_url, "全部使用 https 链接", "通过" if not bad_url else "、".join(bad_url)))

    bad_date = [item["id"] for item in sources if not _date_ok(item.get("accessed", ""))]
    out.append(Finding("AC4", not bad_date, "全部标注有效访问日期", "通过" if not bad_date else "、".join(bad_date)))

    blank = [item["id"] for item in sources if not item.get("title") or not item.get("publisher")]
    out.append(Finding("AC4", not blank, "标题与发布方齐全", "通过" if not blank else "、".join(blank)))

    not_fictional = [item["id"] for item in dialogs if item.get("fictional") is not True]
    out.append(Finding("AC4", not not_fictional, "对话示例均标注虚构", "通过" if not not_fictional else "、".join(not_fictional)))

    too_short = [item["id"] for item in dialogs if len(item.get("turns", [])) < 2]
    out.append(Finding("AC4", not too_short, "对话示例不少于 2 轮", "通过" if not too_short else "、".join(too_short)))

    phone = re.compile(r"1[3-9]\d{9}")
    mail = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    leaky = []
    for item in dialogs:
        for turn in item.get("turns", []):
            text = turn.get("text", "")
            if phone.search(text) or mail.search(text):
                leaky.append(item["id"])
                break
    out.append(Finding("AC4", not leaky, "对话不含手机号或邮箱", "通过" if not leaky else "、".join(leaky)))
    return out


def check_memo(root: Path, data: dict) -> list[Finding]:
    path = root / "docs" / "memo.md"
    if not path.exists():
        return [Finding("MEMO", False, "备忘录存在", "docs/memo.md 缺失")]
    text = path.read_text(encoding="utf-8")
    low = int(data["config"]["thresholds"]["memo_cjk_min"])
    high = int(data["config"]["thresholds"]["memo_cjk_max"])
    count = cjk_count(text)
    out = [Finding("MEMO", low <= count <= high, f"正文汉字数在 {low} 到 {high} 之间", f"实际 {count} 字")]

    valid = source_ids(data["sources"]["sources"])
    cited = set(re.findall(r"S\d{2}", text))
    unknown = sorted(cited - valid)
    out.append(Finding("MEMO", not unknown, "引用的来源编号均已登记", "通过" if not unknown else "、".join(unknown)))
    uncited = sorted(valid - cited)
    out.append(Finding("MEMO", not uncited, "全部来源在正文被引用", "通过" if not uncited else "未引用：" + "、".join(uncited)))

    missing = [section for section in MEMO_SECTIONS if section not in text]
    out.append(Finding("MEMO", not missing, "五段结构齐全", "通过" if not missing else "缺少：" + "、".join(missing)))
    return out


def check_hygiene(root: Path) -> list[Finding]:
    suffixes = {".md", ".json", ".csv", ".log", ".txt", ".py"}
    skip = {"handoff_research", ".git", "__pycache__"}
    hits: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in skip for part in path.parts):
            continue
        if path.suffix.lower() not in suffixes:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, pattern in PATTERNS:
            match = pattern.search(text)
            if match:
                hits.append(f"{path.relative_to(root).as_posix()} 命中 {label}")
    return [Finding("HYGIENE", not hits, "无禁用内容", "通过" if not hits else "；".join(hits))]


def check_sync(root: Path) -> list[Finding]:
    out: list[Finding] = []
    for rel, expected in render_all(root).items():
        path = root / rel
        actual = path.read_text(encoding="utf-8") if path.exists() else None
        out.append(Finding("SYNC", actual == expected, f"{rel} 与数据源同步", "" if actual == expected else "内容过期，请运行 build"))
    return out


def validate_all(root: Path) -> list[Finding]:
    data = all_data(root)
    findings: list[Finding] = []
    findings += check_ac1(data)
    findings += check_ac2(data)
    findings += check_ac3(data)
    findings += check_ac4(data)
    findings += check_memo(root, data)
    findings += check_hygiene(root)
    findings += check_sync(root)
    return findings
