"""Compressing and extracting archives, and encrypting and decrypting files and folders
(docs/editors/file-browser/nodes.md#archives-and-encryption)."""

from typing import Any

from ... import archives
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ..common import RELATIVE, if_exists_inputs

PASSPHRASE = (
    "Typed here, it's saved in the workflow: link Get Environment Variable to keep it in a "
    "variable instead"
)


@node(
    "file.compress",
    label="Compress",
    category="File",
    side_effects="Writes an archive",
    icon="lucide:file-archive",
    slow=True,
    search=("zip", "tar", "archive", "pack"),
    version=2,
)
class Compress(Node):
    """Compress a file or folder, and any more given, into a .zip or a tar, each at its top, a
    folder with itself. Outputs the archive's path."""

    path = Input(
        str, subtype="file_path", description=f"The file or folder to compress. {RELATIVE}"
    )
    more = Input(
        "json",
        default=[],
        description="More files or folders to put in the same archive beside it, a list of "
        "paths; [] for none. Two can't share a name",
    )
    format = Input("enum", options=archives.FORMATS, description="The archive's format")
    to_folder = Input(
        str,
        subtype="dir_path",
        description=f"Where to put the archive. Empty: the same folder. {RELATIVE}",
    )
    name = Input(
        str, description="The archive's name. Empty: the file's or folder's, with the extension"
    )
    if_exists, delimiter, padding = if_exists_inputs("error")
    archive = Output(str, id="path", name="Path")

    def run(
        self, path: str, more: Any, format: str, to_folder: str, name: str, **replacing: Any
    ) -> dict:
        if not isinstance(more, list) or not all(isinstance(x, str) for x in more):
            raise Invalid("More is a list of paths, not {value}", value=repr(more))
        source = [path, *more] if more else path
        target = self.ctx.ops.compress(
            source, format, to_folder, name, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}


@node(
    "file.extract",
    label="Extract",
    category="File",
    side_effects="Writes files",
    icon="lucide:package-open",
    slow=True,
    search=("unzip", "uncompress", "decompress", "unpack", "untar", "archive"),
)
class Extract(Node):
    """Extract a .zip or a tar (.tar, .tar.gz, .tar.xz, .tar.bz2) into a folder. Nothing is
    written outside it. Outputs where the contents went and what's at their top."""

    path = Input(str, subtype="file_path", description=f"The archive. {RELATIVE}")
    to_folder = Input(
        str,
        subtype="dir_path",
        description="Where to extract it, made if it isn't there. Empty: beside the archive, "
        f"in a folder named for it unless it holds one file or folder. {RELATIVE}",
    )
    overwrite = Input(
        bool,
        description="Replace files already there with the archive's, folders merged; off, any "
        "is an error and nothing is extracted",
    )
    where = Output(
        str,
        id="path",
        name="Path",
        description="The folder extracted into, or beside the archive the one thing it held",
    )
    contents = Output("json", description="Full paths of what was at the archive's top")

    def run(self, path: str, to_folder: str, overwrite: bool) -> dict:
        where, contents = self.ctx.ops.extract(path, to_folder, overwrite, self.ctx.cause)
        return {"path": str(where), "contents": [str(p) for p in contents]}


@node(
    "file.encrypt",
    label="Encrypt",
    category="File",
    side_effects="Writes an encrypted file",
    icon="lucide:lock",
    slow=True,
    search=("password", "passphrase", "age", "secure"),
    version=2,
)
class Encrypt(Node):
    """Encrypt a file or folder with a passphrase, in age's format, which `age -d` opens too: a
    file as name.age, a folder as name.tar.age, which Decrypt gives back as the folder. Outputs
    the encrypted file's path. The original is left as it is."""

    path = Input(str, subtype="file_path", description=f"The file or folder to encrypt. {RELATIVE}")
    passphrase = Input(str, secret=True, description=PASSPHRASE)
    to_folder = Input(
        str, subtype="dir_path", description=f"Where to put it. Empty: the same folder. {RELATIVE}"
    )
    name = Input(str, description="Its name. Empty: the name with .age (.tar.age for a folder)")
    if_exists, delimiter, padding = if_exists_inputs("error")
    encrypted = Output(str, id="path", name="Path")

    def run(self, path: str, passphrase: str, to_folder: str, name: str, **replacing: Any) -> dict:
        target = self.ctx.ops.encrypt_file(
            path, passphrase, to_folder, name, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}


@node(
    "file.decrypt",
    label="Decrypt",
    category="File",
    side_effects="Writes a decrypted file",
    icon="lucide:lock-open",
    slow=True,
    search=("password", "passphrase", "age"),
    version=2,
)
class Decrypt(Node):
    """Decrypt a file encrypted with a passphrase in age's format, as Encrypt or `age -p` makes
    one: name.age gives name, and name.tar.age the folder name. Nothing is written when the
    passphrase is wrong or the file was changed. Outputs the path decrypted to."""

    path = Input(str, subtype="file_path", description=f"The encrypted file. {RELATIVE}")
    passphrase = Input(str, secret=True, description=PASSPHRASE)
    to_folder = Input(
        str, subtype="dir_path", description=f"Where to put it. Empty: the same folder. {RELATIVE}"
    )
    name = Input(str, description="Its name. Empty: the name without .age (and .tar)")
    if_exists, delimiter, padding = if_exists_inputs("error")
    decrypted = Output(str, id="path", name="Path")

    def run(self, path: str, passphrase: str, to_folder: str, name: str, **replacing: Any) -> dict:
        target = self.ctx.ops.decrypt_file(
            path, passphrase, to_folder, name, cause=self.ctx.cause, **replacing
        )
        return {"path": str(target)}
