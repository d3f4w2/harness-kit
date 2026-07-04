#!/usr/bin/env python3
# pdf2md.py — 文字版 PDF（微信公众号导出、技术文章等）确定性转 Markdown。
# 哲学：确定性的活交给脚本，LLM 只读转出的纯文本（省 token、可重复、零试错）。
# 用法与坑见同目录 SKILL.md。依赖：PyMuPDF（import fitz）。
import argparse
import datetime
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("缺依赖 PyMuPDF：<python> -m pip install PyMuPDF")

# Windows 控制台默认 GBK，中文输出会炸——强制 utf-8。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 行尾是这些标点 → 段落在此收束；否则和下一行是同一段（PDF 每行都是硬断行）。
END_PUNCT = tuple("。！？；：.!?;:)）』」》\"”…")

# 章节标题样式行：独立成段、不参与拼接，并转成 markdown 标题层级。
# 「一、xxx」→ ##；「3.1 xxx」→ ###；「4.1.1 xxx」→ ####；「作者：xxx」独立成段不加层级。
HEADING_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^[一二三四五六七八九十百]+、"), "## "),
    (re.compile(r"^\d+\.\d+\.\d+\s+\S"), "#### "),
    (re.compile(r"^\d+\.\d+\s+\S"), "### "),
    (re.compile(r"^(作者|来源)[：:]"), ""),
]


def heading_prefix(line: str) -> str | None:
    """是标题样式行则返回 markdown 前缀（可为空串），否则 None。"""
    for pat, prefix in HEADING_PATTERNS:
        if pat.match(line):
            return prefix
    return None


def is_cjk(ch: str) -> bool:
    return "一" <= ch <= "鿿"


def collect_noise_lines(page_texts: list[str]) -> set[str]:
    """跨页重复出现的短行 = 页眉/页脚/水印，全局删。
    判据：长度≤30 且出现页数 ≥ max(2, 40% 总页数)。纯页码行（1-3 位数字）也算噪音。"""
    seen_on_pages: dict[str, set[int]] = defaultdict(set)
    for i, text in enumerate(page_texts):
        for raw in text.splitlines():
            s = raw.strip()
            if s and len(s) <= 30:
                seen_on_pages[s].add(i)
    threshold = max(2, int(len(page_texts) * 0.4))
    noise = {line for line, pages in seen_on_pages.items() if len(pages) >= threshold}
    return noise


def merge_lines_to_paras(text: str, noise: set[str]) -> list[str]:
    """一页文本 → 段落列表：去噪音行、标题行独立成段（带 md 层级）、按行尾标点把硬断行拼回自然段。"""
    paras: list[str] = []
    buf = ""
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s in noise or re.fullmatch(r"\d{1,3}", s):
            if buf:
                paras.append(buf)
                buf = ""
            continue
        prefix = heading_prefix(s)
        if prefix is not None:
            # 标题样式行：先收束上一段，自己独立成段，不与下一行拼接。
            if buf:
                paras.append(buf)
                buf = ""
            paras.append(prefix + s)
            continue
        if not buf:
            buf = s
        elif buf.endswith(END_PUNCT):
            paras.append(buf)
            buf = s
        else:
            # 中文接中文直接拼；含英文时补空格。
            joiner = "" if (is_cjk(buf[-1]) and is_cjk(s[0])) else " "
            buf += joiner + s
    if buf:
        paras.append(buf)
    return paras


def convert(pdf_path: Path, out_path: Path | None, force: bool) -> tuple[bool, str]:
    """转一个 PDF。坏文件（损坏/加密/非法）不抛栈——返回 (False, 跳过行)，让批量循环继续下一个。
    自愈原则（文3 §5.4）：确定性脚本对坏输入要优雅降级，一个烂文件不该拖垮整批。"""
    try:
        return _convert_inner(pdf_path, out_path, force)
    except Exception as e:  # noqa: BLE001 —— 兜底就是要吞一切转换期异常，只降级不中断批量
        return False, f"✗ {pdf_path.name}：损坏或加密，跳过（{type(e).__name__}）"


def _convert_inner(pdf_path: Path, out_path: Path | None, force: bool) -> tuple[bool, str]:
    doc = fitz.open(pdf_path)
    if doc.needs_pass or doc.is_encrypted:
        # 加密 PDF：fitz.open 不抛，但读不出文字。诚实报跳过，不硬转出乱码。
        return False, f"✗ {pdf_path.name}：损坏或加密，跳过（加密未解锁）"
    page_texts = [page.get_text("text") for page in doc]
    total_chars = sum(len(t.strip()) for t in page_texts)
    if total_chars < 20 * len(doc):
        # 每页平均不足 20 字 → 多半是扫描版（图片型），提不出文字层。诚实报错不硬转。
        return False, f"✗ {pdf_path.name}：疑似扫描版（{len(doc)} 页仅提出 {total_chars} 字），本脚本不做 OCR——这种只能让 AI 直接读 PDF"

    noise = collect_noise_lines(page_texts)
    # 标题 = 第一页第一个非噪音行（公众号 PDF 惯例）；取不到就用文件名。
    title = next(
        (s.strip() for s in page_texts[0].splitlines() if s.strip() and s.strip() not in noise),
        pdf_path.stem,
    )
    body_parts: list[str] = []
    img_pages = 0
    for i, page in enumerate(doc):
        paras = merge_lines_to_paras(page_texts[i], noise)
        if i == 0 and paras and paras[0] == title:
            paras = paras[1:]  # 标题已提为 H1，正文里不重复
        body_parts.extend(paras)
        n_img = len(page.get_images(full=True))
        if n_img > 0:
            img_pages += 1
            body_parts.append(f"> 📷 原文第 {i + 1} 页有 {n_img} 张图（要看图：Read 原 PDF 该页）")

    out = out_path or pdf_path.with_suffix(".md")
    if out.exists() and not force:
        return False, f"✗ {pdf_path.name}：{out.name} 已存在（怕覆盖你手动改过的内容），要重转加 --force"

    body = "\n\n".join(body_parts)
    md = (
        f"---\n"
        f"source: {pdf_path.name}\n"
        f"pages: {len(doc)}\n"
        f"chars: {len(body)}\n"
        f"converted: {datetime.date.today().isoformat()} by pdf2md\n"
        f"---\n\n"
        f"# {title}\n\n"
        f"{body}\n"
    )
    out.write_text(md, encoding="utf-8")
    return True, f"✓ {pdf_path.name} → {out.name}（{len(doc)} 页，{len(body)} 字，{img_pages} 页含图）"


def main() -> None:
    ap = argparse.ArgumentParser(description="文字版 PDF 转 Markdown（页眉去重 + 断行合并 + 图片占位）")
    ap.add_argument("paths", nargs="+", help="PDF 文件或目录（目录则批量转其中所有 .pdf）")
    ap.add_argument("-o", "--out", help="输出文件路径（仅单文件时有效；默认同目录同名 .md）")
    ap.add_argument("--force", action="store_true", help="输出已存在时覆盖")
    args = ap.parse_args()

    targets: list[Path] = []
    for p in map(Path, args.paths):
        if p.is_dir():
            targets.extend(sorted(p.glob("*.pdf")))
        elif p.suffix.lower() == ".pdf":
            targets.append(p)
        else:
            print(f"✗ 跳过（不是 PDF）：{p}")
    if not targets:
        sys.exit("没有可转的 PDF")

    out = Path(args.out) if (args.out and len(targets) == 1) else None
    ok = 0
    for pdf in targets:
        success, msg = convert(pdf, out, args.force)
        print(msg)
        ok += success
    print(f"—— 完成 {ok}/{len(targets)}")


if __name__ == "__main__":
    main()
