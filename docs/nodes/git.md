# Git

> Status: **Implemented**. The Git pack: reading and changing repositories. How a node is written is [graph/nodes/README.md](../graph/nodes/README.md), and every pack is listed in [packs.md](packs.md).

File › Git's nodes (`nodes/git/`, in the Git category) work on Git repositories through the `git` program, as Run Command would run it ([editors/terminal.md](../editors/terminal.md#nodes)). They work over `engine/jig/git/` and the `git_*` operations, which have no UI yet.

- **Git's own settings work.** Git runs with the engine's environment, so its settings (`user.name`, `user.email`), SSH keys and credential helpers work as they do in a terminal. A repository's own settings never run a program, though ([below](#a-repositorys-own-settings)). The SSH keys JIG keeps are lent by its own agent, and hosts are checked against JIG's known hosts ([architecture/ssh-keys/agent.md](../architecture/ssh-keys/agent.md#what-uses-them)).
- **Git must be installed** where the engine runs (the Docker image has it). A node says so when it isn't.
- **Folder** is the repository's folder, or one in it, relative to the files folder as file nodes' paths are.
- **Porcelain output.** What the nodes read is Git's porcelain output, the same in every version and language.
- **Git never asks for anything.** Where it would wait for a password, a passphrase or a new host's key, the node fails with what Git said.
- **Timeout.** Every node that changes something has a Timeout (300 seconds; 0 waits as long as it takes), Commit and Switch Branch too, for a signing prompt or a filter of the user's that waits. When it stops Git, it says Git took too long.

## Reading a repository

- **Git Status** (Folder → Branch, Commit, Upstream, Ahead, Behind, Clean, Changes, Branches, Root) says:
  - the branch checked out (empty when none is) and its commit;
  - the remote branch it follows, and how many commits each has that the other hasn't (as of the last fetch or pull);
  - whether anything changed, and the local branches.

  Changes is a list of objects, a path each, relative to the repository's top folder (Root). `staged` and `unstaged` say how it changed in what's staged and in the files: `modified`, `added`, `deleted`, `renamed` (with `from`), `copied`, `type changed`, `untracked` or `conflict`, or empty. An untracked folder is one entry, `sub/`.
- **Git Log** (Folder, Revision, Path, Max Count, Since → Commits) gives commits newest first. Each is an object of `hash`, `short`, `author`, `email`, `date` (ISO 8601), `parents`, `subject` and `body`.
  - Revision is a branch, tag or commit, or a range (`main..feature`). Empty is the commit checked out. Before the first commit, the list is empty.
  - Path keeps the commits that changed it.
  - Max Count is 20 (0 for all).
  - Since is a date, or Git's own words (`2 weeks ago`).
- **Git Diff** (Folder, From, To, Path, Context Lines → Diff, Files) gives a unified patch, and Files: an object for each file of `path`, `status`, `added` and `removed` lines (null for a binary file), and `from` for a rename. What it compares:
  - **both empty:** what isn't committed, beside the last commit;
  - **From alone:** from that commit to the files as they are;
  - **To alone:** what that commit changed, a first commit too;
  - **both:** from one to the other.

  New files Git doesn't track aren't in it until committed; Git Status lists them.

Status, Log and Diff only read, so an agent uses them without asking. They aren't cached, since a repository changes between runs. In a repository of 20,000 commits and 5,000 files, Status with 300 changes takes 36 ms, Log of 20 commits 3 ms and of all 20,000 0.14 s, and a Diff of 300 changed files 44 ms.

## Changing a repository

- **Git Clone** (URL, Folder, Name, Branch, Depth, Token, Username, Timeout → Path, Commit) copies a repository into Folder (the files folder when empty) as Name. Empty Name is named after the address, as Git names it. The folder mustn't be there, or must be empty. Branch checks out a branch or tag rather than the default, and Depth fetches only that many recent commits. Progress shows on the node.
- **Git Commit** (Folder, Message, Paths, Author Name, Author Email, Amend, Timeout → Folder, Commit, Committed) commits every change, new and deleted files too, as `git add --all` then `git commit` would. With Paths (a list), it commits only those.
  - **Nothing changed isn't an error:** Commit is empty and Committed off. So a workflow run on a schedule commits only when there's something to.
  - **Author Name and Email** are who it's by and who commits it. Empty, Git's settings say; when they don't either, the node says to give them.
  - **Amend** replaces the last commit, keeping its message when Message is empty.
- **Git Pull** (Folder, Remote, Branch, Mode, Token, Username, Timeout → Folder, Commit, Changed) brings a remote branch's new commits into the branch checked out. Empty Remote and Branch are its upstream's, or else origin and the same name. Mode says what happens when both have moved on:
  - **Fast-Forward Only** (the default) stops with an error saying to pick another;
  - **Merge** makes a merge commit;
  - **Rebase** puts this branch's commits after the remote's.

  A merge or rebase that conflicts is undone (`--abort`), leaving things as they were, and is an error. So a workflow never leaves a repository half merged.
- **Git Push** (Folder, Remote, Branch, Set Upstream, Force, Tags, Token, Username, Timeout → Folder, Remote, Branch, Pushed) sends a branch (empty: the one checked out) to a remote (empty: its upstream's, or origin). Pushed is off when it was up to date.
  - When the remote has commits the branch hasn't, it's an error saying to pull first.
  - **Force** pushes anyway, replacing them, but only if the remote's branch is where it was at the last fetch (`--force-with-lease`).
  - **Set Upstream** (on) makes the remote's branch the one Pull and Status follow.
  - **Tags** sends the annotated tags on the commits pushed.
- **Git Switch Branch** (Folder, Branch, Create, From, Timeout → Folder, Commit, Created) checks a branch out, changing the files to it.
  - A branch only on the remote is checked out as a new one following it.
  - With Create, one that isn't there is made from From (empty: the commit checked out).
  - Uncommitted changes are carried over, unless the branch changes the same files, which is Git's error.

**In order.** Commit, Pull, Push and Switch Branch output their Folder (whole, as Save Text's), as Clone does its Path. So steps linked by it run in order: Pull → Save Text → Commit → Push ([execution/running.md](../graph/execution/running.md#group-output-semantics)).

**Side effects.** The changing nodes declare side effects, so an agent asks first ([ai/tools/approving.md](../ai/tools/approving.md)). Each is logged, and those that change files refresh File Browsers showing the repository.

Any other Git command (tags, stashes, fetch alone, `git init`) is Run Command's, with Folder the repository.

## Signing in and safe names

**Tokens.** For an `https://` remote that needs signing in, Token takes an access token (a GitHub, GitLab or Gitea personal access token). Username goes with it; empty is `x-access-token`, which those take.

- It reaches Git through a credential helper set in Git's environment for the remote's host only (`GIT_CONFIG_*`).
- So it's never on a command line other programs can read, never sent to another host, and never in the log.
- Link Get Environment Variable to it to keep it out of the workflow, as with Secret Headers.

**SSH.** An `ssh://` or `git@host:` remote signs in with the SSH keys JIG keeps, lent through its own `ssh-agent`. A key that names hosts is the only one used for them ([architecture/ssh-keys/agent.md](../architecture/ssh-keys/agent.md#what-uses-them)).

- **Known hosts.** The host must be in JIG's known hosts or the user's own `~/.ssh/known_hosts`. One that isn't fails the node, naming it and the fingerprints it offers, to check and add. A changed host key is refused.
- **Locked keys.** A key that's still locked fails as a locked secret does.
- **In Docker** they work the same, with nothing mounted.
- **The user's own keys.** The engine user's own keys still work for a host JIG keeps no key for: their key files without a passphrase, and their own agent while JIG lends no keys at all.
- **`GIT_SSH_COMMAND`** set in Preferences or the project replaces JIG's SSH options.

## A repository's own settings

A repository keeps settings of its own (its `config`), and Git reads them as it reads the user's. Many name a program Git runs, some on a plain `git status`. A repository can come from anyone (a package's files, a zip extracted, a clone), so every Git the nodes, model downloads and the rest of JIG run turns those off:

- **Always off,** whoever set them: the file system monitor (`core.fsmonitor`), hooks (`core.hooksPath` points nowhere, so neither the repository's hooks nor the user's run), signatures checked as a log is read (`log.showSignature`), `ext::` addresses, and submodules followed by Pull and Switch Branch. Status and Diff compare a submodule's commit, never its files, and Commit's add leaves a repository inside the folder (a submodule or a clone) alone, so its own settings never run: a commit made in it is recorded, and its changed files are not looked at.
- **A working folder that isn't the repository's own is refused.** A repository's `core.worktree` is followed only to the folder holding its own `.git`; one pointing elsewhere would have Switch Branch write there, so Git isn't run.
- **A folder isn't a repository without being one.** A folder holding `HEAD`, `objects/` and `refs/` with no `.git` is taken as a repository only when it's named as one (`safe.bareRepository=explicit`), so Git refuses it.
- **Set by the repository, undone:** the programs its settings name for filters, merge drivers, text conversions, credential helpers, signing, SSH, the editor and pager, a proxy command and a remote's upload and receive programs. Where the user's own settings name one under the same name, theirs is used; otherwise none runs. Log and Diff also never run an external diff or a text conversion (`--no-ext-diff`, `--no-textconv`).
- **The user's own settings are kept:** their credential helpers, a filter such as Git LFS's, their signing program and `GIT_SSH_COMMAND`. Git LFS sends its files from a hook, which doesn't run, so Push, where the user's own settings give LFS's filter, runs `git lfs push` for the branch first, then the push.

Git reads which settings came from the repository (`git config --list --show-scope`) before each command, and passes what undoes them in its environment (`GIT_CONFIG_*`), before a token's helper. Git isn't run when the settings can't all be read (a listing too long to check, one that takes too long or one Git can't read), because what's unread could be a program. A hook a workflow relied on is Run Command's.

**Names that look like options.** A branch, remote, revision or path starting with `-` is refused. The others are passed after `--end-of-options`, so no input can turn into one of Git's options.

## Departures from Blender

Blender has no version control nodes. These follow Git's own commands, one node for each that workflows reach for, as n8n's Git node does.

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Version control | None | Git Status, Log, Diff, Clone, Commit, Pull, Push and Switch Branch; the rest through Run Command | Workflows and agents keep notes, code and settings in repositories |
| Commit | — | Adds and commits in one, every change or the paths given; nothing to commit isn't an error | A scheduled workflow commits what changed, if anything |
| Pull | — | Fast-forward only by default; a conflict is undone | A workflow never leaves a repository half merged |
| A repository's settings | — | Never run a program it names; hooks off | A repository can come from anyone, and reading it mustn't run anything |

## Open questions

- None for now.
