from ragbench.core.chunking import chunk_document
from ragbench.core.types import SourceDocument


def test_chunking_preserves_overlap_and_bounds():
    text = "Alpha " * 120 + "\n\n" + "Beta " * 120
    chunks = chunk_document(SourceDocument("d1", "demo.txt", text), size=300, overlap=50)
    assert len(chunks) >= 4
    assert chunks[0].start_char == 0
    assert all(c.end_char > c.start_char for c in chunks)
    assert all(len(c.text) <= 300 for c in chunks)
    assert chunks[-1].end_char <= len(text.strip())


def test_chunking_rejects_invalid_overlap():
    try:
        chunk_document(SourceDocument("d", "x", "hello"), size=100, overlap=100)
    except ValueError as exc:
        assert "invalid" in str(exc)
    else:
        raise AssertionError("expected ValueError")
