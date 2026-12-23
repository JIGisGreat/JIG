"""Git Status, Git Log and Git Diff."""

from ...node import Input, Node, Output, node
from .inputs import folder

REVISION = "a branch, a tag or a commit's hash"


@node(
    "git.status",
    label="Git Status",
    category="Git",
    cache=False,
    icon="lucide:git-branch",
    search=("repository", "repo", "changes", "branch", "modified", "untracked"),
)
class GitStatus(Node):
    """A Git repository's state: the branch checked out and its commit, its upstream and how many
    commits it's ahead of it and behind, the local branches, and what has changed since the last
    commit. Changes is a list with an object for each path (relative to the repository's top
    folder, Root): staged and unstaged say how it changed in what's staged for the next commit
    and in the files: modified, added, deleted, renamed (with from, its old path), copied, type
    changed, untracked or conflict; empty when it hasn't. Upstream and Ahead and Behind count
    from the last fetch or pull."""

    folder = folder()
    branch = Output(str, description="The branch checked out. Empty when none is (detached)")
    commit = Output(
        str, description="The commit checked out, its full hash. Empty before the first"
    )
    upstream = Output(str, description="The remote branch it follows, such as origin/main")
    ahead = Output(int, description="Commits on the branch that its upstream hasn't")
    behind = Output(int, description="Commits on its upstream that the branch hasn't")
    clean = Output(bool, description="Whether nothing has changed since the last commit")
    changes = Output("json")
    branches = Output("json", description="The local branches' names")
    root = Output(str, description="The repository's top folder")

    async def run(self, folder: str) -> dict:
        found = await self.ctx.ops.git_status(folder, self.ctx.cause)
        return {**found, "clean": not found["changes"]}


@node(
    "git.log",
    label="Git Log",
    category="Git",
    cache=False,
    icon="lucide:git-commit-horizontal",
    search=("history", "commits", "repository", "repo"),
)
class GitLog(Node):
    """A Git repository's commits, newest first. Commits is a list with an object for each:
    hash, short (its short hash), author, email, date (ISO 8601), parents (their hashes), subject
    (the message's first line) and body (the rest)."""

    folder = folder()
    revision = Input(
        str,
        description=f"Whose history: {REVISION}, or a range such as main..feature (what feature "
        "has that main hasn't). Empty: the commit checked out",
    )
    path = Input(
        str,
        description="Only commits that changed this file or folder, relative to Folder. Empty: all",
    )
    max_count = Input(int, default=20, min=0, soft_max=500, description="At most. 0: every one")
    since = Input(
        str,
        subtype="date",
        description="Only commits after this date and time (ISO 8601, or as Git takes it: "
        "2 weeks ago). Empty: from the first",
    )
    commits = Output("json")

    async def run(self, folder: str, revision: str, path: str, max_count: int, since: str) -> dict:
        found = await self.ctx.ops.git_log(folder, revision, path, max_count, since, self.ctx.cause)
        return {"commits": found}


@node(
    "git.diff",
    label="Git Diff",
    category="Git",
    cache=False,
    icon="lucide:file-diff",
    search=("changes", "patch", "compare", "repository", "repo"),
)
class GitDiff(Node):
    """What changed in a Git repository, as a patch (Diff, Git's unified diff) and file by file
    (Files, a list of objects of path, status, added and removed lines, and from for a renamed
    file's old path; added and removed are null for a binary file). With From and To empty it's
    what isn't committed yet beside the last commit, but not new files Git doesn't track yet,
    which Git Status lists. From alone compares that commit with the files as they are; To alone
    is what that commit changed; both compare the two."""

    folder = folder()
    old = Input(
        str,
        id="from",
        name="From",
        description=f"The older side: {REVISION}. Empty: the last commit, or with To, the "
        "commit before it",
    )
    new = Input(
        str,
        id="to",
        name="To",
        description=f"The newer side: {REVISION}. Empty: the files as they are",
    )
    path = Input(str, description="Only this file or folder, relative to Folder. Empty: everything")
    context = Input(
        int,
        default=3,
        min=0,
        soft_max=20,
        name="Context Lines",
        description="Unchanged lines shown round each change",
    )
    diff = Output(str)
    files = Output("json")

    async def run(self, folder: str, to: str, path: str, context: int, **values: str) -> dict:
        # From is a word Python keeps for itself.
        return await self.ctx.ops.git_diff(
            folder, values["from"], to, path, context, self.ctx.cause
        )
