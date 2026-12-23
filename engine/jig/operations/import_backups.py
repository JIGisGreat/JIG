"""What an import writes after its documents: a backup's own parts (chats, projects, calendars,
address books and the database, docs/library/sharing/importing.md#what-only-a-backup-carries), the
window's layout, and the files a package carries (backgrounds, previews, images and scripts)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import chats, layout_file, sharing, storage
from .base import Cause, OperationsBase


class ImportBackupOps(OperationsBase):
    async def _import_rest(
        self,
        c: dict[str, Any],
        found: Any,
        conflict: str,
        clash: dict[tuple[str, str], Any],
        renames: sharing.Renames,
        skipped: list[dict[str, Any]],
        layout: bool,
        keep_automations: bool,
        asked: list[dict[str, Any]],
        moved: Any,
        cause: Cause | None,
    ) -> tuple[int, bool, bool, int, Any, dict[str, list[dict[str, Any]]]]:
        """Write what an import carries besides its documents, once they're written: how many
        chats, whether the database and the layout were, how many images, the scripts placed,
        and what of a backup's own parts was imported."""
        parts: dict[str, list[dict[str, Any]]] = {}
        chat_count, db_done = await self._import_backup_parts(
            c, conflict, clash, found, renames, parts, skipped
        )
        put_layout = bool(layout and c["layout"])
        if put_layout:
            # Its node editors' Live would run what they show as the window loads.
            put, live = (c["layout"], 0) if keep_automations else sharing.without_live(c["layout"])
            layout_file.write(self.paths.layout, put)
            if live:
                asked.append({"kind": "window", "id": "layout", "count": live})
        # The window's background pictures, for the layout, workspaces and area widgets that name
        # them, only under a background's name, never over one here, and only what the name says
        # (`save_picture`); any nothing names are cleared at the next start.
        prefix = f"{sharing.WINDOW_BACKGROUNDS}/"
        for path in found:
            name = path.removeprefix(prefix)
            if path.startswith(prefix) and "/" not in name and sharing.is_background(name):
                sharing.save_picture(found, path, self.paths.backgrounds / name, skipped)
        self._import_previews(found, skipped)
        pictures = self._import_images(found, renames.catalogues)
        # The scripts of the workflows written or here already, not of those skipped.
        passed = {x["id"] for x in skipped}
        taking = {k: d for k, d in c["workflows"].items() if k not in passed}
        scripts = self._import_scripts(found, moved, taking, cause)
        return chat_count, db_done, put_layout, pictures, scripts, parts

    async def _import_backup_parts(
        self,
        c: dict[str, Any],
        conflict: str,
        clash: dict[tuple[str, str], Any],
        found: Any,
        renames: sharing.Renames,
        imported: dict[str, list[dict[str, Any]]],
        skipped: list[dict[str, Any]],
    ) -> tuple[int, bool]:
        """Write what only a backup carries, adding to `imported` and `skipped`. Returns how many
        chats were written and whether the database was."""
        chat_count = 0
        if c["chats"]:
            chat_clash = ("chats", "*") in clash
            with self._db():
                for f in c["chats"].get("folders") or []:
                    if (
                        isinstance(f, dict)
                        and f.get("id")
                        and not await self.chats.folder_exists(str(f["id"]))
                    ):
                        await self.chats.restore_folder(f)
                for chat in c["chats"].get("chats") or []:
                    if not isinstance(chat, dict) or not chat.get("id"):
                        continue
                    chat = renames.document(chat)
                    was = str(chat["id"])
                    if chat_clash and await self.chats.exists(was):
                        if conflict == "skip":
                            continue
                        if conflict == "keep_both":
                            chat["id"] = chats.new_key()
                    await self.chats.restore(chat)
                    name = chat.get("background")
                    if name and (p := f"chats/{was}/{name}") in found:
                        folder = self.chats.files(str(chat["id"]))
                        folder.mkdir(parents=True, exist_ok=True)
                        if storage.picture_in(folder, name) is None and name == Path(name).name:
                            sharing.save_file(found, p, folder / name)
                    chat_count += 1
            if chat_count:
                self.embed_soon()
                imported["chats"] = [{"id": "*", "name": f"{chat_count} chats"}]
        if c["projects"] and (put := self._restore_projects(c["projects"], conflict, renames)):
            imported["projects"] = put
        for top, restore in (
            ("calendars", self._restore_calendars),
            ("contacts", self._restore_contacts),
        ):
            if c[top] and (put := await restore(c[top], conflict, renames)):
                imported[top] = put
        db_done = False
        if c["database"] and c["database"].get("surql"):
            tables = [t for t in c["database"].get("tables") or [] if isinstance(t, str)]
            filled = [t for t in tables if ("database", t) in clash]
            text = str(c["database"]["surql"])
            if filled and conflict == "skip":
                skipped.append(
                    {
                        "id": "database",
                        "name": "The database",
                        "why": "its tables have records here",
                    }
                )
            else:
                with self._db():
                    # One made under SurrealDB 2 is read as 3 reads it, then checked again.
                    if text != (text := await self.database.upgraded(text)):
                        sharing.restorable(text)
                    if filled and conflict == "replace":
                        for t in filled:
                            await self.database.delete_table(t)
                    # The tables here keep their own definitions, so what the backup defines
                    # acts only on the tables it makes.
                    here = {t["name"] for t in await self.database.tables()}
                    keep_both = bool(filled) and conflict != "replace"
                    text = sharing.merged(text, here, ignore=keep_both)
                    await self.database.import_(text)
                db_done = True
                imported["database"] = [{"id": t, "name": t} for t in tables]

        return chat_count, db_done
