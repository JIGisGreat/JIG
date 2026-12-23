"""Git (docs/nodes/git.md): reading a repository and changing it, over `git/`. Only the
Git nodes use them for now; a change is logged, and one that changes files announces the
repository's folder so browsers showing it refresh."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import git, web
from .base import Cause, Invalid, OperationsBase, Unavailable, describe, user

Progress = Callable[[float | None, str], None] | None


class GitOps(OperationsBase):
    def _repository(self, folder: str | Path, cause: Cause | None = None) -> Path:
        """A repository's folder, or one in it: relative to the files folder, empty the files
        folder itself."""
        path = self._folder(folder) or self.paths.files
        self._keep_out(cause, path, holding=True)
        if not path.is_dir():
            raise Invalid("there's no folder {path}", path=repr(str(path)))
        return path

    async def _git(self, fn: Any, *args: Any, **kw: Any) -> Any:
        try:
            return await fn(*args, **kw)
        except git.SshRefused as e:
            raise await self._git_refused(e) from e
        except git.Invalid as e:
            raise Invalid(str(e)) from e
        except git.GitError as e:
            raise Unavailable(str(e)) from e

    def _files(self, folder: Path, cause: Cause | None) -> None:
        """Git wrote in `folder` (`_writing` around it): browsers showing it refresh."""
        self._changed(
            "files", paths=[str(folder.parent), str(folder)], by=describe(cause or user())
        )

    # ── Reading ──────────────────────────────────────────────────────────────

    async def git_status(self, folder: str = "", cause: Cause | None = None) -> dict[str, Any]:
        return await self._git(git.status, self._repository(folder, cause), self._program_env())

    async def git_log(
        self,
        folder: str = "",
        revision: str = "",
        path: str = "",
        count: int = 20,
        since: str = "",
        cause: Cause | None = None,
    ) -> list[dict[str, Any]]:
        repo = self._repository(folder, cause)
        return await self._git(git.log, repo, self._program_env(), revision, path, count, since)

    async def git_diff(
        self,
        folder: str = "",
        old: str = "",
        new: str = "",
        path: str = "",
        context: int = 3,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        repo = self._repository(folder, cause)
        return await self._git(git.diff, repo, self._program_env(), old, new, path, context)

    # ── Changing ─────────────────────────────────────────────────────────────

    async def git_clone(
        self,
        url: str,
        folder: str = "",
        name: str = "",
        *,
        branch: str = "",
        depth: int = 0,
        token: str = "",
        username: str = "",
        timeout: float = 0,
        on_progress: Progress = None,
        cause: Cause | None = None,
    ) -> tuple[Path, str]:
        """Clone a repository into `folder` (default: the files folder) as `name` (default:
        named after the address). Returns its folder and the commit checked out."""
        parent = self._folder(folder) or self.paths.files
        self._keep_out(cause, parent / name if name.strip() else parent)
        env = self._program_env()
        try:
            with self._writing(cause, parent):
                target = await self._git(
                    git.clone,
                    url,
                    parent,
                    name,
                    env,
                    branch=branch,
                    depth=depth,
                    token=token,
                    username=username,
                    timeout=timeout,
                    on_progress=on_progress,
                    ssh=self._git_ssh_for(env),
                )
        finally:
            self._changed("files", paths=[str(parent)], by=describe(cause or user()))
        commit = await self._git(git.head, target, env)
        self._done(f"Cloned {web.shown(url)} into {target}", cause)
        self._join_made(cause, paths=[target])
        return target, commit

    async def git_commit(
        self,
        folder: str,
        message: str,
        paths: list[str] | None = None,
        author_name: str = "",
        author_email: str = "",
        amend: bool = False,
        cause: Cause | None = None,
        timeout: float = 0,
    ) -> str:
        """Commit every change, or those to `paths`. Returns the commit, or empty when there was
        nothing to commit."""
        repo = self._repository(folder, cause)
        commit = await self._git(
            git.commit,
            repo,
            self._program_env(),
            message,
            paths,
            author_name,
            author_email,
            amend,
            timeout=timeout,
        )
        if commit:
            subject = message.strip().splitlines()[0] if message.strip() else ""
            verb = "Amended" if amend else "Committed"
            self._done(f"{verb} {commit[:7]} “{subject}” in {repo}", cause)
        return commit

    async def git_pull(
        self,
        folder: str = "",
        *,
        remote: str = "",
        branch: str = "",
        mode: str = "fast_forward",
        token: str = "",
        username: str = "",
        timeout: float = 0,
        on_progress: Progress = None,
        cause: Cause | None = None,
    ) -> tuple[str, str]:
        """Pull into the branch checked out. Returns the commit before and after."""
        repo = self._repository(folder, cause)
        env = self._program_env()
        try:
            with self._writing(cause, repo):
                before, after = await self._git(
                    git.pull,
                    repo,
                    env,
                    remote=remote,
                    branch=branch,
                    mode=mode,
                    token=token,
                    username=username,
                    timeout=timeout,
                    on_progress=on_progress,
                    ssh=self._git_ssh_for(env),
                )
        finally:
            self._files(repo, cause)
        if before != after:
            self._done(f"Pulled {repo} from {before[:7] or 'nothing'} to {after[:7]}", cause)
        return before, after

    async def git_push(
        self,
        folder: str = "",
        *,
        remote: str = "",
        branch: str = "",
        set_upstream: bool = True,
        force: bool = False,
        tags: bool = False,
        token: str = "",
        username: str = "",
        timeout: float = 0,
        on_progress: Progress = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        repo = self._repository(folder, cause)
        env = self._program_env()
        result = await self._git(
            git.push,
            repo,
            env,
            remote=remote,
            branch=branch,
            set_upstream=set_upstream,
            force=force,
            tags=tags,
            token=token,
            username=username,
            timeout=timeout,
            on_progress=on_progress,
            ssh=self._git_ssh_for(env),
        )
        if result["pushed"]:
            forced = " (forced)" if force else ""
            self._done(f"Pushed {result['branch']} of {repo} to {result['remote']}{forced}", cause)
        return result

    async def git_switch(
        self,
        folder: str,
        branch: str,
        create: bool = False,
        start: str = "",
        cause: Cause | None = None,
        timeout: float = 0,
    ) -> tuple[bool, str]:
        """Check out a branch, made first with `create` when it isn't there. Returns whether it
        was made and its commit."""
        repo = self._repository(folder, cause)
        env = self._program_env()
        try:
            with self._writing(cause, repo):
                made = await self._git(
                    git.switch, repo, env, branch, create=create, start=start, timeout=timeout
                )
        finally:
            self._files(repo, cause)
        self._done(f"{'Made and switched to' if made else 'Switched to'} {branch} in {repo}", cause)
        return made, await self._git(git.head, repo, env)
