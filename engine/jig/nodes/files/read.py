"""Reading files and folders, and what's known about them."""

from ... import files
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid, NotFound
from ..common import FILE, FOLDER, RELATIVE, join

SHOW = [("all", "All"), ("files", "Files"), ("folders", "Folders")]


@node(
    "file.load_folder",
    label="Load Folder",
    category="File",
    cache=False,
    icon="lucide:folder-open",
    search=("directory", "list", "files"),
)
class LoadFolder(Node):
    """What's in a folder: its path, the paths and names of its contents, and metadata. Filter by
    kind, by file type (extensions such as `md, txt`), and hidden files; Recursive lists
    everything below too. Limit lists the first so many (1000 unless set; 0 for all), and Total
    and Truncated say how many there are and whether some were left out."""

    folder = Input(str, subtype="dir_path", description=FOLDER)
    show = Input("enum", options=SHOW, description="Everything, only files, or only folders")
    types = Input(
        str,
        description="File types to keep, as extensions: md, txt, json. Empty, all, any, * or .* "
        "keeps every type. Folders aren't filtered by type",
    )
    exclude_types = Input(
        bool,
        description="Leave the listed types out instead of keeping them. Every type (all) can't "
        "be left out, unless Show is Folders",
    )
    hidden = Input(bool, description="Include hidden files and folders (names starting with .)")
    recursive = Input(bool, description="Include what's in the folders inside, all the way down")
    limit = Input(
        int,
        default=files.LIST_LIMIT,
        min=0,
        description="The most entries listed, the first in order; 0 lists them all. Total "
        "says how many there are",
    )
    path = Output(str, description="The folder's full path")
    contents = Output("json", description="Full paths of what's in it, folders first")
    names = Output(
        "json",
        description="Names of what's in it (paths from the folder, if "
        "Recursive), in the same order",
    )
    entries = Output(
        "json",
        on_demand=True,
        description="Metadata of each entry: name, path, kind, extension, size, dates…",
    )
    count = Output(int, description="How many are listed")
    total = Output(int, description="How many there are in all, listed or not")
    truncated = Output(bool, description="Whether Limit left some out")
    metadata = Output("json", description="The folder's own metadata")

    def run(
        self,
        folder: str,
        show: str,
        types: str,
        exclude_types: bool,
        hidden: bool,
        recursive: bool,
        limit: int = files.LIST_LIMIT,
    ) -> dict:
        listing = self.ctx.ops.list_folder(
            folder or "",
            show=show,
            types=types,
            exclude_types=exclude_types,
            hidden=hidden,
            recursive=recursive,
            limit=max(0, limit),
            cause=self.ctx.cause,
        )
        entries = listing["entries"]
        return {
            "path": listing["folder"]["path"],
            "contents": [e["path"] for e in entries],
            "names": [e["relative"] for e in entries],
            "entries": entries if self.ctx.output_required("entries") else None,
            "count": len(entries),
            "total": listing["total"],
            "truncated": len(entries) < listing["total"],
            "metadata": listing["folder"],
        }


# Documents whose Contents is their text as Markdown
# (docs/nodes/documents/word-documents.md#reading-documents).
AS_MARKDOWN = ("docx", "odt", "rtf", "epub")
# Spreadsheets, whose Contents is their first sheet as CSV
# (docs/nodes/documents/spreadsheets.md#reading-spreadsheets).
AS_CSV = ("xlsx", "xlsm", "xlsb", "xls", "ods")
# The encodings the file nodes read and save text in (docs/editors/text-editor/files.md#encodings).
ENCODINGS = [(e.id, e.label) for e in files.ENCODINGS]


@node("file.load", label="Load File", category="File", cache=False)
class LoadFile(Node):
    """A file's path, name, extension, contents and metadata. Any file can be loaded: Contents
    is read only when something uses it, and only then does the file have to be text, a PDF,
    whose text it is (Read PDF reads one with a password, or some of its pages), a DOCX,
    ODT, RTF or EPUB, its text as Markdown, as Read Document reads it, or a spreadsheet (XLSX,
    XLS, ODS…), its first sheet as CSV (Read Spreadsheet reads any sheet as rows)."""

    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="",
        placeholder="notes.txt",
        subtype="file_path",
        folder="folder",
        description=FILE,
    )
    encoding = Input(
        "enum",
        options=[("auto", "Detect"), *ENCODINGS],
        default="auto",
        description="What Contents is read as. Detect: UTF-8 or UTF-16 by a byte-order mark, "
        "then UTF-8, then Western (Windows-1252)",
    )
    path = Output(str, description="The file's full path")
    name = Output(str, name="File Name", description="The file name with its extension: notes.md")
    extension = Output(str, description="Without the dot: md. Empty for a file without one")
    contents = Output(
        str, on_demand=True, description="The text in the file. Read only when it's used"
    )
    found = Output(
        str,
        id="encoding",
        name="Encoding",
        on_demand=True,
        description="What Contents was read as: give it to Save Text to save the file as it was",
    )
    metadata = Output("json", description="Size, dates, kind, MIME type and more")

    async def run(self, folder: str, file: str, encoding: str) -> dict:
        if not file.strip():
            raise Invalid("Name the file to load")
        path = join(self.ctx, folder, file)
        meta = self.ctx.ops.file_info(path, self.ctx.cause)
        if not meta.get("exists"):
            raise NotFound("No file at {path}", path=path)
        if meta["kind"] == "folder":
            raise Invalid("{path} is a folder. Use Load Folder", path=path)
        meta.pop("exists")
        wanted = self.ctx.output_required("contents") or self.ctx.output_required("encoding")
        text, found = None, None
        if wanted and meta["extension"].lower() == "pdf":
            text, found = await self.ctx.ops.pdf_text(path, cause=self.ctx.cause), "utf-8"
        elif wanted and meta["extension"].lower() in AS_MARKDOWN:
            read = await self.ctx.ops.read_document(path, cause=self.ctx.cause)
            text, found = read["markdown"], "utf-8"
        elif wanted and meta["extension"].lower() in AS_CSV:
            text, found = await self.ctx.ops.spreadsheet_csv(path, cause=self.ctx.cause), "utf-8"
        elif wanted:
            text, found = self.ctx.ops.read_text_file(path, encoding, self.ctx.cause)
        return {
            "path": meta["path"],
            "name": meta["name"],
            "extension": meta["extension"],
            "contents": text,
            "encoding": found,
            "metadata": meta,
        }


@node(
    "file.info",
    label="File Info",
    category="File",
    cache=False,
    icon="lucide:info",
    search=("exists", "folder", "check"),
)
class FileInfo(Node):
    """Whether a file or folder exists at a path, which it is, and its metadata. Nothing there
    isn't an error, so link Exists to a Switch to handle a missing file rather than fail."""

    path = Input(str, subtype="file_path", description=f"A path. {RELATIVE}")
    exists = Output(bool, description="Whether a file or folder is there")
    is_folder = Output(bool, description="Whether it's a folder; off for a file or nothing")
    metadata = Output("json", description="Size, dates, kind, MIME type and more")

    def run(self, path: str) -> dict:
        meta = self.ctx.ops.file_info(path, self.ctx.cause)
        exists = meta.pop("exists")
        return {"exists": exists, "is_folder": meta.get("kind") == "folder", "metadata": meta}


@node("file.hash", label="Hash File", category="File", cache=False, icon="lucide:fingerprint")
class HashFile(Node):
    """A file's hash in hex: compare it with the one its author published to check you have the
    same file (docs/library/sharing/signing.md#fingerprints)."""

    algorithm = Input("enum", options=files.HASHES, description="Which hash")
    path = Input(str, subtype="file_path", description=f"A file. {RELATIVE}")
    hash = Output(str)

    def run(self, algorithm: str, path: str) -> dict:
        return {"hash": self.ctx.ops.hash_file(path, algorithm, self.ctx.cause)}
