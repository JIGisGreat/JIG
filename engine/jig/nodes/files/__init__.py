"""File nodes (docs/editors/file-browser/nodes.md): the same operations as the File Browser and
the Text Editor (`self.ctx.ops`, docs/architecture/operations/README.md), so a workflow and the UI
resolve and change files the same way.

Paths may be relative, taken from the files folder
(docs/architecture/deployment/running.md#files-and-storage), or absolute; `~` works. Nodes that take
a Folder and a File join them, and either may be empty or the whole path.

Nodes that read aren't cached (files change between runs). Nodes that change files declare their
side effects and output the path they changed, so they can be linked toward the Group Output,
which is what makes them run (docs/PHILOSOPHY.md#graph-principles, principle 4)."""

from . import archive, manage, read, save, trash

MODULES = (read, save, manage, trash, archive)
