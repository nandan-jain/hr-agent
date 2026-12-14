"""Structure-aware document chunking for RAG, with sentence-level citation units.

    doc = parse_document(Path("leave_policy.md"))           # common blocks + canonical text
    chunks = chunk_parsed(doc, doc_id="leave_policy")        # or chunk_document(path, doc_id)
    prompt, id_map = build_context(chunks)                   # units tagged [c0.s1], ...
    highlights = get_highlights(answer, id_map)              # cited units with exact offsets

Every offset (block, chunk, unit) points into `ParsedDoc.text`, so
`doc.text[u["char_start"]:u["char_end"]] == u["text"]` always holds. For Markdown/TXT that
text is the file itself (newlines normalized, as `Path.read_text` does); for PDF, DOCX and
HTML it is the extracted text, blocks separated by a blank line.
"""

from __future__ import annotations

import io
import math
import re
import statistics
import warnings
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

BBox = tuple[float, float, float, float]

FORMATS = {
    ".md": "md",
    ".markdown": "md",
    ".txt": "txt",
    ".text": "txt",
    ".pdf": "pdf",
    ".docx": "docx",
    ".html": "html",
    ".htm": "html",
}


# --- Data model ---
@dataclass
class Block:
    type: str  # heading | paragraph | list_item | table | code
    text: str  # == doc text[char_start:char_end]
    char_start: int
    char_end: int
    level: int = 0  # heading level (1 = top); 0 for other blocks
    page: int | None = None
    bbox: BBox | None = None
    # Tables: (start, end) of each row; the first `header_rows` rows are the header
    rows: list[tuple[int, int]] = field(default_factory=list)
    header_rows: int = 0
    # PDF: (start, end, page, bbox) of each source line, to place units on the page
    lines: list[tuple[int, int, int, BBox]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "level": self.level,
            "text": self.text,
            "page": self.page,
            "char_start": self.char_start,
            "char_end": self.char_end,
        }


@dataclass
class ParsedDoc:
    text: str
    blocks: list[Block]
    title: str | None = None


# --- Tokens and sentences ---
@lru_cache(maxsize=1)
def _encoding():
    try:
        import tiktoken

        return tiktoken.get_encoding("cl100k_base")
    except Exception:  # not installed or encoding files unavailable offline
        return None


def count_tokens(text: str) -> int:
    enc = _encoding()
    if enc is None:
        return math.ceil(len(text) / 4)
    return len(enc.encode(text, disallowed_special=()))


@lru_cache(maxsize=1)
def _segmenter():
    with warnings.catch_warnings():  # pysbd ships regexes with invalid escapes
        warnings.simplefilter("ignore", SyntaxWarning)
        import pysbd

    return pysbd.Segmenter(language="en", clean=False)


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def sentence_spans(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Sentences of text[start:end] as exact (start, end) offsets, whitespace trimmed."""
    segment = text[start:end]
    if not segment.strip():
        return []
    spans, cursor = [], 0
    for sent in _segmenter().segment(segment):
        sent = sent.strip()
        if not sent:
            continue
        i = segment.find(sent, cursor)
        if i == -1:  # segmenter altered the text: fall back to one unit
            return [_trim(text, start, end)]
        spans.append((start + i, start + i + len(sent)))
        cursor = i + len(sent)
    return spans or [_trim(text, start, end)]


# --- Parsing: shared builder for extracted formats ---
class _TextBuilder:
    """Builds the canonical text of an extracted document, block by block."""

    def __init__(self) -> None:
        self.parts: list[str] = []
        self.pos = 0
        self.blocks: list[Block] = []

    def _append(self, text: str) -> int:
        if self.parts:
            self.parts.append("\n\n")
            self.pos += 2
        start = self.pos
        self.parts.append(text)
        self.pos += len(text)
        return start

    def add(self, type_: str, text: str, level: int = 0) -> None:
        text = text.strip()
        if text:
            start = self._append(text)
            self.blocks.append(Block(type_, text, start, start + len(text), level))

    def add_lines(
        self, type_: str, lines: list[tuple[str, int, BBox]], level: int = 0
    ) -> None:
        """PDF block made of (text, page, bbox) lines, soft-wrapped lines joined by spaces."""
        text = " ".join(t for t, _, _ in lines)
        start = self._append(text)
        line_map, pos = [], start
        for t, page, bbox in lines:
            line_map.append((pos, pos + len(t), page, bbox))
            pos += len(t) + 1
        self.blocks.append(
            Block(
                type_,
                text,
                start,
                start + len(text),
                level,
                page=lines[0][1],
                bbox=_union([b for _, _, b in lines]),
                lines=line_map,
            )
        )

    def add_table(self, rows: list[str], header_rows: int) -> None:
        rows = [r for r in rows if r.strip()]
        if not rows:
            return
        text = "\n".join(rows)
        start = self._append(text)
        spans, pos = [], start
        for r in rows:
            spans.append((pos, pos + len(r)))
            pos += len(r) + 1
        self.blocks.append(
            Block(
                "table",
                text,
                start,
                start + len(text),
                rows=spans,
                header_rows=min(header_rows, len(rows)),
            )
        )

    def build(self, title: str | None) -> ParsedDoc:
        return ParsedDoc("".join(self.parts), self.blocks, title)


def _union(boxes: list[BBox]) -> BBox | None:
    if not boxes:
        return None
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _norm(text: str) -> str:
    return " ".join(text.split())


# --- Parsing: Markdown / plain text ---
_ATX = re.compile(r"^[ \t]{0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_SETEXT = re.compile(r"^[ \t]{0,3}(=+|-+)[ \t]*$")
_FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
_LIST = re.compile(r"^[ \t]*(?:[-*+•]|\d+[.)])[ \t]+")
_TABLE = re.compile(r"^[ \t]*\|")
_TABLE_SEP = re.compile(r"^[ \t]*\|?(?:[ \t]*:?-{2,}:?[ \t]*\|)+(?:[ \t]*:?-{2,}:?[ \t]*)?$")
_HR = re.compile(r"^[ \t]{0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_NUMBERED = re.compile(r"^[ \t]*(\d+(?:\.\d+)*)\.?[ \t]+(\S.*)$")


def _plain_heading(line: str) -> int:
    """Level of a numbered ("4.1 Title") or short ALL-CAPS heading line, else 0."""
    s = line.strip()
    words = s.split()
    if not words or len(words) > 10 or s[-1] in ".,;:!?":
        return 0
    m = _NUMBERED.match(s)
    if m and m.group(2)[0].isupper():
        return m.group(1).count(".") + 1
    letters = [c for c in s if c.isalpha()]
    if len(letters) >= 3 and all(c.isupper() for c in letters):
        return 1
    return 0


def parse_markdown(text: str) -> ParsedDoc:
    """Markdown or plain text. Headings: #, setext, numbered "4.1 Title", short ALL-CAPS lines."""
    lines: list[tuple[int, int]] = []  # (start, end) of each line, without the newline
    pos = 0
    for raw in text.splitlines(keepends=True):
        content = raw.rstrip("\r\n")
        lines.append((pos, pos + len(content)))
        pos += len(raw)

    def line(i: int) -> str:
        return text[lines[i][0] : lines[i][1]]

    def blank(i: int) -> bool:
        return i < 0 or i >= len(lines) or not line(i).strip()

    blocks: list[Block] = []
    title = None

    def add(type_: str, start: int, end: int, level: int = 0, **extra) -> None:
        start, end = _trim(text, start, end)
        if start < end:
            blocks.append(Block(type_, text[start:end], start, end, level, **extra))

    i, n = 0, len(lines)
    # YAML front matter: skipped, but its title is used as a fallback document title
    if n and line(0).strip() == "---":
        for j in range(1, n):
            if line(j).strip() in ("---", "..."):
                for k in range(1, j):
                    m = re.match(r"^title:\s*(.+)$", line(k))
                    if m:
                        title = m.group(1).strip().strip("\"'")
                i = j + 1
                break

    def starts_block(j: int) -> bool:
        t = line(j)
        return bool(
            _ATX.match(t) or _FENCE.match(t) or _TABLE.match(t) or _LIST.match(t) or _HR.match(t)
        )

    while i < n:
        t = line(i)
        s, e = lines[i]
        if not t.strip():
            i += 1
            continue

        if m := _FENCE.match(t):  # fenced code, kept whole with its fences
            fence = m.group(1)
            j = i + 1
            while j < n and not line(j).strip().startswith(fence):
                j += 1
            end = lines[min(j, n - 1)][1]
            add("code", s, end)
            i = j + 1
            continue

        if m := _ATX.match(t):
            add("heading", s + m.start(2), s + m.end(2), level=len(m.group(1)))
            i += 1
            continue

        if i + 1 < n and _SETEXT.match(line(i + 1)) and not starts_block(i):
            add("heading", s, e, level=1 if "=" in line(i + 1) else 2)
            i += 2
            continue

        if _HR.match(t):
            i += 1
            continue

        if _TABLE.match(t):
            j = i
            rows = []
            while j < n and _TABLE.match(line(j)):
                rows.append(_trim(text, *lines[j]))
                j += 1
            header = 2 if len(rows) > 1 and _TABLE_SEP.match(text[rows[1][0] : rows[1][1]]) else 0
            add("table", rows[0][0], rows[-1][1], rows=rows, header_rows=header)
            i = j
            continue

        level = _plain_heading(t) if blank(i - 1) else 0
        if level and not (i + 1 < n and _LIST.match(line(i + 1))):
            add("heading", s, e, level=level)
            i += 1
            continue

        if m := _LIST.match(t):  # item text without its marker, plus wrapped lines
            j = i + 1
            while j < n and not blank(j) and not starts_block(j):
                j += 1
            add("list_item", s + m.end(), lines[j - 1][1])
            i = j
            continue

        j = i + 1  # paragraph: until a blank line or another construct
        while j < n and not blank(j) and not starts_block(j):
            if j + 1 < n and _SETEXT.match(line(j + 1)):
                break
            j += 1
        add("paragraph", s, lines[j - 1][1])
        i = j

    h1 = [b for b in blocks if b.type == "heading" and b.level == 1]
    if len(h1) == 1:
        title = _clean_title(h1[0].text)
    return ParsedDoc(text, blocks, title)


# --- Parsing: PDF ---
_BULLET = re.compile(r"^(?:[•●▪◦‣\-–*]|\d+[.)])\s")


def parse_pdf(data: bytes) -> ParsedDoc:
    """PDF via PyMuPDF. Headings: larger than the body font, or short bold lines."""
    import pymupdf

    pdf = pymupdf.open(stream=data, filetype="pdf")
    pdf_blocks = []  # per text block: list of (text, page, bbox, size, bold)
    for pno, page in enumerate(pdf, start=1):
        for b in page.get_text("dict", sort=True)["blocks"]:
            if b.get("type") != 0:
                continue
            block_lines = []
            for ln in b["lines"]:
                spans = [sp for sp in ln["spans"] if sp["text"].strip()]
                if not spans:
                    continue
                t = _norm("".join(sp["text"] for sp in ln["spans"]))
                size = max(sp["size"] for sp in spans)
                bold = all(sp["flags"] & 16 or "bold" in sp["font"].lower() for sp in spans)
                block_lines.append((t, pno, tuple(ln["bbox"]), round(size, 1), bold))
            if block_lines:
                pdf_blocks.append(block_lines)

    sizes = [s for blk in pdf_blocks for t, _, _, s, _ in blk for _ in range(len(t))]
    body = statistics.median(sizes) if sizes else 0

    def is_heading(ln) -> bool:
        t, _, _, size, bold = ln
        return len(t.split()) <= 15 and (size >= body * 1.15 or (bold and size >= body))

    heading_sizes = sorted(
        {ln[3] for blk in pdf_blocks for ln in blk if is_heading(ln)}, reverse=True
    )
    level_of = {s: i + 1 for i, s in enumerate(heading_sizes)}

    out = _TextBuilder()

    def add_body(lines: list) -> None:
        """Body lines become paragraphs, split into list items where a bullet starts."""
        item: list = []
        for ln in lines:
            if _BULLET.match(ln[0]) and item:
                out.add_lines("list_item" if _BULLET.match(item[0][0]) else "paragraph", item)
                item = []
            item.append(ln)
        if item:
            out.add_lines("list_item" if _BULLET.match(item[0][0]) else "paragraph", item)

    for blk in pdf_blocks:
        runs: list[list] = []  # consecutive lines of the same kind (heading or body)
        for ln in blk:
            if runs and is_heading(ln) == is_heading(runs[-1][-1]):
                runs[-1].append(ln)
            else:
                runs.append([ln])
        for run in runs:
            simple = [(t, p, bb) for t, p, bb, _, _ in run]
            if is_heading(run[0]):
                out.add_lines("heading", simple, level=level_of[run[0][3]])
            else:
                add_body(simple)

    title = (pdf.metadata or {}).get("title") or None
    headings = [b for b in out.blocks if b.type == "heading" and b.level == 1]
    if not title and headings:
        title = headings[0].text
    return out.build(title)


# --- Parsing: DOCX ---
def parse_docx(data: bytes) -> ParsedDoc:
    """DOCX via python-docx. Headings from "Heading N" / "Title" styles."""
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = docx.Document(io.BytesIO(data))
    out = _TextBuilder()
    title = document.core_properties.title or None
    for el in document.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            p = Paragraph(el, document)
            style = p.style.name if p.style is not None else ""
            if m := re.match(r"Heading (\d)", style or ""):
                out.add("heading", p.text, level=int(m.group(1)))
            elif style == "Title":
                out.add("heading", p.text, level=1)
                title = title or p.text.strip()
            elif (style or "").startswith("List") or (
                p._p.pPr is not None and p._p.pPr.numPr is not None
            ):
                out.add("list_item", p.text)
            else:
                out.add("paragraph", p.text)
        elif tag == "tbl":
            rows = []
            for r in Table(el, document).rows:
                cells, seen = [], set()
                for c in r.cells:  # merged cells repeat; keep each once
                    if id(c._tc) not in seen:
                        seen.add(id(c._tc))
                        cells.append(_norm(c.text))
                rows.append(" | ".join(cells))
            out.add_table(rows, header_rows=1)
    return out.build(title)


# --- Parsing: HTML ---
_INLINE = {"a", "abbr", "b", "br", "code", "em", "i", "small", "span", "strong", "sub", "sup", "u"}
_SKIP = {"script", "style", "head", "noscript", "template", "svg"}


def parse_html(data: bytes | str) -> ParsedDoc:
    """HTML via BeautifulSoup: h1-h6, p, li, table, pre (other containers are walked)."""
    from bs4 import BeautifulSoup, NavigableString, Tag
    from bs4.element import PreformattedString  # comments, doctype, CDATA, ...

    soup = BeautifulSoup(data, "html.parser")
    out = _TextBuilder()
    title = soup.title.get_text(strip=True) if soup.title else None

    def own_text(tag: Tag) -> str:  # list item text without nested lists/tables
        parts = []
        for child in tag.children:
            if isinstance(child, PreformattedString):
                continue
            if isinstance(child, Tag):
                if child.name not in ("ul", "ol", "table"):
                    parts.append(child.get_text(" "))
            elif isinstance(child, NavigableString):
                parts.append(str(child))
        return _norm(" ".join(parts))

    def walk(node: Tag) -> None:
        loose: list[str] = []  # inline text directly inside a container

        def flush() -> None:
            out.add("paragraph", _norm(" ".join(loose)))
            loose.clear()

        for child in node.children:
            if isinstance(child, PreformattedString):
                continue
            if isinstance(child, NavigableString):
                loose.append(str(child))
                continue
            if not isinstance(child, Tag) or child.name in _SKIP:
                continue
            if child.name in _INLINE:
                loose.append(child.get_text(" "))
                continue
            flush()
            name = child.name
            if re.fullmatch(r"h[1-6]", name):
                out.add("heading", _norm(child.get_text(" ")), level=int(name[1]))
            elif name == "p":
                out.add("paragraph", _norm(child.get_text(" ")))
            elif name == "li":
                out.add("list_item", own_text(child))
                for sub in child.find_all(["ul", "ol"], recursive=False):
                    walk(sub)
            elif name == "pre":
                out.add("code", child.get_text().strip("\n"))
            elif name == "table":
                trs = child.find_all("tr")
                rows = [
                    " | ".join(_norm(c.get_text(" ")) for c in tr.find_all(["th", "td"]))
                    for tr in trs
                ]
                header = 1 if trs and trs[0].find("th") else 0
                out.add_table(rows, header_rows=header)
            else:
                walk(child)
        flush()

    walk(soup.body or soup)
    if not title:
        h1 = [b for b in out.blocks if b.type == "heading" and b.level == 1]
        title = h1[0].text if h1 else None
    return out.build(title)


def parse_document(source: str | Path | bytes, fmt: str | None = None) -> ParsedDoc:
    """Parse a file path, raw bytes (pass `fmt`) or a Markdown/text string into blocks.

    `fmt` is one of md, txt, pdf, docx, html; for paths it is taken from the extension
    (files without one, like README, are read as Markdown).
    """
    if isinstance(source, Path):
        fmt = fmt or FORMATS.get(source.suffix.lower(), "md" if not source.suffix else "txt")
        if fmt in ("md", "txt"):
            return parse_markdown(source.read_text(encoding="utf-8", errors="replace"))
        source = source.read_bytes()
    fmt = fmt or "md"
    if isinstance(source, str):
        if fmt == "html":
            return parse_html(source)
        return parse_markdown(source)
    if fmt in ("md", "txt"):
        text = source.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        return parse_markdown(text)
    parsers = {"pdf": parse_pdf, "docx": parse_docx, "html": parse_html}
    if fmt not in parsers:
        raise ValueError(f"Unsupported format: {fmt}")
    return parsers[fmt](source)


# --- Section tree ---
def _clean_title(text: str) -> str:
    return _norm(re.sub(r"[*_`]+", "", text))


@dataclass
class _Section:
    heading: Block | None
    level: int
    title: str
    blocks: list[Block] = field(default_factory=list)
    children: list[_Section] = field(default_factory=list)


def _build_tree(blocks: list[Block]) -> _Section:
    root = _Section(None, 0, "")
    stack = [root]
    for b in blocks:
        if b.type == "heading":
            while stack[-1].level >= b.level:
                stack.pop()
            section = _Section(b, b.level, _clean_title(b.text))
            stack[-1].children.append(section)
            stack.append(section)
        else:
            stack[-1].blocks.append(b)
    return root


# --- Chunking ---
@dataclass
class _Group:
    crumbs: list[str]
    blocks: list[Block]


@dataclass
class _Item:
    """A contiguous piece of one block that goes into a chunk as a whole."""

    block: Block
    start: int
    end: int
    mode: str  # how it becomes citation units: sentences | whole | rows | none
    prefix: list[tuple[int, int]] = field(default_factory=list)  # repeated table header rows


_UNIT_MODE = {
    "paragraph": "sentences",
    "list_item": "whole",
    "table": "rows",
    "code": "whole",
    "heading": "none",
}


class _Chunker:
    def __init__(
        self,
        doc: ParsedDoc,
        doc_id: str,
        title: str | None,
        max_tokens: int,
        min_tokens: int,
        overlap: bool,
    ):
        self.doc, self.text = doc, doc.text
        self.doc_id = doc_id
        self.title = _clean_title(title or doc.title or doc_id)
        self.max_tokens, self.min_tokens, self.overlap = max_tokens, min_tokens, overlap

    # Groups: one per section, small siblings merged
    def breadcrumb(self, crumbs: list[str]) -> str:
        return " > ".join([self.title, *crumbs])

    def group_tokens(self, g: _Group) -> int:
        body = self.text[g.blocks[0].char_start : g.blocks[-1].char_end]
        return count_tokens(f"{self.breadcrumb(g.crumbs)}\n\n{body}")

    def groups(self, section: _Section, crumbs: list[str]) -> list[_Group]:
        if section.heading is not None and section.title != self.title:
            crumbs = [*crumbs, section.title]
        out: list[_Group] = []
        run: list[_Group] = []  # consecutive groups that may merge

        def flush() -> None:
            acc: _Group | None = None
            for g in run:
                if acc is None:
                    acc = g
                    continue
                merged = _Group(crumbs, acc.blocks + g.blocks)
                if self.group_tokens(acc) < self.min_tokens and (
                    self.group_tokens(merged) <= self.max_tokens
                ):
                    acc = merged
                else:
                    out.append(acc)
                    acc = g
            if acc is not None:
                out.append(acc)
            run.clear()

        if section.blocks:
            head = [section.heading] if section.heading is not None else []
            run.append(_Group(crumbs, head + section.blocks))
        for child in section.children:
            if child.children:
                flush()
                out.extend(self.groups(child, crumbs))
            elif child.blocks:
                title = [child.title] if child.title != self.title else []
                run.append(_Group([*crumbs, *title], [child.heading, *child.blocks]))
        flush()
        return out

    # Items: blocks, split further only when one block alone is too big
    def items(self, block: Block, budget: int) -> list[_Item]:
        mode = _UNIT_MODE[block.type]
        if count_tokens(block.text) <= budget:
            return [_Item(block, block.char_start, block.char_end, mode)]
        if block.type == "table" and block.rows:
            return self.table_items(block, budget)
        if block.type == "code":
            lines = [
                (block.char_start + m.start(), block.char_start + m.end())
                for m in re.finditer(r"[^\n]*\n?", block.text)
                if m.group().strip()
            ]
            return [_Item(block, s, e, "whole") for s, e in self.pack_spans(lines, budget)]
        spans = sentence_spans(self.text, block.char_start, block.char_end)
        pieces = []
        for s, e in spans:
            if count_tokens(self.text[s:e]) <= budget:
                pieces.append((s, e))
            else:  # a single sentence over budget: last resort, split between words
                words = [(s + m.start(), s + m.end()) for m in re.finditer(r"\S+", self.text[s:e])]
                pieces.extend(self.pack_spans(words, budget))
        return [_Item(block, s, e, "whole") for s, e in pieces]

    def pack_spans(self, spans: list[tuple[int, int]], budget: int) -> list[tuple[int, int]]:
        """Greedily join consecutive spans into ranges of at most `budget` tokens."""
        out: list[tuple[int, int]] = []
        for s, e in spans:
            if out and count_tokens(self.text[out[-1][0] : e]) <= budget:
                out[-1] = (out[-1][0], e)
            else:
                out.append((s, e))
        return out

    def table_items(self, block: Block, budget: int) -> list[_Item]:
        """Split a table by rows; parts after the first repeat the header rows."""
        header, rows = block.rows[: block.header_rows], block.rows[block.header_rows :]
        header_text = "\n".join(self.text[s:e] for s, e in header)
        items: list[_Item] = []
        for s, e in rows:
            if items:
                cur = items[-1]
                prefix = (header_text + "\n") if cur.prefix else ""
                if count_tokens(prefix + self.text[cur.start : e]) <= budget:
                    cur.end = e
                    continue
                items.append(_Item(block, s, e, "rows", prefix=list(header)))
            else:  # first part keeps the header in place
                start = header[0][0] if header else s
                items.append(_Item(block, start, e, "rows"))
        return items

    # Parts: items packed into chunks of at most max_tokens (breadcrumb included)
    def part_text(self, items: list[_Item]) -> str:
        first = items[0]
        prefix = "\n".join(self.text[s:e] for s, e in first.prefix)
        body = self.text[first.start : items[-1].end]
        return f"{prefix}\n{body}" if prefix else body

    def embed_text(self, crumbs: list[str], items: list[_Item]) -> str:
        return f"{self.breadcrumb(crumbs)}\n\n{self.part_text(items)}"

    def fits(self, crumbs: list[str], items: list[_Item]) -> bool:
        return count_tokens(self.embed_text(crumbs, items)) <= self.max_tokens

    def overlap_item(self, prev: list[_Item]) -> _Item | None:
        last = prev[-1]
        if last.block.type not in ("paragraph", "list_item"):
            return None
        units = self.unit_spans(last)
        if not units:
            return None
        s, e = units[-1]
        return _Item(last.block, s, e, "whole")

    def parts(self, group: _Group) -> list[list[_Item]]:
        budget = self.max_tokens - count_tokens(self.breadcrumb(group.crumbs)) - 8
        items = [it for b in group.blocks for it in self.items(b, budget)]
        parts: list[list[_Item]] = []
        cur: list[_Item] = []
        for it in items:
            if not cur or self.fits(group.crumbs, [*cur, it]):
                cur.append(it)
                continue
            # A heading at the end of a part moves on with the content it introduces
            carry = [cur.pop()] if cur[-1].mode == "none" and len(cur) > 1 else []
            parts.append(cur)
            nxt = [*carry, it]
            if carry and not self.fits(group.crumbs, nxt):
                parts.append(carry)
                nxt = [it]
            elif not carry and self.overlap:
                ov = self.overlap_item(cur)
                if ov is not None and self.fits(group.crumbs, [ov, it]):
                    nxt = [ov, it]
            cur = nxt
        if cur:
            parts.append(cur)
        return parts

    # Citation units
    def unit_spans(self, item: _Item) -> list[tuple[int, int]]:
        if item.mode == "sentences":
            return sentence_spans(self.text, item.start, item.end)
        if item.mode == "whole":
            s, e = _trim(self.text, item.start, item.end)
            return [(s, e)] if s < e else []
        if item.mode == "rows":
            return [
                (s, e)
                for s, e in item.block.rows
                if s >= item.start and e <= item.end and not _TABLE_SEP.match(self.text[s:e])
            ]
        return []

    def place(self, block: Block, s: int, e: int) -> tuple[int | None, BBox | None]:
        if not block.lines:
            return block.page, block.bbox
        lines = [ln for ln in block.lines if ln[0] < e and ln[1] > s] or block.lines[:1]
        page = lines[0][2]
        return page, _union([ln[3] for ln in lines if ln[2] == page])

    def chunk(self, index: int, crumbs: list[str], items: list[_Item]) -> dict[str, Any]:
        units = []
        for it in items:
            for s, e in self.unit_spans(it):
                page, bbox = self.place(it.block, s, e)
                units.append(
                    {
                        "unit_id": f"s{len(units)}",
                        "text": self.text[s:e],
                        "char_start": s,
                        "char_end": e,
                        "page": page,
                        "bbox": bbox,
                    }
                )
        pages = [it.block.page for it in items if it.block.page is not None]
        pages += [u["page"] for u in units if u["page"] is not None]
        embed = self.embed_text(crumbs, items)
        return {
            "chunk_id": f"{self.doc_id}:{index}",
            "doc_id": self.doc_id,
            "breadcrumb": self.breadcrumb(crumbs),
            "text": self.part_text(items),
            "embed_text": embed,
            "token_count": count_tokens(embed),
            "page_range": [min(pages), max(pages)] if pages else None,
            "char_start": items[0].start,
            "char_end": items[-1].end,
            "units": units,
        }

    def run(self) -> list[dict[str, Any]]:
        chunks: list[dict[str, Any]] = []
        for group in self.groups(_build_tree(self.doc.blocks), []):
            for items in self.parts(group):
                chunks.append(self.chunk(len(chunks), group.crumbs, items))
        return chunks


def chunk_parsed(
    doc: ParsedDoc,
    doc_id: str,
    *,
    title: str | None = None,
    max_tokens: int = 500,
    min_tokens: int = 100,
    overlap: bool = False,
) -> list[dict[str, Any]]:
    """Chunk a parsed document: one chunk per section, split by size, small siblings merged.

    Big sections split at block (paragraph) boundaries, then sentences; tables split by rows
    with the header repeated; code splits by lines only if one block alone is too big.
    `overlap=True` starts each split part with the previous part's last sentence.
    """
    return _Chunker(doc, doc_id, title, max_tokens, min_tokens, overlap).run()


def chunk_document(
    source: str | Path | bytes, doc_id: str, fmt: str | None = None, **options: Any
) -> list[dict[str, Any]]:
    """Parse and chunk in one call; `options` are those of `chunk_parsed`."""
    return chunk_parsed(parse_document(source, fmt), doc_id, **options)


# --- Citations ---
def build_context(
    chunks: list[dict[str, Any]], start: int = 0
) -> tuple[str, dict[str, dict[str, Any]]]:
    """Prompt text with every unit tagged [c{chunk}.s{unit}], and the map of those ids.

    Chunk numbers begin at `start`, so several contexts in one answer get distinct tags.
    """
    lines: list[str] = []
    id_map: dict[str, dict[str, Any]] = {}
    for ci, chunk in enumerate(chunks, start):
        lines.append(f"[c{ci}] {chunk['breadcrumb']}")
        for si, unit in enumerate(chunk["units"]):
            uid = f"c{ci}.s{si}"
            lines.append(f"[{uid}] {unit['text']}")
            id_map[uid] = {
                "doc_id": chunk["doc_id"],
                "chunk_id": chunk["chunk_id"],
                "unit_id": unit["unit_id"],
                "text": unit["text"],
                "char_start": unit["char_start"],
                "char_end": unit["char_end"],
                "page": unit["page"],
                "bbox": unit["bbox"],
            }
        lines.append("")
    return "\n".join(lines).strip(), id_map


_CITATION = re.compile(r"\[\s*(c\d+\.s\d+(?:\s*[,;]\s*c\d+\.s\d+)*)\s*\]")
_CITATION_ID = re.compile(r"c\d+\.s\d+")


def get_highlights(answer: str, id_map: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Units cited in the answer ([c0.s1] or [c0.s1, c2.s0]), in order, unknown ids dropped."""
    out, seen = [], set()
    for m in _CITATION.finditer(answer):
        for uid in _CITATION_ID.findall(m.group(1)):
            if uid in id_map and uid not in seen:
                seen.add(uid)
                out.append({"id": uid, **id_map[uid]})
    return out
