"""Embeddings compared: Similarity and Classify over `similarity.py`
(docs/ai/models/replies-and-embeddings.md#comparing-embeddings)."""

from __future__ import annotations

import asyncio
import json

import httpx2 as httpx
import pytest
from test_database import app_client
from test_operations import one

from jig.providers import ollama
from jig.similarity import as_vector, classify, closeness, labels_of, similarity

# Texts and their vectors, as a mock embedding model gives them.
VECTORS = {
    "A cat sat on the mat": [1.0, 0.0, 0.0],
    "A kitten on a rug": [0.8, 0.6, 0.0],
    "Quarterly tax rates": [0.0, 0.0, 1.0],
    "animals": [0.9, 0.1, 0.0],
    "money": [0.0, 0.2, 0.9],
}


def test_closeness_is_the_cosine_from_0_to_1():
    assert closeness([1.0, 0.0], [2.0, 0.0]) == pytest.approx(1.0)
    assert closeness([1.0, 0.0], [0.0, 3.0]) == pytest.approx(0.0)
    assert closeness([1.0, 0.0], [0.8, 0.6]) == pytest.approx(0.8)
    # Pointing apart is as far as unalike; a vector of zeros is near nothing.
    assert closeness([1.0, 0.0], [-1.0, 0.0]) == 0.0
    assert closeness([0.0, 0.0], [1.0, 0.0]) == 0.0
    with pytest.raises(ValueError, match="2 and 3 dimensions"):
        closeness([1.0, 0.0], [1.0, 0.0, 0.0])


def test_a_json_list_of_numbers_is_an_embedding_and_anything_else_a_text():
    assert as_vector("[0.5, 1, -2]") == [0.5, 1.0, -2.0]
    assert as_vector(" [1e-3]") == [0.001]
    for text in ("A cat", "[]", "[true]", '["a"]', "[1, 2", "[cats] are nice"):
        assert as_vector(text) is None


def test_labels_are_lines_or_a_json_list():
    assert labels_of(" animals \n\nmoney\nanimals\n") == ["animals", "money"]
    assert labels_of('["a question about billing", "  ", "praise"]') == [
        "a question about billing",
        "praise",
    ]
    assert labels_of("[not json\nmoney") == ["[not json", "money"]


def test_texts_are_embedded_once_and_embeddings_used_as_they_are():
    asked: list[str] = []

    async def embed(text: str) -> list[float]:
        asked.append(text)
        return VECTORS[text]

    same = asyncio.run(similarity(embed, "A cat sat on the mat", "A cat sat on the mat"))
    assert same == pytest.approx(1.0)
    given = json.dumps(VECTORS["A kitten on a rug"])
    assert asyncio.run(similarity(embed, "A cat sat on the mat", given)) == pytest.approx(0.8)
    assert asked == ["A cat sat on the mat", "A cat sat on the mat"]
    # Nearest first, ties in the labels' order.
    scored = asyncio.run(classify(embed, "[0, 1, 0]", ["money", "animals", "[0, 1, 0]"]))
    assert [label for label, _ in scored] == ["[0, 1, 0]", "money", "animals"]
    with pytest.raises(ValueError, match="needs labels"):
        asyncio.run(classify(embed, "A cat sat on the mat", []))


def mock_embedder(monkeypatch) -> list[str]:
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        text = json.loads(request.content)["input"]
        sent.append(text)
        return httpx.Response(200, json={"embeddings": [VECTORS[text]], "prompt_eval_count": 4})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handler))
    return sent


def test_similarity_and_classify_compare_texts_by_their_embeddings(tmp_path, monkeypatch):
    sent = mock_embedder(monkeypatch)
    model = "nomic-embed-text"
    with app_client(tmp_path) as c:
        values = {"model": model, "a": "A cat sat on the mat", "b": "A kitten on a rug"}
        out = one(c, "ai.similarity", values, "similarity", "float")
        assert out["outputs"]["r"] == pytest.approx(0.8)
        values = {"model": model, "text": "A kitten on a rug", "labels": "money\nanimals"}
        out = one(c, "ai.classify", values, "label")
        assert out["outputs"]["r"] == "animals"
        out = one(c, "ai.classify", values, "scores", "json")
        scores = out["outputs"]["r"]
        assert list(scores) == ["animals", "money"]
        assert scores["animals"] > 0.8 > scores["money"]
        # A model's vectors of different lengths, or no labels, fail the node with why.
        values = {"model": model, "a": "A cat sat on the mat", "b": "[1, 2]"}
        out = one(c, "ai.similarity", values, "similarity", "float")
        assert "different models" in json.dumps(out)
        out = one(c, "ai.classify", {"model": model, "text": "Hi", "labels": " \n"}, "label")
        assert "needs labels" in json.dumps(out)
    assert "Hi" not in sent
