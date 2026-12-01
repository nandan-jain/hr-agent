from app.utils.rag import CitationStripper


def stream(pieces: list[str]) -> str:
    s = CitationStripper()
    return "".join(s.feed(p) for p in pieces) + s.flush()


def test_strips_tags_split_across_tokens():
    pieces = ["You get 18 days", " [c", "1.s", "0]", ". It ca", "rries over [c1.s1, c", "2.s0].", " Ok"]
    assert stream(pieces) == "You get 18 days. It carries over. Ok"


def test_keeps_ordinary_brackets_and_text():
    assert stream(["See [", "note] and [1] a", "nd [c] ", "done"]) == "See [note] and [1] and [c] done"


def test_holds_back_only_a_possible_tag():
    s = CitationStripper()
    assert s.feed("Hello [c0") == "Hello"  # may still become a tag
    assert s.feed(".s2] world") == " world"
    assert s.flush() == ""
