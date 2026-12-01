import io
from pathlib import Path

import pytest

from app.utils.chunker import (
    ParsedDoc,
    build_context,
    chunk_parsed,
    count_tokens,
    get_highlights,
    parse_document,
    sentence_spans,
)

FIXTURES = Path(__file__).parent / "fixtures"


def assert_valid(doc: ParsedDoc, chunks: list[dict], max_tokens: int) -> None:
    """Invariants every chunking must keep."""
    assert chunks, "expected at least one chunk"
    for c in chunks:
        assert c["token_count"] == count_tokens(c["embed_text"])
        assert c["token_count"] <= max_tokens, (c["chunk_id"], c["token_count"])
        assert c["embed_text"].startswith(c["breadcrumb"])
        assert c["text"] in c["embed_text"]
        for u in c["units"]:
            assert doc.text[u["char_start"] : u["char_end"]] == u["text"]
            assert u["text"] == u["text"].strip() and u["text"]
            assert c["char_start"] <= u["char_start"] < u["char_end"] <= c["char_end"]
    for b in doc.blocks:
        assert doc.text[b.char_start : b.char_end] == b.text


def headings(doc: ParsedDoc) -> list[tuple[int, str]]:
    return [(b.level, b.text) for b in doc.blocks if b.type == "heading"]


# --- Markdown policy ---
def test_markdown_policy():
    doc = parse_document(FIXTURES / "leave_policy.md")
    assert doc.title == "Acme Technologies – Leave Policy"
    assert (2, "3. Types of Leave") in headings(doc)
    assert (3, "3.1 Earned Leave (EL)") in headings(doc)
    assert not any("access_level" in b.text or "doc_id:" in b.text for b in doc.blocks)

    chunks = chunk_parsed(doc, "leave", max_tokens=500, min_tokens=100)
    assert_valid(doc, chunks, 500)
    for c in chunks:  # no table splits here, so each chunk is an exact slice
        assert doc.text[c["char_start"] : c["char_end"]] == c["text"]

    el = next(c for c in chunks if c["breadcrumb"].endswith("3.1 Earned Leave (EL)"))
    assert el["breadcrumb"] == (
        "Acme Technologies – Leave Policy > 3. Types of Leave > 3.1 Earned Leave (EL)"
    )
    assert any("18 days of Earned Leave" in u["text"] for u in el["units"])
    # list items are citation units without their "- " marker
    assert all(not u["text"].startswith("- ") for u in el["units"])
    # small sibling sections are merged under their parent's breadcrumb
    assert any(c["breadcrumb"].endswith("> 3. Types of Leave") for c in chunks)


def test_markdown_small_max_splits_without_breaking_sentences():
    doc = parse_document(FIXTURES / "leave_policy.md")
    chunks = chunk_parsed(doc, "leave", max_tokens=80, min_tokens=20)
    assert_valid(doc, chunks, 80)
    assert len(chunks) > 8


# --- README with code blocks and a table ---
def test_readme_code_blocks_and_table():
    doc = parse_document(FIXTURES / "README.md")
    assert headings(doc)[:2] == [(1, "Widget CLI"), (2, "Installation")]
    assert "Headings inside code blocks are not headings" not in [t for _, t in headings(doc)]
    codes = [b for b in doc.blocks if b.type == "code"]
    assert len(codes) == 2 and codes[1].text.startswith("```python")

    chunks = chunk_parsed(doc, "readme", max_tokens=120, min_tokens=30)
    assert_valid(doc, chunks, 120)
    for code in codes:  # each code block sits whole in exactly one chunk
        holders = [c for c in chunks if code.text in c["text"]]
        assert len(holders) == 1
        assert any(u["text"] == code.text for u in holders[0]["units"])


def test_readme_large_table_splits_by_rows_with_header():
    doc = parse_document(FIXTURES / "README.md")
    table = next(b for b in doc.blocks if b.type == "table")
    chunks = chunk_parsed(doc, "readme", max_tokens=60, min_tokens=10)
    assert_valid(doc, chunks, 60)

    parts = [
        c for c in chunks if c["char_start"] < table.char_end and c["char_end"] > table.char_start
    ]
    assert len(parts) >= 2, "table should be split by rows"
    header = "| Key | Default | Description |"
    for c in parts:  # every part carries the header row
        assert header in c["text"].splitlines()
    rows = [u["text"] for c in parts for u in c["units"]]
    assert rows.count(header) == 1  # repeated headers are context, not extra units
    assert "|-----|---------|-------------|" not in rows  # separator is not a unit
    data_rows = [r for r in rows if r != header]
    assert len(data_rows) == 8 and len(set(data_rows)) == 8  # every row once, none split


# --- PDF ---
def make_pdf() -> bytes:
    import pymupdf

    body = (
        "Employees earn eighteen days of earned leave every year. Leave is credited monthly. "
        "Unused leave can be carried forward up to thirty days. Anything above that lapses at "
        "the end of the leave year. Requests must be raised in the HR portal in advance. "
    )
    pdf = pymupdf.open()
    for n in (1, 2):
        page = pdf.new_page()
        y = 72
        if n == 1:
            page.insert_text((72, y), "Leave Handbook", fontsize=22)
            y += 40
        page.insert_text((72, y), f"Section {n}: Earned Leave Rules", fontsize=15)
        y += 20
        for _ in range(3):
            rect = pymupdf.Rect(72, y, 520, y + 110)
            page.insert_textbox(rect, body, fontsize=11)
            y += 120
        page.insert_text((72, y), "Important notes", fontsize=11, fontname="hebo")
        page.insert_textbox(pymupdf.Rect(72, y + 10, 520, y + 120), body, fontsize=11)
    data = pdf.tobytes()
    pdf.close()
    return data


def test_pdf():
    doc = parse_document(make_pdf(), fmt="pdf")
    hs = headings(doc)
    assert (1, "Leave Handbook") in hs
    assert any(t == "Section 2: Earned Leave Rules" and lvl == 2 for lvl, t in hs)
    assert any(t == "Important notes" for _, t in hs)  # bold, body-size heading
    assert doc.title == "Leave Handbook"

    chunks = chunk_parsed(doc, "handbook", max_tokens=150, min_tokens=40)
    assert_valid(doc, chunks, 150)
    assert {p for c in chunks for p in c["page_range"]} == {1, 2}
    for c in chunks:
        for u in c["units"]:
            assert u["page"] in (1, 2)
            x0, y0, x1, y1 = u["bbox"]
            assert 0 <= x0 < x1 and 0 <= y0 < y1
    assert any("Section 2" in c["breadcrumb"] for c in chunks if c["page_range"] == [2, 2])


# --- Unstructured plain prose ---
PROSE_SENTENCES = [
    "The office opens at nine in the morning and closes at six in the evening.",
    "Visitors must sign in at the front desk before entering the work area.",
    "Badges are issued on the first day and must be worn at all times.",
    "Lost badges should be reported to security within one working day.",
    "The cafeteria serves breakfast until ten and lunch from noon to two.",
    "Meeting rooms can be booked through the calendar for up to four hours.",
    "Please leave rooms tidy and switch off the screens when you are done.",
    "Dr. Rao from the wellness team runs a session every Friday at 4 p.m. in Room 3.",
]


def make_prose() -> str:
    paragraphs = []
    for i in range(6):
        sentences = [PROSE_SENTENCES[(i + j) % len(PROSE_SENTENCES)] for j in range(4 + i)]
        paragraphs.append(" ".join(sentences))
    # one long paragraph with no blank lines forces sentence-level splitting
    paragraphs.append(" ".join(PROSE_SENTENCES * 6))
    return "\n\n".join(paragraphs) + "\n"


def test_plain_prose_falls_back_to_paragraphs_then_sentences():
    text = make_prose()
    doc = parse_document(text, fmt="txt")
    assert not headings(doc)
    assert [b.type for b in doc.blocks] == ["paragraph"] * 7

    chunks = chunk_parsed(doc, "prose", max_tokens=120, min_tokens=30)
    assert_valid(doc, chunks, 120)
    assert all(c["breadcrumb"] == "prose" for c in chunks)

    # never split mid-sentence: every unit is a whole sentence of its paragraph
    sentences = {s for b in doc.blocks for s in sentence_spans(doc.text, b.char_start, b.char_end)}
    for c in chunks:
        for u in c["units"]:
            assert (u["char_start"], u["char_end"]) in sentences
        start, end = c["char_start"], c["char_end"]
        assert any(start == s for s, _ in sentences) and any(end == e for _, e in sentences)
    # "Dr." and "4 p.m." do not end sentences
    assert any(u["text"] == PROSE_SENTENCES[-1] for c in chunks for u in c["units"])


def test_overlap_repeats_last_sentence():
    doc = parse_document(make_prose(), fmt="txt")
    chunks = chunk_parsed(doc, "prose", max_tokens=80, min_tokens=20, overlap=True)
    assert_valid(doc, chunks, 80)
    shared = [
        a["units"][-1]["char_start"] == b["units"][0]["char_start"]
        for a, b in zip(chunks, chunks[1:], strict=False)
    ]
    assert any(shared)


# --- HTML and DOCX ---
def test_html():
    html = """<!doctype html><html><head><title>Benefits</title><style>p{}</style></head><body>
    <h1>Benefits</h1><p>Health cover starts on <b>day one</b>. It includes family.</p>
    <h2>Insurance</h2><ul><li>Medical: 5 lakh<ul><li>Top-up available</li></ul></li>
    <li>Life cover: 3x CTC</li></ul>
    <table><tr><th>Plan</th><th>Cover</th></tr><tr><td>Basic</td><td>5L</td></tr></table>
    <pre>code   keeps   spacing</pre></body></html>"""
    doc = parse_document(html, fmt="html")
    assert doc.title == "Benefits"
    assert [b.type for b in doc.blocks] == [
        "heading", "paragraph", "heading", "list_item", "list_item", "list_item", "table", "code"
    ]
    assert doc.blocks[3].text == "Medical: 5 lakh"
    assert doc.blocks[6].text == "Plan | Cover\nBasic | 5L"
    assert doc.blocks[7].text == "code   keeps   spacing"
    chunks = chunk_parsed(doc, "benefits", max_tokens=200, min_tokens=10)
    assert_valid(doc, chunks, 200)


def test_docx():
    import docx

    d = docx.Document()
    d.add_heading("Travel Policy", level=1)
    d.add_paragraph("Book travel through the portal. Economy class applies to all trips.")
    d.add_heading("Allowances", level=2)
    d.add_paragraph("Meals are covered up to the daily limit.", style="List Bullet")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "City", "Limit"
    t.cell(1, 0).text, t.cell(1, 1).text = "Mumbai", "3000"
    buf = io.BytesIO()
    d.save(buf)

    doc = parse_document(buf.getvalue(), fmt="docx")
    assert [(b.type, b.level) for b in doc.blocks] == [
        ("heading", 1), ("paragraph", 0), ("heading", 2), ("list_item", 0), ("table", 0)
    ]
    chunks = chunk_parsed(doc, "travel", max_tokens=200, min_tokens=10)
    assert_valid(doc, chunks, 200)
    assert any(u["text"] == "Mumbai | 3000" for c in chunks for u in c["units"])


# --- Citations ---
def test_build_context_and_highlights():
    doc = parse_document(FIXTURES / "leave_policy.md")
    chunks = chunk_parsed(doc, "leave")[:2]
    prompt, id_map = build_context(chunks)
    assert prompt.startswith("[c0] Acme Technologies – Leave Policy")
    assert f"[c1.s0] {chunks[1]['units'][0]['text']}" in prompt
    assert len(id_map) == sum(len(c["units"]) for c in chunks)

    answer = "You get 18 days [c1.s0]. Carry forward is capped [c1.s1, c1.s0] [c9.s9] [note]."
    hl = get_highlights(answer, id_map)
    assert [h["id"] for h in hl] == ["c1.s0", "c1.s1"]  # deduped, unknown dropped
    for h in hl:
        assert doc.text[h["char_start"] : h["char_end"]] == h["text"]
        assert h["chunk_id"] == chunks[1]["chunk_id"]


def test_unsupported_format():
    with pytest.raises(ValueError):
        parse_document(b"data", fmt="xls")
