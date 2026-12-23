# Sites editor

> Status: Implemented: a site's Pages, as a tree of subpages in their Order, its posts, tags and post types, its web templates and settings, each change an operation with a node; New Simple Site and the Sites workspace.

Blender has nothing like the Sites editor, so it follows **WordPress**'s Pages and Posts screens, lighter ([window/editor-types.md](../window/editor-types.md)). What a site is, how pages are drawn and served, and the nodes are in [library/sites](../../library/sites/README.md).

The editor says what a site is made of where it's made ([library/sites](../../library/sites/building-a-site.md#the-model)): a **site** with its settings (the Settings view); **pages and posts** (the Pages, Posts and Tags views); the **web templates** (the Templates view) its Pages, posts and tag pages are drawn in, with **slots** where each one's own content goes; and **widgets** for a header, footer or menu, placed in them.

The Settings view's Pages section says it in a sentence: *pages, posts and tag pages are drawn in a web template, whose slots show where each one's own content goes; a header, footer or menu is a widget placed in it.* A web template's Layout tab lists what each kind of template is given, and a Page's row names the template it was drawn in. A web template is made with Add › Web Template, or the Layout Editor's Layout › New Web Template, and it flows ([layout-editor](../layout-editor/the-editor.md#making-a-layout)).

## Its pages

- [The editor](the-editor.md): starting a site and the Sites workspace, the header, toolbar and sidebar, the five views, renaming in place, the keys, and the nodes.
- [The list and the sidebar](list-and-sidebar.md): the Pages and Posts lists, their dates, statuses and marks, publishing and unpublishing, the tree of subpages, Pages' Order, and the Page tab.
- [Writing a post and undo](writing-and-undo.md): writing a post's title and body in place of the list, New Post, and what undo puts back.
- [Settings and post types](settings.md): the site's fields in tabs of cards, its icon and share image, the menu, post types and tag templates.

## Departures from WordPress

| Behaviour | WordPress | JIG | Why |
|---|---|---|---|
| Visibility | Public, Private, Password Protected | Public or Unlisted | A static site can't check who's reading; the public server holds no secret |
| Tag pages | Tags, a taxonomy of the posts | A Tags view, a row per tag with its page, counts and templates | A tag's page is published as a file; it's what the posts' tags make, so a tag is listed with what it makes |
| Custom post types | Registered by a plugin or theme in code, each its own admin menu | Set in Settings, each a list under Posts in the toolbar | A stream of posts is the user's to make, without code |
| Settings | Several screens (General, Reading, Permalinks) | One page in four tabs of cards | A site's few settings read best together |
| Templates | Edited in place in the Site Editor | Listed, opened in the Layout Editor | One editor for every layout, as for widgets and documents |
| Writing | The block editor, its own page | Markdown in place of the list, the fields in the sidebar | A post is a record its template draws; the body is Markdown, as an agent writes it |
| Saving a draft | Save Draft, and autosave | Every change sent as typing settles, an undo step | As every record editor in JIG |
| Changing the theme | Every page shows it at once | Pages marked behind, and Publish Again | A page is drawn once, when published |
| Page parents | Set in a page's Page Attributes, listed indented under their parents in one flat table | A tree that folds, as the Outliner's, set from the sidebar's Parent or Move Under | A site of many Pages reads best folded; the window's other trees fold the same way |
| Page order | A number in Page Attributes; dragging needs a plugin | An Order in the sidebar, or a Page dragged among its siblings | Dragging is how the window's other lists are put in order |
| Trash | Deleted posts and pages kept 30 days | A draft deleted at once; undo puts it back | Undo is JIG's way back; a published post or Page is unpublished first |
