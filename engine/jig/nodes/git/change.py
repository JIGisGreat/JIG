"""Git Commit, Git Pull, Git Push and Git Switch Branch."""

from typing import Any

from ... import git
from ...node import Input, Node, Output, node
from ..common import progress, timeout
from .inputs import REMOTE, folder, folder_out, token, username


@node(
    "git.commit",
    label="Git Commit",
    category="Git",
    side_effects="Commits to a Git repository",
    icon="lucide:git-commit-vertical",
    search=("save", "snapshot", "add", "stage", "repository", "repo"),
)
class GitCommit(Node):
    """Commit changes to a Git repository: every change, new and deleted files too, or only those
    to Paths. Outputs its folder, to link to the next step's, the commit, and Committed off with
    an empty Commit when nothing had changed, which isn't an error."""

    folder = folder()
    message = Input(
        str,
        multiline=True,
        description="What the commit changes: a first line of about 50 characters, then a "
        "blank line and more if needed",
    )
    paths = Input(
        "json",
        default=[],
        description="Only these files and folders, a list of paths relative to Folder. Empty: "
        "every change",
    )
    author_name = Input(str, description="Who it's by. Empty: user.name in Git's settings")
    author_email = Input(str, description="Their email. Empty: user.email in Git's settings")
    amend = Input(
        bool,
        description="Replace the last commit with one including these changes, and Message if "
        "it's given, rather than adding one. Not for a commit already pushed",
    )
    timeout = timeout("Git", 300.0)
    folder_out = folder_out()
    commit = Output(str, description="The commit's hash. Empty when nothing was committed")
    committed = Output(bool)

    async def run(
        self,
        folder: str,
        message: str,
        paths: Any,
        author_name: str,
        author_email: str,
        amend: bool,
        timeout: float,
    ) -> dict:
        if paths in (None, ""):
            paths = []
        elif not isinstance(paths, list):
            paths = [paths]
        commit = await self.ctx.ops.git_commit(
            folder,
            message,
            paths,
            author_name,
            author_email,
            amend,
            self.ctx.cause,
            timeout=timeout,
        )
        return {"folder": str(self.ctx.path(folder)), "commit": commit, "committed": bool(commit)}


@node(
    "git.pull",
    label="Git Pull",
    category="Git",
    side_effects="Changes a repository's files",
    icon="lucide:arrow-down-to-line",
    slow=True,
    search=("fetch", "update", "sync", "merge", "rebase", "repository", "repo"),
)
class GitPull(Node):
    """Bring a remote branch's new commits into the branch checked out, and its files up to
    date, its progress on the node. Mode says what to do when both have new commits: Fast-Forward
    Only stops with an error, Merge makes a merge commit, Rebase puts this branch's commits after
    the remote's. A merge or rebase that conflicts is undone, leaving things as they were, and is
    an error. Outputs its folder, to link to the next step's, the commit checked out and whether
    it changed."""

    folder = folder()
    remote = Input(str, description=REMOTE)
    branch = Input(str, description="The remote's branch. Empty: the branch's upstream's")
    mode = Input(
        "enum",
        options=git.PULL_MODES,
        default="fast_forward",
        description="When both have new commits: fast_forward stops, merge or rebase",
    )
    token = token()
    username = username()
    timeout = timeout("Git", 300.0)
    folder_out = folder_out()
    commit = Output(str)
    changed = Output(bool, description="Whether new commits came in")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # What a remote says, in its commits and its errors, is its own (untrusted-content.md).
        return [{"kind": "git", "remote": str(values.get("remote") or "").strip() or "origin"}]

    async def run(
        self,
        folder: str,
        remote: str,
        branch: str,
        mode: str,
        token: str,
        username: str,
        timeout: float,
    ) -> dict:
        before, after = await self.ctx.ops.git_pull(
            folder,
            remote=remote,
            branch=branch,
            mode=mode,
            token=token,
            username=username,
            timeout=timeout,
            on_progress=progress(self),
            cause=self.ctx.cause,
        )
        return {"folder": str(self.ctx.path(folder)), "commit": after, "changed": before != after}


@node(
    "git.push",
    label="Git Push",
    category="Git",
    side_effects="Sends commits to a remote repository",
    icon="lucide:arrow-up-from-line",
    slow=True,
    search=("upload", "publish", "sync", "repository", "repo", "github"),
)
class GitPush(Node):
    """Send a branch's commits to a remote repository, its progress on the node. When the
    remote's branch has commits this one hasn't, it stops with an error unless Force is on.
    Outputs its folder, the remote and branch, and whether anything was sent (off when it was up
    to date)."""

    folder = folder()
    remote = Input(str, description=REMOTE)
    branch = Input(str, description="The branch to push. Empty: the one checked out")
    set_upstream = Input(
        bool,
        default=True,
        description="Make the remote's branch this one's upstream, which Pull and Status use",
    )
    force = Input(
        bool,
        description="Replace the remote's branch even when it has commits this one hasn't, which "
        "are lost there; only if it's where it was at the last pull or fetch",
    )
    tags = Input(bool, description="Also send the annotated tags on the commits sent")
    token = token()
    username = username()
    timeout = timeout("Git", 300.0)
    folder_out = folder_out()
    remote_out = Output(str, id="remote")
    branch_out = Output(str, id="branch")
    pushed = Output(bool, description="Whether anything was sent")

    async def run(
        self,
        folder: str,
        remote: str,
        branch: str,
        set_upstream: bool,
        force: bool,
        tags: bool,
        token: str,
        username: str,
        timeout: float,
    ) -> dict:
        result = await self.ctx.ops.git_push(
            folder,
            remote=remote,
            branch=branch,
            set_upstream=set_upstream,
            force=force,
            tags=tags,
            token=token,
            username=username,
            timeout=timeout,
            on_progress=progress(self),
            cause=self.ctx.cause,
        )
        return {"folder": str(self.ctx.path(folder)), **result}


@node(
    "git.switch",
    label="Git Switch Branch",
    category="Git",
    side_effects="Changes a repository's files",
    icon="lucide:git-branch-plus",
    search=("checkout", "branch", "create branch", "new branch", "repository", "repo"),
)
class GitSwitchBranch(Node):
    """Check out a branch of a Git repository, changing its files to the branch's. A branch only
    on the remote is checked out as a new one following it. With Create, a branch that isn't
    there is made first, from From. Changes not committed are carried over, unless the branch
    changes the same files, which is an error. Outputs its folder, the branch's commit and
    whether it was made."""

    folder = folder()
    branch = Input(str, description="The branch's name")
    create = Input(bool, description="Make the branch when it isn't there")
    start = Input(
        str,
        id="from",
        name="From",
        description="With Create: where the new branch starts, a branch, tag or commit's hash. "
        "Empty: the commit checked out",
    )
    timeout = timeout("Git", 300.0)
    folder_out = folder_out()
    commit = Output(str)
    created = Output(bool, description="Whether the branch was made")

    async def run(
        self, folder: str, branch: str, create: bool, timeout: float, **values: str
    ) -> dict:
        made, commit = await self.ctx.ops.git_switch(
            folder, branch, create, values["from"], self.ctx.cause, timeout=timeout
        )
        return {"folder": str(self.ctx.path(folder)), "commit": commit, "created": made}
