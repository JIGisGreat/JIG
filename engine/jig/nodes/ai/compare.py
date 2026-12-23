"""Similarity and Classify (docs/ai/models/replies-and-embeddings.md#comparing-embeddings):
embeddings compared, over `similarity.py`."""

from ...node import Input, Node, Output, node
from ...operations.errors import Failed
from ...similarity import classify, labels_of, similarity
from .chat import embedder

MODEL = (
    "An embedding model; empty uses the default (Preferences › AI), or JIG's own, "
    "nomic-embed-text. Compare embeddings only from one model"
)
TEXT = "A text, or an embedding (Embed's Vector)"


@node(
    "ai.similarity",
    label="Similarity",
    category="AI",
    icon="lucide:git-compare-arrows",
    slow=True,
    search=("cosine", "embedding", "compare", "meaning"),
)
class Similarity(Node):
    """How alike two texts are in meaning, from 0 to 1: their embeddings' cosine similarity,
    below 0 counted as 0. Texts are embedded as Embed does; an embedding linked in is used as it
    is, so one embedded once can be compared with many. A text model rarely gives much below
    0.3, so compare scores with each other rather than reading one alone."""

    model = Input("model", subtype="embedding", description=MODEL)
    a = Input(str, multiline=True, description=TEXT)
    b = Input(str, multiline=True, description=TEXT)
    similarity = Output(float)

    async def run(self, model: str, a: str, b: str) -> dict:
        try:
            return {"similarity": await similarity(embedder(self, model), a, b)}
        except ValueError as e:
            raise Failed(str(e)) from e


@node(
    "ai.classify",
    label="Classify",
    category="AI",
    icon="lucide:tags",
    slow=True,
    search=("label", "category", "zero-shot", "embedding", "nearest"),
)
class Classify(Node):
    """The label a text is nearest in meaning, from labels one a line (or a JSON list), by their
    embeddings: the label, its score from 0 to 1 as Similarity gives it, and every label's score,
    nearest first. A label is embedded as it's written, so one that says what it means ("a
    question about billing") does better than a word."""

    model = Input("model", subtype="embedding", description=MODEL)
    text = Input(str, multiline=True, description=TEXT)
    labels = Input(str, multiline=True, description="The labels to choose from, one a line")
    label = Output(str)
    score = Output(float)
    scores = Output("json")

    async def run(self, model: str, text: str, labels: str) -> dict:
        try:
            scored = await classify(embedder(self, model), text, labels_of(labels))
        except ValueError as e:
            raise Failed(str(e)) from e
        best, score = scored[0]
        return {"label": best, "score": score, "scores": dict(scored)}
