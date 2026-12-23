"""Git Clone."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import RELATIVE, progress, timeout
from .inputs import token, username


@node(
    "git.clone",
    label="Git Clone",
    category="Git",
    side_effects="Clones a repository",
    icon="lucide:git-fork",
    slow=True,
    search=("repository", "repo", "checkout", "download", "github"),
)
class GitClone(Node):
    """Copy a Git repository, its history with it, into a new folder, its progress on the node.
    Outputs the folder and the commit checked out. The folder mustn't be there, or must be
    empty."""

    url = Input(
        str,
        name="URL",
        description="The repository's address: https://github.com/owner/name.git, "
        "git@github.com:owner/name.git, or a folder",
    )
    folder = Input(
        str,
        subtype="dir_path",
        description=f"Where to put it. {RELATIVE}; empty is the files folder itself",
    )
    name = Input(
        str, description="Its folder's name. Empty: named after the address, as Git names it"
    )
    branch = Input(
        str, description="The branch or tag to check out. Empty: the repository's own default"
    )
    depth = Input(
        int,
        min=0,
        soft_max=100,
        description="Only this many of the latest commits, for a quicker copy. 0: all history",
    )
    token = token()
    username = username()
    timeout = timeout("Git", 300.0)
    path = Output(str, description="The repository's folder")
    commit = Output(str)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # What a remote says, in its commits and its errors, is its own (untrusted-content.md).
        return [{"kind": "git", "remote": str(values.get("url") or "").strip()}]

    async def run(
        self,
        url: str,
        folder: str,
        name: str,
        branch: str,
        depth: int,
        token: str,
        username: str,
        timeout: float,
    ) -> dict:
        path, commit = await self.ctx.ops.git_clone(
            url,
            folder,
            name,
            branch=branch,
            depth=depth,
            token=token,
            username=username,
            timeout=timeout,
            on_progress=progress(self),
            cause=self.ctx.cause,
        )
        return {"path": str(path), "commit": commit}
