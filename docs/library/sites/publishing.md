# Publishing

> Status: Implemented (`src/routes/publish/`, `publish-snapshot.ts`, `sites/links.py`, `operations/site_pages.py`).

A page is drawn once, when it's published, by the same Chromium that renders layouts, into the site's folder of plain files. This page covers publishing a Page, its address, pages that read at any width, links between the site's pages, pictures, background effects, unpublishing and moving, and visibility, with pages marked behind and published again.

## Publishing a page

**Publish Page** publishes a layout of the type **Page** ([layout-editor.md](../../editors/layout-editor/layout-document.md#types-name-and-size)) at an address in a site, in one operation (`publish_page`, `POST /api/sites/{id}/pages`).

- **Its Parameters** are given by id or name, as Render Layout's are.
- **Its data sources** run first, as [rendering fills it](../../editors/layout-editor/running-and-rendering.md#filling).
- **Only a Page** is published this way: a Layout's pages stay Render Layout's, and a web template is what Pages and [posts](posts.md) are drawn in.
- **A Page with no page size** flows at the reader's width, as the web does, in its web template, its own components in the template's [slots](building-a-site.md#slots), the template's data sources run too. One with a size is drawn at it, centred, alone.

**What's saved is published.** The engine publishes a layout as it's saved. So the Sites editor saves a Page's unsaved changes, and its web template's, before it publishes it (Publish a Page…, Publish Again, and a post's template before Publish Post). It marks a page whose layout has unsaved changes in its list and sidebar. Saving stays the Layout Editor's operation and publishing the engine's: a node or an agent publishes what's saved, as Render Layout renders it.

**Drawn by Chromium.** The engine opens the editor's **publish page** (`/publish`, `src/routes/publish/`) in its headless Chromium, 1,280 pixels wide, as Render Layout opens the print page. It's let in by a one-time pass of its own that only reads ([Rendering](../../editors/layout-editor/running-and-rendering.md#rendering)). It draws the Page with the Layout Editor's own components, in its theme, and then takes what it drew (`publish-snapshot.ts`):

- **The page:** its HTML as drawn, with no script. What's typed in a field and what's checked are kept, and a chart is drawn still, as a picture.
- **Its stylesheet:** the rules the page uses, of the design system's and the components', with the fonts and animations they name. A rule is kept if what it selects, less its states such as `:hover`, is on the page. It's saved as `assets/<hash>.css`, named by its contents, so pages that use the same rules share one, and a visitor's browser keeps it until it changes.
- **Its theme:** the page's theme and side, as a stylesheet of their own, named by its contents too, so every page in one theme shares it.
- **Its files:** a picture, a font or a chart that comes from JIG is copied into `assets/`, named by its contents too. A picture from the web stays a link, loaded by the reader's browser, as it would be on any site.

**Its head.** The page's `<title>` is its layout's name with the site's, and its description its layout's description ([What a page's head says](publishing-basics.md#what-a-pages-head-says)). With the site's address, the page has its canonical link, its whole address, and a link to the feed.

**What Publish Page outputs:**

- the address, the file written, and its web address (the site's address and the page's, or with none the public server's for the site);
- **Still**: the components a reader can't use yet, since a published page runs no workflow;
- **Unlinked**: the site's pages it [links to](#links-to-the-sites-pages) that aren't published;
- **Replaced**: the Page it replaced at the address, and its draft address now.

A page nested too deeply to draw (Markdown or a list many levels inside itself) overflows the browser's stack, and is refused with a message that says so rather than that nothing was drawn.

A control is drawn as it starts, all but a Search, the controls a [Form](forms.md#forms) sends, and a Button with a Link. A data source that only a control or Refresh runs never runs. So Still names them, the widgets' inside it too, as [What a visitor can use](forms.md#what-a-visitor-can-use) says.

**At scale:** a page of thirty paragraphs and a picture takes about half a second from the dev server, most of it the page loading. Its stylesheet is about 40 KB.

## Addresses

**An address** is a path in the site: `/` its home, `/about/`, `/2026/hello-world/`, kept with a `/` at each end.

- Each part is letters, digits and `.`, `_`, `~` and `-`, at most 200 characters (`PART_MOST`), as a part is a folder's name on disk.
- **Case doesn't tell two apart.** `/About/` is `/about/`: an address typed in another case than one the site has (a page's, a redirect's, a draft's) is that one, kept in the case it was first given (`Site.known`). Files on a disk that ignores case would otherwise overwrite each other.
- `assets`, `feed.xml`, `feeds`, `search.json`, `sitemap.xml`, `robots.txt`, `404.html` and `_form` can't be the first part, as the site's own files are there, and where its forms go.
- A page at `/about/` is the file `about/index.html`, so `mywebsite.com/about/` serves it from any static server.
- Publishing again at an address replaces what's there; over a redirect, it replaces the redirect.
- **Over another Page** it replaces it, and the Page replaced stays the site's, a draft again at its name's address under its parent's (`replaced` in what Publish Page outputs). Publish a Page… says which Page it replaces before it's done.
- **Not over a post's page**, a tag page or an index page: those are the posts' and the site's, so the Page is refused there. Move or unpublish the post first, or publish the Page at another address.

## Read at any width

A page flows at its reader's width, a phone's as well as a desktop's.

- A Row wraps what doesn't fit.
- A **Grid**, and a Repeat laid out as one, has its **Columns on a Phone** (1 at first) on a page narrower than 600 pixels, each span no more of them ([layout-editor.md](../../editors/layout-editor/layout.md#a-grid-on-a-phone)). That's CSS of the page itself, a media query on the reader's window, so it needs no script.
- The Layout Editor previews a Page, a Web Template or a Page in its template at a phone's, a tablet's and a desktop's width, drawn as a reader's browser of that width would ([Widths and zoom](../../editors/layout-editor/web-pages.md#widths-and-zoom)).

Real breakpoints, a component shown or laid out differently by width, are for later: for now a page is made to flow.

## Links to the site's pages

**A link is kept by page, not by address,** so a page that moves is followed. A Link, or a Form's [Then Go To](forms.md#forms), set to *A Page of This Site* ([layout-editor.md](../../editors/layout-editor/components/links.md#links)) is picked from its pages and its draft Pages. It holds a **target**:

- `page:<layout key>` for a Page;
- `post:<record id>` for a post, as cheaply;
- `tag:<tag>` for a tag page.

A Page published at two addresses is linked at the first of them by address. Targets work in a Link List's items, a Feed Item's, a Thumbnail's, a Button's and an Icon Button's Link, a Form's Then Go To, a site's Menu, and a Markdown text's links (`[About](page:layout:…)`).

**Resolved as a page is drawn** (`sites/links.py`, `site-links.ts`). The engine gives the publish page where the page is published, and where each of the site's pages is, itself among them.

- Each target becomes the way there from the page, relative (`../../about/` from `/2026/hello/`), so the site works under any path. It's drawn as a plain link in the same tab.
- In Markdown, `/about/` is the site's own address, made relative the same way, and a relative link (`../about/`, `about/#team`) is kept. This is only on a published page: the design system's Markdown elsewhere makes only http(s) and mailto links.
- A target that isn't published, a draft Page's among them, resolves to nothing, drawn as text. Publish Page's **Unlinked** names it and the log warns. Once it's published, what links to it is drawn again.

**Kept true:** each page keeps the targets it used and where each went (`links`). After any page is published, moved or unpublished, the [spans' pass](posts.md#what-spans-pages) draws again each page whose targets now go elsewhere, as it does for what its lists show.

**Pages, for a menu:** a parameter named **Pages** is given the site's pages, each a Title, Link, Address and Current, as Latest is. So a header's Link List, laid Across, can be bound to it.

- Its order is the site's **Menu** (Update Site's `menu`, a list of targets; Settings' Menu): those published, in that order.
- With none, it's every Page that isn't unlisted and isn't a [subpage](a-site.md#subpages), by [Order](a-site.md#order) then title.
- A page published, moved or unpublished, or the Menu changed, redraws the pages listing it.

**At scale:** with 200 published Pages, publishing one with a Pages menu of all 200 takes about 0.5 s, as any page does, and the link picker opens with them in under a tenth of a second. A Pages list with no Menu changes with every Page published, so every page showing it is drawn again, as a Latest is for every post. A Menu keeps that to its own pages.

## Pictures

**Picked from the image resources:** an Image's Source, a Video's Poster, and a component's, a Page's or a template's background Picture offer the file dialog's Resources beside its Files ([layout-editor.md](../../editors/layout-editor/components/pictures.md#pictures)). The layout keeps the resource's reference, `image:<id>`, so renaming it or filing it elsewhere changes nothing on the page. The layout is its [user](../../editors/resource-manager.md#users), so deleting it asks first.

**Published as files:** the publish page draws the picture from the engine, and [its snapshot](#publishing-a-page) copies it into `assets/`, named by its contents. So the page links it relatively, and a picture used on many pages is one file.

- The copy is the site's own, so a resource deleted later leaves a published page as it is until it's published again.
- An Image's Alt Text is its `alt`, empty for one that's only for its look. Its Opacity and Blur are its inline style.
- A background picture's [Dim and Blur](../../editors/layout-editor/components/pictures.md#pictures), its Picture Size, Picture Position and Repeat, a Background's Opacity and a Backdrop Blur are CSS too ([layout.md](../../editors/layout-editor/layout.md#background)).
- A page's **Fixed** picture is a layer the window's size, kept in the reader's window as the page's [effects](#background-effects) are, so it's the same size on every page of the site, short or long. A component's Fixed is CSS's `background-attachment: fixed`.
- An Image with a [Link](../../editors/layout-editor/components/links.md#links) is a plain link around its picture, its Alt Text the link's name.

**At scale:** with 304 image resources, the file dialog's Resources opens in about a tenth of a second, and searching them takes as long. A Page of 50 Images, each a different resource, publishes in 0.5 to 0.8 seconds, about as any page does, its pictures fetched and copied in that time.

**A Sticky header** ([layout.md](../../editors/layout-editor/layout.md#sticky)) is CSS's `position: sticky`, with no script. A published page puts its own and its templates' top-level components straight in the page's column, so a header there stays at the top all the way down.

**In a list of posts,** a post's [field](posts.md#what-spans-pages) that names a picture (a file on this machine, or an image resource `image:<id>`, by itself or in a list) is copied into `assets/` when the post is published, and the list's item gives the way there from its page (`../assets/<hash>.png`), so a Repeat's Image shows it and a Table prints that address. Another file's path (from the top of a disk or from home, or a `file:` address) is left out. The post's page keeps the copies while it's published.

## Background effects

A Page's or a template's [effects](../../editors/layout-editor/layout.md#background-effects), and a container's, are published with it, drawn as the Layout Editor shows them:

- **Grid, Dots, Gradient and Scanlines** are CSS, as the window draws them: their rules are in the page's stylesheet, with no script. A Grid's pulses, the Dots' twinkles and Scanlines' rolling band are CSS animations. On a site each pulse and twinkle comes round in the same place, where the window moves it to another.
- **Rain, Particles, Falling Code, Snow and Grain** are drawn on a canvas by the site's script, `effects.js`. It's built from the modules the window draws them with (`src/lib/components/effects/`), by `npm run site-effects`, which `npm run check` holds to them. It's linked only from the pages that have one, as [search](posts.md#search)'s script is. Particles follow the reader's pointer as set, and Falling Code's icons are given in the page.

**Less motion:** a reader whose system asks for less (`prefers-reduced-motion`) gets each canvas effect drawn once and still, Rain's drops hanging, and no CSS animation, as Reduce Motion does in the app. The script also stops an effect while it's out of view or its tab is hidden.

**Without scripts** a canvas effect isn't drawn: a picture of it would be the page's heaviest file (Grain's is noise). So the CSS effects and the Background show alone.

**At scale:** `effects.js` is 11.8 KB (5.1 KB compressed). A page with a picture, a Grid with pulses and dense Snow first paints in about 0.13 s, and its animation takes some 3 % of a core, none while still.

## Unpublishing and moving

**Unpublish Page** removes a page's file, and the folders it leaves empty. At a redirect, it removes the redirect.

**Move Page** publishes nothing again. It moves the page's file to the new address, with the [subpages](a-site.md#subpages) under it, and leaves a **redirect** at the old one.

- The redirect is a small page that sends the reader on (`<meta http-equiv="refresh">`, with the new address as its canonical link). It's kept in the site's redirects, which the public server answers with a 301.
- A page with links that moves to another depth is drawn again from where it is now, so its relative links still lead where they did.
- A page can't be moved onto another page. Moving one back to where it was removes the redirect.
- **Undoing a move** in the Sites editor moves it back and removes the redirects that left where it had moved to, its subpages' too, so nothing leads from where it no longer was.
- **A redirect whose page is unpublished** stays, as a link out in the world may still name it; the Sites editor marks it Leads Nowhere in its list and sidebar, to remove or to publish a page where it leads.

**Afterwards:**

- What a page used in `assets/` that no page uses any more is removed after each of them, so the folder holds only what's published.
- Moving or unpublishing a post's page changes its record too: its address, or its status back to draft.
- A tag page can't be moved: its address is its tag's.

## Visibility

A page or a post is **public** or **unlisted**. An unlisted one is published at its address, for whoever has the link, but:

- it's in no [list](posts.md#what-spans-pages) of posts, tag page, feed or search index;
- it asks search engines not to index it (`<meta name="robots" content="noindex">`).

Settled (November 2026): there's no Private or Password Protected, as WordPress has, since a static site can't check who's reading and the public server holds no secret. What the user wants kept to themselves isn't published.

**Set Visibility** changes a published page's (`set_visibility`, `operations/site_pages.py`).

- It switches that one line in its file, without drawing it again.
- The lists it was in, or is in now, are drawn again, as [after a post is published](posts.md#what-spans-pages).
- A post's record follows, its `unlisted` field, which isn't a change to the post.
- A draft is unlisted by that field, and published that way.
- A page published again where an unlisted one was stays unlisted; moving one keeps it.

**Behind and Publish Again.** Each page keeps a hash of what it was drawn from: its layout; a Page's web template and every template around it ([Templates in templates](building-a-site.md#templates-in-templates)); and the theme and side it's drawn in, the innermost's of those that set one, or the site's.

- Get Site and List Posts mark a page **behind** once these differ, or once a post's or a Page's web template is another (its own, or the site's), as after the site's theme changed.
- **Publish Again** (`publish_again`) draws the pages named, or every page, with what they were published with, in their layout and theme as they are now. It works in the background, several at once, then draws what spans the pages.
- A post whose template is another now is published from its record, as Publish Post does.
- A page published by an older JIG, before pages kept this hash, isn't marked until it's published again.
