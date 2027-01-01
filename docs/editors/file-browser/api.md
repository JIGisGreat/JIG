# API

> Status: Implemented.

The File Browser and its previews talk to the engine through these endpoints. The file nodes run the same operations ([File nodes](nodes.md)).

## Endpoints

| Endpoint | Does |
|---|---|
| `GET /api/files?path=&show=&types=&exclude_types=&hidden=&recursive=&offset=&limit=` | A folder's metadata and a page of its entries, `{folder, entries, offset, total}` (the files folder when `path` is empty; it's made the first time), filtered as Load Folder filters ([nodes.md](nodes.md)), so `types=all` keeps every type (and `exclude_types` with it is an error, unless `show=folders`): from `offset`, at most `limit` (1,000 unless given, as Load Folder's Limit; 0 for all), and `total`, how many there are. The order is the same from page to page while the folder is unchanged: folders first, then names as people read them ([browsing.md](browsing.md#big-folders)) |
| `GET /api/files/info?path=&count=` | Metadata, with `exists`; with `count`, how much is inside a folder |
| `GET /api/files/places` | The System places and the files folder |
| `GET /api/files/archives` | `{formats: [{id, label}], extensions}`: what Compress makes and the names Extract is offered for |
| `GET /api/files/text?path=`, `PUT /api/files/text` | Read a text file; write one (`{path, text, overwrite}`) |
| `GET /api/files/raw?path=&sha256=`, `PUT /api/files/raw?path=&overwrite=&number=&expect=` | A file's bytes (previews), in the byte ranges asked for (`Range`), so a video or recording plays as it loads and seeks, or with `sha256` read whole and sent with their hash (`X-SHA256`), as an editor's undo keeps them; shown only if it's a PNG, JPEG, GIF, WebP, AVIF or BMP and otherwise downloaded ([deployment/access.md](../../architecture/deployment/access.md#access)); upload (the body is the file; `number` numbers a name that's taken, as a widget's Image and File Fields do; `expect`, the SHA-256 the file must still have, refuses with 409 `changed` when it doesn't, as an editor's undo writes back; gives the `sha256` written) |
| `GET /api/files/hash?path=&algorithm=` | A file's hash, Hash File's (`sha256` unless asked) |
| `GET /api/files/pdf?path=`, `GET /api/files/pdf/page?path=&page=&size=` | What a PDF is, as PDF Info reads it; a page as a PNG `size` pixels (16 to 2,048) on its longer side, not kept, for [thumbnails and the sidebar](previews.md#pdfs) (the editor adds the file's time to the address, so a copy kept is never stale). One that needs a password is a 400 with `wrong_passphrase` |
| `GET /api/media/thumbnail?path=&size=` | A video's frame as a JPEG `size` pixels (16 to 1,024) on its longer side, never larger than the video, not kept, for [thumbnails](previews.md#videos); a 400 for a file with no video |
| `GET /api/geometry/thumbnail?path=&size=`, `PUT /api/geometry/thumbnail?path=&size=` | A 3D file's [thumbnail](previews.md#3d-files) `size` pixels (16 to 1,024) square, as a PNG the editor drew and the engine kept for the file as it is, or a 204 when it isn't drawn yet; keep one (the body, a PNG of at most 4 MB) |
| `POST /api/speech/note?folder=` | Save the body, a recording, as a [voice note](previews.md#voice-notes) in `folder` (the files folder when empty): `{sound, transcript, text}` |
| `POST /api/files/copy`, `POST /api/files/move` | `{path, folder, name, overwrite}` |
| `POST /api/files/folder`, `DELETE /api/files?path=&contents=&permanently=` | Make a folder; delete: into JIG's trash, giving `{path, trash}` (the item), or with `permanently` for good. What can only be deleted for good is a 409 with the code `confirm` ([trash.md](trash.md#into-the-trash)) |
| `POST /api/files/delete` | Several at once, `{paths, contents, permanently}`, logged and announced once: `{deleted, items, for_good, failed}`, the last two `{path, error}` for each left. One inside another goes with it |
| `GET /api/files/trash`, `POST /api/files/trash/restore`, `POST /api/files/trash/delete`, `DELETE /api/files/trash` | The trash: `{items, kept_days}`; restore `{ids}`, giving `{paths}`; delete `{ids}` for good; empty it ([trash.md](trash.md#operations-and-nodes)) |
| `POST /api/files/compress`, `/extract`, `/encrypt`, `/decrypt` | Compress `{path, more, format, folder, name, overwrite}` (`more`, more paths for the same archive), the others `{path, passphrase, folder, name, overwrite}`, as the nodes take them (Extract has no `name`, and only Encrypt and Decrypt read `passphrase`); each gives `{path}`, Extract `contents` too. A taken name is a 409 with the code `taken` and its `path`, a wrong passphrase a 400 with `wrong_passphrase` |

Uploading has no node: it brings bytes from the user's computer, which a run doesn't have; Copy File or Folder brings in files already on disk.
