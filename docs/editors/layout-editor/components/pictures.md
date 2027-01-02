# Pictures

> Status: Implemented.

Picking a picture, a background picture's Dim and Blur, and an Image's settings.

## Pictures

**Picking one.** An **Image**'s Source, a Video's Poster and every **Background**'s Picture (a component's, a widget's, a Page's, a template's) are picked with the file dialog's **Files** or **Resources**, the images kept as resources ([graph/images/image-values.md](../../../graph/images/image-values.md#images-as-resources)). Or they're typed: a path in the files folder, or, for an Image or a Poster, a web address.

**A resource is kept by its reference** (`image:<id>`), so renaming it or filing it in another catalogue leaves it shown. The field shows it by its name; typing there replaces it with what's typed. A layout naming one is among its [users](../../resource-manager.md#users), and a page published with one carries a copy of the picture in its site ([library/sites/publishing.md](../../../library/sites/publishing.md#pictures)).

**Dim and Blur.** A **Background**'s Picture, a component's or a layout's own, has these two settings under it, then its Picture Size, Picture Position, Repeat and Attachment ([layout.md](../layout.md#background)):

- **Dim** (0 to 100 %, none at first) fades it into the page's own colour, as an editor's background fades into the editor's ([window/backgrounds.md](../../window/backgrounds.md)), so what's over it reads.
- **Blur** (0 to 40 pixels) softens it within its edges and corners, under what's inside.

Both are plain CSS, so a published page carries them with nothing else: `picture-look.ts` draws a layer of the page's colour over the picture, and sets `--picture-blur`, which `styles/utilities/background.css` blurs it by, from a layer behind what's inside. A Page drawn in a Web Template takes its own Dim and Blur for its own picture (none where it sets none), never its template's; a page with another Background leaves the template's showing.

**An Image's own settings:**

- **Alt Text:** what it shows, in words, read to those who can't see it and published as its `alt`. Left empty, the picture is taken as only for its look, and a screen reader passes over it.
- **Opacity** (100% at first) lets what's behind it through.
- **Blur** (0 to 40 pixels) softens it within its box, not spreading past it.

These are a background's Dim and Blur, drawn by the same code ([window/backgrounds.md](../../window/backgrounds.md)), with Opacity in place of Dim, since an Image is over a page rather than over an editor's colour.
