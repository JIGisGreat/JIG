"""JIG's own docs, as the Docs editor shows them, for agents learning how JIG works
(docs/editors/docs.md#the-docs)."""

from ...node import Input, Node, Output, node

PAGE = (
    "A page's path from List Docs, such as docs/editors/window/workspaces.md; "
    "editors/window/workspaces and an anchor after it (docs/editors/window/workspaces.md#areas), "
    "as the docs link to each other, work too. A folder's path (editors/window) is its overview. "
    "Empty for the map of every page (with Subsections off, its opening)"
)


@node(
    "docs.list",
    label="List Docs",
    category="System",
    cache=False,
    search=("documentation", "manual", "help"),
)
class ListDocs(Node):
    """Every page of JIG's own documentation, in the groups the map has (Graph, Nodes,
    Architecture, Library, AI, Automation, Communication, Editors, and the first, unnamed:
    the map, the setup guides, the philosophy, the roadmap and the decisions). Each page has
    its path, to read it with Read Doc, its title, what it covers and its status (Implemented,
    Planned…). The docs describe how JIG works and is meant to work: its graph, nodes,
    editors, agents and operations."""

    groups = Output("json")
    pages = Output("json", description="Every page in one list, in the same order")
    count = Output(int)

    def run(self) -> dict:
        groups = self.ctx.ops.doc_map()["groups"]
        pages = [page | {"group": group["name"]} for group in groups for page in group["pages"]]
        return {"groups": groups, "pages": pages, "count": len(pages)}


@node(
    "docs.read",
    label="Read Doc",
    category="System",
    cache=False,
    search=("documentation", "manual", "help"),
)
class ReadDoc(Node):
    """A page of JIG's own documentation as Markdown, or the section under one of its
    headings, down to the next heading as high; with Subsections off, the page's opening
    alone, or the section's own text, down to the next heading of any depth. Its links are
    paths to read with Read Doc too, an anchor after them naming the section
    (docs/graph/groups.md#linked-workflows); links to code and to what isn't in the docs are
    left as they are. Headings are the page's or the section's, each with its depth, words
    and anchor, to read one alone; with Subsections off, always the page's."""

    page = Input(str, default="", description=PAGE)
    heading = Input(
        str,
        default="",
        description="A heading's anchor or words, to read only its section; empty for the "
        "page (with Subsections off, its opening), or the anchor after Page",
    )
    subsections = Input(
        bool,
        default=True,
        description="Off reads only the section's own text, down to the next heading of any "
        "depth, and the page alone only its opening, so a long page is read a section at a time",
    )
    text = Output(str)
    title = Output(str, description="The page's title")
    path = Output(str, description="The page's path in the docs")
    headings = Output("json")

    def run(self, page: str, heading: str, subsections: bool) -> dict:
        got = self.ctx.ops.read_doc(page, heading, subsections)
        return {
            "text": got["text"],
            "title": got["title"],
            "path": got["page"],
            "headings": got["headings"],
        }


@node(
    "docs.search",
    label="Search Docs",
    category="System",
    cache=False,
    search=("documentation", "manual", "help", "find"),
)
class SearchDocs(Node):
    """Find sections of JIG's own documentation by their words, their meaning, or both, to
    learn how JIG works. Each section found has its page's path and title, its heading's anchor
    and words, its text as Markdown, and, when found by meaning, its distance (0 the same, 2
    the opposite). A section is a heading's own text, down to the next heading; Read Doc reads
    the page, or the whole section with those under it."""

    query = Input(str, multiline=True, description="What to look for")
    by = Input(
        "enum",
        options=[("words", "Words"), ("meaning", "Meaning"), ("both", "Both")],
        default="both",
        description="Words finds sections with every word in them; Meaning finds those about "
        "the same thing, in other words too; Both puts what both find first",
    )
    limit = Input(int, default=5, min=1, max=100, description="The most sections to find")
    found = Output("json")

    async def run(self, query: str, by: str, limit: int) -> dict:
        return {"found": (await self.ctx.ops.search_docs(query, by, limit))["found"]}
