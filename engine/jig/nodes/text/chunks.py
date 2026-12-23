"""Text cut to embed whole (docs/ai/context.md#search-by-meaning)."""

from ...chunking import split_chunks
from ...node import Input, Node, Output, node


@node("text.chunk", label="Split into Chunks", category="Text", icon="lucide:rows-3")
class SplitIntoChunks(Node):
    """Text cut into a JSON list of chunks of at most Size tokens (about four characters each),
    at paragraphs where it can, then lines, sentences and words. Each chunk after the first starts
    with up to Overlap tokens of the one before, so a sentence cut between two is whole in one.
    Embed embeds only the start of a long text: split it, then embed each chunk."""

    text = Input(str, multiline=True, description="The text to split")
    size = Input(int, default=512, min=1, soft_max=8192, description="The most tokens in a chunk")
    overlap = Input(
        int,
        default=64,
        min=0,
        soft_max=512,
        description="How many tokens of each chunk's end start the next, at most half the Size",
    )
    chunks = Output("json")

    def run(self, text: str, size: int, overlap: int) -> dict:
        return {"chunks": split_chunks(text, size, overlap)}
