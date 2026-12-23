"""Split into Chunks: text cut at paragraphs, lines, sentences and words, with overlap
(docs/ai/context.md#search-by-meaning)."""

from helpers import link, node, sock
from test_files import run_root

from jig.chunking import CHARS_PER_TOKEN, split_chunks


def tokens(text: str) -> float:
    return len(text) / CHARS_PER_TOKEN


def test_a_short_text_is_one_chunk():
    assert split_chunks("  Hello there.  ", 512, 64) == ["Hello there."]
    assert split_chunks("", 512, 64) == []
    assert split_chunks(" \n\n ", 512, 64) == []


def test_paragraphs_are_kept_whole_where_they_fit():
    one, two, three = ("A sentence of the first. " * 3).strip(), "Second.", "Third one here."
    text = f"{one}\n\n{two}\n\n{three}"
    # 22 tokens, 88 characters: the first paragraph and the second (85 with their breaks), then
    # the third.
    assert split_chunks(text, 22, 0) == [f"{one}\n\n{two}", three]


def test_a_long_paragraph_is_cut_at_sentences_then_words():
    sentences = [f"Sentence number {i} is here." for i in range(10)]
    chunks = split_chunks(" ".join(sentences), 20, 0)
    assert all(tokens(c) <= 20 for c in chunks)
    # Each chunk is whole sentences, and together they're all of them, in order.
    assert " ".join(chunks) == " ".join(sentences)
    assert all(c.endswith(".") for c in chunks)

    # A sentence longer than a chunk is cut between words.
    words = " ".join(f"word{i}" for i in range(100))
    chunks = split_chunks(words, 10, 0)
    assert all(tokens(c) <= 10 for c in chunks) and " ".join(chunks) == words


def test_a_word_longer_than_a_chunk_is_cut_between_characters():
    assert split_chunks("x" * 50, 5, 0) == ["x" * 20, "x" * 20, "x" * 10]


def test_each_chunk_starts_with_the_end_of_the_one_before():
    sentences = [f"Sentence number {i} is here." for i in range(20)]
    chunks = split_chunks(" ".join(sentences), 30, 10)
    assert len(chunks) > 2 and all(tokens(c) <= 30 for c in chunks)
    for before, after in zip(chunks, chunks[1:], strict=False):
        # The overlap is the last whole sentence or so of the one before, at most 10 tokens.
        first = after.split(". ")[0] + "."
        assert before.endswith(first) and tokens(first) <= 10
    # Every sentence is in a chunk.
    assert all(any(s in c for c in chunks) for s in sentences)


def test_overlap_never_starts_inside_a_word():
    # The first chunk ends with a word longer than the overlap's 40 characters.
    long = "https://example.com/" + "a" * 56
    chunks = split_chunks(f"Hi {long} " + "after " * 10, 30, 10)
    assert chunks[0] == f"Hi {long}" and chunks[1].startswith("after")
    # Text with no spaces at all overlaps by characters.
    assert split_chunks("x" * 50, 5, 1) == ["x" * 16, "x" * 20, "x" * 20, "x" * 6]


def test_overlap_is_held_to_half_the_size():
    words = " ".join(f"w{i:03}" for i in range(200))
    chunks = split_chunks(words, 10, 100)
    assert all(tokens(c) <= 10 for c in chunks)
    # Each moves on by at least half a chunk's worth.
    assert len(chunks) <= 2 * len(words) / (5 * CHARS_PER_TOKEN) + 1


def test_the_node_gives_a_list(tmp_path):
    text = "One.\n\nTwo."
    out, _ = run_root(
        [node("c", "text.chunk", values={"text": text, "size": 2, "overlap": 0})],
        [link("c", "chunks", "out", "chunks")],
        [sock("chunks", "json")],
        tmp_path,
    )
    assert out == {"chunks": ["One.", "Two."]}
