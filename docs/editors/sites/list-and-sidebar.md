# The list and the sidebar

> Status: Implemented.

This page covers the Pages and Posts lists: their rows, dates, statuses and marks, opening and publishing a row, the tree of subpages, Pages' Order, their languages, and the sidebar's Page tab.

## The list

Pages and Posts are each a list (`site-rows.ts`): a row for each page, post, index page, draft Page and redirect the view holds, with its title, address, status, what it's **Drawn In** (a Page's web template, or No template; a post's web template) and its date (a post's own, a page's when it was published).

- **The title keeps its room** (at least 8rem): in a narrow area the address and Drawn In columns give way first, each cut short with an ellipsis.
- **A Page's title is its layout's name as the Layout Editor has it**, its unsaved rename too.
- **Pages has an Order column**, each Page's [Order](#order), blank for 0.
- **Columns are resized** at their headings' edges, as the File Browser's are. Each view's widths (Pages, Posts, Tags and Templates) are kept in the area, so they stay as left.
- **Empty,** each view says what makes its first: New Page (C) in Pages, New Post (C) in Posts; with a search, that nothing matches.

**Dates.** A date is the day in the viewer's own time zone, in the app's date format, as the sidebar says it. So a post written at 10:53 PM on 2 December is 2 December, not the 3rd in UTC where it's kept. Rows are sorted by the moment. The published page's own date, and the feeds', are kept in UTC, since a static page can't know its reader's.

**Sorting and selecting.** By Order by default: Pages by their Order then title, posts the latest first. A heading sorts by its column, and View › Sort By by Order and kind too. Rows are selected as every list's are ([window/area-header.md](../window/area-header.md#selecting-many)), several at once for what acts on them.

**A long list** (60 rows or more, the Templates view's too) draws only the rows in view and a margin past it, the rest kept as space as tall as it would be. So a site of 300 Pages and 500 posts switches views in under a tenth of a second. The row selected, by J and K, a click, or New Page and New Post, is scrolled into view.

**Statuses:** Published; **Unlisted**, published for whoever has the link ([library/sites](../../library/sites/publishing.md#visibility)); Draft, a post not yet published or a Page of the site's ([library/sites](../../library/sites/a-site.md#a-sites-pages)); Scheduled; and Redirect, an address a page moved from.

**Marks** beside the status say:

- a post was **changed** since it was published (Publish Changes draws it again);
- a page is **behind**: drawn from a layout, theme or template that's changed since (Publish Again draws it as they are now);
- what's **shown but not usable when published**: its [Still](../../library/sites/forms.md#what-a-visitor-can-use), named in the tooltip, and in the sidebar with a link to that section. A published page has no workflows behind it, so these show how they start; Forms, Search and link Buttons still work;
- a redirect **leads nowhere**: the page it leads to isn't published. It's kept, as a link out in the world may name it ([library/sites](../../library/sites/publishing.md#unpublishing-and-moving));
- its layout (a post's, its template) has **unsaved** changes in the Layout Editor, which publishing saves first ([library/sites](../../library/sites/publishing.md#publishing-a-page)).

**Opening a row.** **Double-click**, or Enter, on a post to [write it](writing-and-undo.md). On a page or a draft Page, it opens its layout in the Layout Editor, where a Page is changed.

**Publishing:**

- **Publish**, on a draft Page, publishes it at its address, asking first over a page that's there.
- **Publish a Page…** publishes one of the site's Pages, or one of no site's, at an address. It opens with the Page of the row selected and its address (its draft's, or where it's published), else the first. Over another Page it says which it replaces, and that it's kept as a draft; over a post's page, a tag page or an index page it says why it can't, and Publish is off ([library/sites](../../library/sites/publishing.md#addresses)). An address is compared as the engine does, ignoring case.
- Each saves its unsaved changes, and its web template's, first, as Publish Again and Publish Post save a page's layout or a post's template.
- A Page of another site isn't offered, and the engine refuses it.

**Unpublish…** asks first, and is offered only for what's published: never a draft. A post becomes a draft, its record kept; a page or a redirect is removed. A tag page, in the Tags view, can't be unpublished or moved: it's there while its tag's posts are. Nor can an index page, which is there while its post type has an Index Template.

**Delete Page…** deletes the draft Pages selected with their layouts, asking first; undo puts each back where it was ([library/sites](../../library/sites/a-site.md#a-sites-pages)). A published Page is unpublished first.

### The tree

**Pages is a tree.** Each [subpage](../../library/sites/a-site.md#subpages) is under its parent Page's row, moved along by a level, as the Outliner nests what's inside.

- A row with subpages has an arrow that folds them away or shows them; Shift+click does every level under it too, as the Outliner's does.
- Left and Right fold and show the row selected.
- What's folded is the area's view state, kept for each site.
- Siblings keep the list's order, so a heading's sort sorts each level, and Order sorts them by their [Order](#order).
- Posts, tag and index pages, and redirects are never under a Page.

**Drawn as the list is.** The tree is flattened into the rows shown, so a long one still draws only what's in view, and selecting, J and K, Shift's ranges and A work over the rows shown. A **search** shows each match with every row above it, unfolded, so it's seen where it is. A Page whose parent isn't listed is at the top.

**Putting one under another:** the Page tab's **Parent** (every other Page of the site but those under it, or None, at the top); the right-click's **Move Under**, the same in a menu; and **New Subpage**, a new Page under the one right-clicked, its address under its parent's. Each is Set Page's Parent, an undo step, moving the Page and what's under it ([library/sites](../../library/sites/a-site.md#subpages)). A drag sets a Page's [Order](#order), never its parent.

### Order

**A Page's Order** ([library/sites](../../library/sites/a-site.md#order)) says where it comes among its siblings: in the list and its tree, and in the site's Pages menu when it has no Menu of its own.

- **Dragged** onto the top or bottom half of another Page's row under the same parent, it goes before or after it, a line showing where. The siblings are numbered 1, 2, 3 in their new order, and only those whose number changed are set: Set Page Order, one undo step. The list sorts by Order as it drops, so the Page stays where it was put.
- **Typed** in the Page tab's **Order**, a whole number, set once typing settles; lower comes first, and Pages with the same Order go by title.
- A drag onto a Page of another parent, a post or a redirect isn't taken: Move Under or Parent changes a Page's parent.

**At scale:** with 300 Pages in a tree four levels deep, Templates to Pages settles in about 0.1 s, as the flat list did. Folding a top Page with 74 under it, or showing them again, takes under 0.1 s. A search for a Page three levels down, shown with its three above it, takes about 50 ms.

### Languages

**In a site of more than one language** ([library/sites](../../library/sites/languages.md)), each row shows its language as a small badge beside its title (`FR`: the tag's language alone, or the whole tag where two of the site's share one, `PT-BR`), its name in its own language in the tooltip: a page's is where it's published, a draft's or a post's not yet published the language it's in.

- **The title still keeps its room**: at least 11rem here, the badge inside it.
- **New Translation** selects the new row, clearing a search or a language filter that would hide it, and a toast says to rename and translate it, with **Rename** and **Open in Layout Editor** (a post's: **Write**).
- **Move…** on a translation, typed without its language's prefix, says where it'll go ("It goes to /fr/a-propos/"). Undo and redo move it between the addresses the engine placed it at.
- **The header's filter** has **Language**: Every Language at first, or one of the site's, which narrows Pages and Posts to its rows. Pages' tree stays whole, as a Page's parent is in its own language. The filter is kept in the area.
- **The Page tab** of a Page or a post has **Language**, one of the site's, those its group has already greyed, and **Translation Of**, the original it's a translation of, or None. Each is a Set Translation and an undo step. A published one's Language is greyed, as it's where it's published; Translation Of is greyed for one with translations of its own. **Other Versions** lists the rest of its group by title and language name, each chosen by a click.
- A site in one language has none of these.

## The sidebar

**In Templates** the tab is the template's: what it is, whether it's the site's Page, Post or Tag Template, what it's drawn in, how many templates, Pages and posts are drawn in it, and Open in Layout Editor. Its parent is chosen in the Layout Editor (Drawn In).

**The Page tab** shows the row:

- **A post:** its title, address, visibility, template (Default, or a web template of its own), date and time, tags and summary. Each is its record's field, sent as it settles ([Writing a post](writing-and-undo.md)). The template's own fields follow ([below](#the-templates-fields)).
- **A page:** its address and visibility; its layout and the web template it was drawn in, each with Open in Layout Editor; and its theme, the layout's own or else the site's, which the Layout Editor and Settings change.
- **An index page:** what it lists, with **Choose in Settings**.

Under them: whether its layout has unsaved changes, is behind, or has what a reader can't use; and what acts on it: Write, Publish or Publish Changes, Schedule…, Publish Again, View, Unpublish… and a draft's Delete….

- **An address** typed is a move, Move Post or Move Page, leaving a redirect at the old one. A draft's address is where it'll be published (a draft Page's is set by Set Page's Site).
- **A Page's Order**: where it comes among its siblings ([Order](#order)).
- **A Page's Parent**: the Page it's under, or None ([The tree](#the-tree)), set by Set Page's Parent, which moves it.
- **A Page's site**: a draft's is moved to another site (Set Page's Site). A published Page's site is shown, not changed: it's unpublished first. A Page that another site has as its own, but that was published on this site before a Page belonged to one site, says so.
- **A Page's Template**, its layout's own: the site's, **No Template**, or a web template.
- **Visibility** of what's published is Set Visibility. A draft's is its record's `unlisted`, kept when it's published.

### The template's fields

Under a post's Summary, headed by the template's name, is a field for each parameter of the web template it's drawn in (its own, else its tags', its type's or the site's) that JIG doesn't fill: Title, Body, Date, Related, Latest and the like have none.

- **Its widget** is its type's; a picture's where that's what's bound to it, and a date's for a parameter of the type `datetime` (which Update Layout and the API can set; the Layout Editor's types don't list it).
- **It writes** the record's field of the parameter's name, or a new one: **Hero Image** as `hero_image`, **Price ($)** as `price`; the parameter's id when the name leaves nothing, starts with `$`, or two would share one. A field a parameter has already stays its own.
- **Emptied, the field is removed,** a number's too, and the parameter's default is drawn, or nothing without one. An unset number shows empty, or its default.
- **A JSON field** is saved parsed, once it parses; until then it's marked invalid and the record keeps what it had.
- **Link and Type** reach only the post's own page, since a list gives its own, and so says the field. URL, Published, Changed and Behind are List Posts' own, and say that.
- **Not in the template:** the record's other filled fields, such as one a parameter renamed without its posts left behind, are listed under that heading, to be read. Renaming a parameter in the Layout Editor offers to rename the posts' fields too ([below](#renaming-a-parameter)).

#### Renaming a parameter

**A post keeps a parameter's value under a field of its name** (`hero_image` for Hero Image), so renaming a Web Template's parameter would leave each post's value under the old name, read by nothing and listed under Not in the template. So renaming one in the Layout Editor's Layout tab asks first, when a post drawn in the template keeps its value by the old name:

- **Rename in Posts** renames the parameter in the saved template and the field in every post drawn in it, in every site, of every post type, as one undo step, which renames both back;
- **Parameter Only** renames the parameter alone, as before;
- **Cancel** renames nothing.

A template with unsaved changes takes the rename in its draft in the same step, so saving it keeps it. Only a parameter the saved template has is offered; one added since has no posts' values yet. The question says how many posts it will rename, and how many keep their own field. When every post keeping the value would be skipped, it says so and asks whether to rename the parameter anyway.

**A name another parameter has is refused**, by the Layout Editor and by the rename itself, as one field would give both.

**Another window's save** can't bring the old name back unseen: a Web Template's draft is saved expecting the version it was made on, so one whose template has been saved since asks Overwrite or Reload ([whole-document writes](../../architecture/operations/how-it-works.md#whole-document-writes)).

**Which posts change.** A post is renamed when it's drawn in the template now (its own, its tags', its post type's or its site's) and the field that gives the parameter is matched by name. Its new field is the one the sidebar writes for the new name: **Strapline** as `strapline`.

- A post whose field is the parameter's id needs nothing: the id still matches.
- A field JIG reads (`title`, `summary` and the rest) stays as it is.
- A post that has a field of the new name already keeps both as they are, and is **skipped**, as it is when another of the template's parameters has the new name, or the new name is a field JIG reads.
- A post published and unchanged since stays unchanged: it holds what it held, by another name. Published posts' list items are given the new name, and the pages that list them are drawn again.
- Renames of a template's parameters take turns, each reading the posts as the one before left them.

It's **Rename Post Field** (`POST /api/layouts/<id>/post-fields/rename`, and its node in Sites): the template, the parameter by id or name, its new name, and From, the name the posts' fields were written for, which by default is the parameter's own. From mends posts of a parameter renamed before, the template saved with its new name already. It gives the posts renamed and those skipped, and each renamed post's field before and after (`fields`); the editor says how many of each. The Layout Editor asks first with `GET` on the same address, which changes nothing and gives the counts.

Undo gives the posts it renamed back the fields they had (`Sub_Title` stays `Sub_Title`), passing `posts` as each post's field to write and `from` as the name it renamed them to, and redo the fields it gave them. So both find the posts by name even if the template has been given another since. A post written with the new field after the rename keeps it, as only those renamed are taken back.

**At scale:** with 300 posts drawn in the template, counting them takes about 0.06 s and renaming them about 0.35 s.

