"""Download File."""

from typing import Any

from ... import web
from ...messages import Message
from ...node import Input, Node, Output, node
from ..common import FILE, FOLDER, if_exists_inputs, progress, saved, timeout
from .request import HEADERS, TIMEOUT, URL, secret_header_list


@node(
    "web.download",
    label="Download File",
    category="Web",
    side_effects="Writes a file",
    icon="lucide:download",
    slow=True,
    search=("save", "fetch", "wget", "curl", "url"),
)
class DownloadFile(Node):
    """Download what a web address gives to a file, making folders as needed, its progress on the
    node. With File empty it's named as the server names it, or after the address's last part.
    A page that starts the download in a browser gives the file it leads to, as a browser would.
    It's written beside the file and put in place once it's all there, so a failed download leaves
    what was there. If the file is there, If Exists overwrites it, saves under the next numbered
    name, or stops with an error. Outputs the file written (its path, folder and name), its size
    and its content type."""

    url = Input(str, name="URL", description=URL)
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Empty: the name the server gives, or the address's last part",
    )
    if_exists, delimiter, padding = if_exists_inputs()
    headers = Input("json", default={}, description=HEADERS)
    secret_headers = secret_header_list()
    timeout = timeout("", 30.0, soft_max=300.0, step=1.0, description=TIMEOUT)
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)
    size = Output(int, description="Its size in bytes")
    content_type = Output(str, description="Its type as the server gave it, such as image/png")

    async def run(
        self,
        url: str,
        folder: str,
        file: str,
        if_exists: str,
        delimiter: str,
        padding: int,
        headers: Any,
        secret_headers: dict[str, Any],
        timeout: float,
    ) -> dict:
        show = progress(self)

        def received(size: int, total: int | None) -> None:
            mb = f"{size / 1e6:.1f}"
            if total:
                said = Message("{done} of {total} MB", done=mb, total=f"{total / 1e6:.1f}")
                show(min(size / total, 1.0), said)
            else:
                show(None, Message("{done} MB", done=mb))

        path, size, kind = await self.ctx.ops.download(
            url,
            folder,
            file,
            if_exists=if_exists,
            padding=padding,
            delimiter=delimiter,
            headers=web.headers(headers, secret_headers),
            timeout=timeout,
            on_progress=received,
            cause=self.ctx.cause,
        )
        return {**saved(path), "size": size, "content_type": kind}
