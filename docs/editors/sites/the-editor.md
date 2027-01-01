# The editor

> Status: Implemented.

This page covers starting a site, the editor's header, toolbar and sidebar, its views, its keys, and the nodes behind what it does.

## Starting a site

**New Simple Site** starts a site from the Simple Site's templates ([library/sites](../../library/sites/a-site.md#starters)): a site template with its header, a Content slot and its footer; two Page Templates, a Post Template and a Posts index drawn in it, named for the site and set as its own; and sample drafts to rewrite or delete, a Home Page and an About Page in different templates and a sample post. **New Site** makes one with nothing, its templates made by hand.

New Simple Site asks for the site's name first, which its templates, header, footer and welcome are given; Cancel makes nothing. Both are in the Site menu and the header's browser. An editor with no site offers them in its empty view, Simple Site first. File › Add has Site and Simple Site. The new site is shown in Pages, its samples there as drafts.

**The Sites workspace**, a default one, lays out building a site: the Sites editor on the left, a little under half the window, the Layout Editor on the right, where a page or template opened from the list is shown, and Info under it. Both sidebars are narrower than usual there, so in a window 1,400 pixels wide the Sites editor's (N) fits beside its toolbar and list, and the Layout Editor's toolbar and sidebar beside its canvas.

## Layout

- **Header:**
  - **Site** menu: New Site, New Simple Site, Site Settings, Open in Browser, Publish Everything Again, Delete Site….
  - **Page** menu, what acts on the rows selected, as their right-click: New Page, New Subpage, New Post, Publish a Page…, New Translation (a language each, once the site has others: [library/sites](../../library/sites/languages.md#translations)), Write or Open in Layout Editor, View Published, Publish or Publish Changes, Schedule…, Publish Again, Move…, Move Under, Rename, Make Public, Make Unlisted, Unpublish…, Delete Post…, Delete Page…. In Templates, it's the **Template** menu; in Tags, the **Tag** menu.
  - **View** menu: the five views, Sort By (Order first), Reverse, Views and Sidebar.
  - Then the view's New Page, New Post or New Web Template.
  - In the middle, the site's browser ([the data-block selector](../window/area-header.md#the-data-block-selector), renamed in place) and the view's [search](../window/area-header.md#search-and-filter): titles, addresses and tags, tags' names and addresses, or templates' names.
  - In a [project](../../library/projects.md#being-in-a-project), the browser lists the project's sites and the editor shows the first; **All Projects**, in the filters beside it, lists every one.
  - On the right, the toolbar's and sidebar's toggles.
- **Toolbar (T, left): the views**, below.
- **The view** (middle): a list, the post being written, or the Settings page.
- **Sidebar (N, right):** the **Page** tab, for the row shown ([The sidebar](list-and-sidebar.md#the-sidebar)), in Templates the template's, and in Tags the **Tag** tab.

## Views

The toolbar lists the site's **views**, each with how many it holds, as WordPress's admin menu does. The one shown is the area's, and 1 to 5 choose one from the keyboard. Each keeps its own search and selection.

- **Pages:** the site's Pages, published and **Draft**, and the redirects left by moving them ([The list](list-and-sidebar.md#the-list)). New Page (C) makes one in the site, a draft at its name's address, and opens it in the Layout Editor.
- **Posts:** its posts, published or not, its index page, and the redirects left by moving them. New Post (C).
  - Under it, each of the site's other [post types](settings.md#post-types), Projects say, is a list of its own: its posts, its index page and their redirects, with **New in Projects** (C).
- **Tags:** every tag its posts name, of every post type, each once ([library/sites](../../library/sites/posts.md#tags)), by name: its tag page's **Address**, how many **Posts** have it and how many are **Published**, and the **Template** its page is drawn in (its own, else the site's Tag Template, or None). A tag given templates of its own but no post yet is listed too.
  - Double-click, or Enter, shows its posts: Posts, searched for it. Right-click, or the **Tag** menu: **Show Its Posts**, **Rename** (F2), **Open Template in Layout Editor**, **View Published**, **Publish Again** and **Delete Tag…** (X or Delete), which asks first, saying how many posts it takes the tag off, and is one undo step ([library/sites](../../library/sites/posts.md#tags)).
  - The **Tag** tab: its name, renamed as it's changed; its address and counts; its own **Tag Page Template** and **Its Posts' Template** (Default, the site's, or a web template), set as Settings' Tag Templates set them; and the same actions as buttons, Delete Tag… among them.
- **Templates:** every web template, those the site draws in first. Each says what it is to the site (its Page, Post or Tag Template) or, a site template, how many templates are drawn in it; what it's **Drawn In**, its parent and theirs outward (*Section › Site Template*, [library/sites](../../library/sites/building-a-site.md#templates-in-templates)); how many of its Pages chose it and how many posts are drawn in it; and whether it has unsaved changes. Double-click, or Enter, opens one in the Layout Editor. Right-click, or the sidebar's ticks, makes it the site's Page, Post or Tag Template. **New Web Template** (C) makes one and opens it, with Back to here when it takes this area; so does the Layout Editor's New after it.
- **Settings:** the site's own fields as a page-wide form ([window/forms.md](../window/forms.md#forms)), the sidebar put away while it's shown ([Settings](settings.md)).

A redirect goes with what it leads to: a redirect to a post's page or a tag page is in Posts, to anything else in Pages.

**Renaming a row.** F2, or the right-click's **Rename**, turns a Page's, a post's or a tag's title into a field in place, as the File Browser's names are: Enter or leaving it renames, Esc doesn't. A Page's is its layout's name, a post's its record's title, a tag's Rename Tag. Each is one undo step. A published Page keeps its address; a post's address stays as it was published.

## Keys

| Key | Does |
|---|---|
| T | The views |
| 1 to 5 | Pages, Posts, Tags, Templates, Settings |
| C | A new Page, post or web template, by the view |
| Double-click, Enter | Write a post, open a page's layout or a template, or show a tag's posts |
| F2 | Rename the Page, post or tag selected, in place |
| Drag a Page | Set its [Order](list-and-sidebar.md#order) among its siblings |
| Esc (writing) | Back to the list |
| J / K, Down / Up | The next / previous row |
| Left / Right | Fold / show the subpages of the Page selected |
| Shift+click an arrow | Fold or show every level under it |
| / | Search |
| X / Delete | Delete the drafts selected, posts or Pages, or unpublish what's selected; in Tags, delete the tag (asks first) |
| A / Alt+A | Select all / none |
| N | The sidebar |

## Nodes

Every action here is one of the site operations, or a record's, so it has a node ([library/sites](../../library/sites/a-site.md#nodes)). The **Sites skill** teaches an agent to run a blog with them ([ai/skills/features.md](../../ai/skills/features.md#the-sites-skill)).
