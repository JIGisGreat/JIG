# A site

> Status: Implemented (`engine/jig/sites/`, `operations/sites.py`).

A site is a document with its settings, its Pages, its posts' table and its folder of published files. This page covers what a site holds, starting one from a starter, the Pages that belong to it, subpages, and the nodes for all of it.

## What a site holds

A site is a document in `data/sites/<id>.json`, key `site:<id>`, not an asset: it isn't something to reuse elsewhere. It has:

- **A name**, unique as Blender's names are (a taken one gets ".001"), at most 100 characters (`NAME_MOST`), its spaces collapsed and its hidden characters taken out as other names' are ([graph/model.md](../../graph/model.md#names)); a site needs one.
- **Its address**, where the public reaches it (`https://mywebsite.com`).
  - The public server reads it to know which site a request is for, so no two sites have the same one ([the public server](public-server.md#which-site)). One inside another's (`/blog` on the other's host) is kept, but warned of: Settings says which is read where (`nested`).
  - It's `https://` or `http://`, a host (a name of letters, digits and hyphens, or an IP address), an optional port and path: no spaces, no name or password before the host, no `?` or `#`, and each part of its path one a page's address could have (no `.` or `..`, however it's written). Anything else is refused, saying why.
  - What needs whole addresses uses it: [the feed](posts.md#the-feed-and-the-search-index), [the sitemap](publishing-basics.md#sitemap-and-robots), and a page's canonical link and [what it shows where it's shared](publishing-basics.md#what-a-pages-head-says).
  - It's empty until it's known. The pages link to each other relatively, so they work wherever they're served.
- **Its description, icon and share picture** (`description`, `icon`, `image`): what its pages' [heads](publishing-basics.md#what-a-pages-head-says) say of it. That's a sentence for a page with none of its own, a picture for a browser's tab, and one that a link to its pages shows where it's shared. Each picture is an image resource (`image:<id>`) or a file, kept by reference.
- **Its Source Code Link** (`source_link`), off at first: whether its pages end with a link to JIG's source ([Source code link](publishing-basics.md#source-code-link)).
- **Its Language** (`language`), a language tag such as `en-CA` or `fr`, what its published pages and feeds say they're written in; with none, JIG's own ([Language](publishing-basics.md#language)). Its other languages (`languages`) are beside it, each one's pages under a prefix of its tag ([More than one language](languages.md)).
- **Its theme and side**: a [theme](../themes.md)'s key and Light, Dark or [Both](publishing-basics.md#light-and-dark), what a page with no theme of its own is drawn in. A page that names one keeps its own, as a slide keeps its deck's.
- **Its posts table and templates:**
  - the table in the user database its posts are records of, `posts` at first (`posts_2` and on when another site has it);
  - the **Post Template** they're drawn in, a [web template](building-a-site.md#web-templates-and-document-templates) ([Posts](posts.md));
  - its **Tag Template**, the web template its [tag pages](posts.md#tag-pages) are drawn in; with none, there are none.
- **Its Page Template**, the web template its Pages are drawn in unless one names its own ([Slots](building-a-site.md#slots)). With none, a Page is drawn alone.
- **Its Menu**, the pages its [Pages](publishing.md#links-to-the-sites-pages) list holds, in order. With none, every top Page by [Order](#order) then title.
- **Its Post Address** (`post_address`), where a post with no address of its own is published, with `{year}`, `{month}`, `{day}` and `{slug}` (its title) filled in: `/{year}/{slug}/` at first, `/news/{slug}/` say ([Posts](posts.md)). And Posts' **Index Template** and **Index Address** (`index_template`, `index_address`, `/posts/`), a page listing them.
- **Its Pages' Order** (`order`), a whole number by layout key, 0 for none ([Order](#order)).
- **Its other post types** (`post_types`) and **its tags' own templates** (`tag_templates`) ([Post types](posts.md#post-types)), and its types' **names by language** (`type_names`, [A post type's name](languages.md#a-post-types-name)).
- **Its submissions table**, where what visitors send through its [Forms](forms.md#forms) goes: `submissions` at first (`submissions_2` and on), named as its posts table is.
- **Its pages, drafts and redirects:**
  - its pages, what's published, each at its address ([Publishing a page](publishing.md#publishing-a-page)), a post's naming its record;
  - its drafts, its Pages not yet published, each with the address it's to have ([A site's Pages](#a-sites-pages));
  - its redirects, the addresses pages were moved from ([Unpublishing and moving](publishing.md#unpublishing-and-moving)).

**Its folder** is `data/public/<id>/`, fixed rather than picked. So the public server serves only `public/`, nothing in the files folder can be published by mistake, and a backup of the data folder takes it too.

**Deleting a site** deletes its folder, and what visitors sent that JIG hasn't taken yet. Its tables stay, and so do its Pages and templates, as layouts: its Pages are of no site, and stay open where they're open. The Sites editor's dialog says so.

**Changing a site's theme or address** changes what's published next, not what's there. The exceptions follow at once: its tag pages, feed, search index, sitemap, missing page, and what each page's head says of it.

## Starters

**A site can start from a starter:** its templates made already, with a little sample content in them, so it publishes at once and is changed from there rather than built from nothing. JIG ships one, **Simple Site**, in the defaults ([sharing/defaults.md](../sharing/defaults.md)). It's seven layouts filed in *Sites*, shaped as [the model](building-a-site.md#the-model) has a site, and as JIG's own website is to be built:

- **Simple Site Header**, a widget: the site's name, and a Link List laid across, bound to its **Pages**, the site's menu.
- **Simple Site Footer**, a widget: a line, the site's name and *Made with JIG*.
- **Simple Site Template**, the site template: the header; a Column at most 760 pixels wide holding the **Content** slot, so text reads at a comfortable width and fills a phone's; and the footer. It's given Pages, which it passes to the header.
- **Simple Page Template** and **Simple Side Page Template**, drawn in it, each filling its Content:
  - the first holds a Page's own components in a Content of its own, under a subpage's **Breadcrumbs**: a Link List set to **Breadcrumbs** (a trail: small, a › between, the last as plain text for the page itself), at the start of the column. Its Visible is bound to them too, so it's there only when there are some;
  - the second holds them in a Grid of three columns: a Content two wide and a **Side** slot beside it, one under the other on a phone.
- **Simple Post Template**: a post's **Title**, **Date** and **Tags** (a Tag Group) over its Body, in a Content of its own.
- **Simple Posts Index**: the index's **Type** over a Repeat of its **Posts**, each a Row of its title, a ghost Button linked to the post, and its date, with a line under it.

Their Pages, Posts and Tags are [List parameters](../../editors/layout-editor/interface-and-bindings.md#list-parameters). The header is a widget, which has no samples of its own, so what it shows in the editor is set by hand: a menu item is added or moved in the header's Default.

**New Simple Site** (in the Sites editor and File › Add) is Create Site with its **Starter** (`starter: "simple"`), so a node or an agent starts one the same way.

- The Sites editor asks for its **name** first, which the site, its templates, header, footer and welcome are given.
- It **appends** the four templates from Essentials together, as Append does ([assets.md](../assets.md#asset-libraries)), with the site template and widgets they use. The copies seeded on a first start are used while they're as shipped; once changed, a fresh copy is made beside them, so one site's look never changes another's.
- The Page, Post and Index Templates are set as the site's, unless Create Site is given its own. Then each is named for the site (*Garden Notes Post Template*), and its header's and footer's name made the site's.
- A refused site (an address that isn't one) appends nothing.

**Its samples** are made as New Page and New Post make theirs, each a draft, short and plainly samples, to rewrite or delete. They show what a site is made of by working:

- **Home**, a draft at `/` in the Page Template: a welcome, a few words, a Button to Posts' index, and *Latest posts*, a Link List bound to its parameter **Latest**, which publishing gives it ([What spans pages](posts.md#what-spans-pages)).
- **About**, a draft at `/about/` in the Side Page Template, so pages are seen in different templates: a heading and words in its Content, and an Image's place with a caption in its Side.
- **A Sample Post**, a draft record in its posts table, tagged *sample*, its Markdown a list.

**Its Menu** is Home, About and Posts' index, each shown as it's published.

- Create Site returns their keys (`samples`).
- Undoing New Simple Site deletes the site and its samples, and redoing makes them again. Its templates stay, as anything appended does.
- The Starter offers no choice without samples: an agent that builds its own pages deletes or rewrites them.
- The web templates' parameters have no sample values as defaults, so an empty field draws nothing on a published page: an untagged post shows no tags. The Layout Editor's canvas shows [samples](../../editors/layout-editor/web-pages.md#samples-while-its-built) in their place, and the header's own default, a menu of Home and About.
- Starting one takes about 0.1 s.

## A site's Pages

**A Page belongs to one site**, as a WordPress page does.

- **A draft.** Before it's published, it's a **draft** there, kept in the site's `drafts` with the address it's to have. So a site lists its Pages from the start, rather than once each is published.
- **New Page** (`new_page`) makes a Page in a site, named Page at first, a draft at its name made an address (`/about/`, `-2` and on when that's taken, as a post's is; `/page/` for a name with no letters an address can have). The first of a site with nothing at `/` goes to `/`, its home.
- **Renamed**, a draft whose address is still its old name's follows its new name; one given an address of its own keeps it, and a published Page keeps its address, as links name it.
- Published, it's no longer a draft. Unpublished, it's one again at the address it had.
- **Deleted**, its layout deleted (Delete Layout; the Sites editor's Delete Page…), a draft Page leaves the site's list. The site keeps its draft address and parent, and passes over a Page that's gone, so its subpages are under its parent meanwhile; made again with the same id (undo), it's back where it was, its subpages under it. A published Page is unpublished first.

**A Page's site** is the site it's a draft in, or else the one it's published in.

- **Set Page's Site** (`set_page_site`) gives a Page to another site, as a draft there; or changes its draft address; or, with no site, takes it out of its own.
- A Page published in its site is refused, "unpublish it there first", so nothing a reader has is taken down without asking.
- **Publish Page** of a Page of another site is refused too ("a Page is published in its own site"), since moving it would silently unpublish pages elsewhere.
- A Page of no site's joins the site it's first published in.

**Read up.** Before site format 2, a Page could be published in any number of sites. It belongs to the one it was **first published in**. The others keep it published, and their Publish Again and what spans pages draw it again with them, but they don't publish it anew. Get Site marks each such page `elsewhere`, naming its site, and the Sites editor says so. Unpublishing it there leaves no draft.

**The site's format** (`SITE_VERSION`):

- **Format 2** added its drafts and its Post Address.
- **Format 3** added its description, icon and share picture, with what JIG keeps of them.
- **Format 4** added its post types, Posts' index page and its tags' templates; each page's `post_type` and `index`; and its Pages' `parents` (before 4 was released).
- **Format 5** added its other `languages` and its Pages' and posts' `translations` ([More than one language](languages.md)).

An older site has none of these, and only its number changes as it's read. A site from a newer JIG is refused, since an older one would write over it without them.

## Subpages

**A Page can be under another**, its **parent**, a Page of the same site, as a WordPress page has a parent: About's Team, Team's Lead.

- The site keeps each Page's parent by layout key (`parents`), so it stays the same through drafts, publishing and unpublishing.
- Depth is unlimited, and every walk of the tree is a loop with what it has seen, never recursion (`sites/tree.py`, the editor's `page-tree.ts`).
- **Set Page's Parent** (`set_page_parent`) sets one, or none, for the top. It's refused for a parent of another site, “a Page's parent is a Page of its own site”, and for one under the Page itself, as a loop: “About” can't be under “Team”: that's under it, so it would be under itself.
- **New Page** takes a parent too.

**An address under its parent's.** A subpage is made at its name under its parent's address: a parent at `/about/` gives `/about/team/`. **Changing a Page's parent moves it** to its own last part (`team`) under the new parent's address, or at the top under `/`, or to the address Set Page's Parent is given (undo gives back the one it had). A published one is moved as Move Page moves it, leaving a redirect.

**Moved with its parent.** A Page moves by Move Page, by Set Page's Site changing a draft's address, or by a new parent. Then every Page under it whose address is under its old one moves with it, the rest of its address kept: About from `/about/` to `/company/` takes Team to `/company/team/` and Lead to `/company/team/lead/`.

- Each published one leaves a redirect and has its head said again, and a draft's address changes.
- The spans' pass draws again whatever links to any of them, as for one page moved.
- The whole move is checked first: one that would land on another page is refused, and nothing moves.

**An address of its own.** A subpage whose address was typed elsewhere, `/careers/` under About, keeps it when its parent moves. Only what's under the parent's address follows it, so nothing needs remembering beyond the address itself. It's still About's child in the tree and its breadcrumbs.

**A parent unpublished or gone.**

- Unpublishing a parent changes nothing under it: it's a draft again at its address, still their parent, and its children stay published where they are (their breadcrumbs leave it out until it's back).
- A parent given to another site, or deleted, leaves its children to its own parent, the grandparent, or the top, where they are. None is moved or unpublished for it, since a reader's address shouldn't change because a page was tidied away.

**Breadcrumbs.** A parameter named **Breadcrumbs** is given a Page's way down, a [List](../../editors/layout-editor/interface-and-bindings.md#list-parameters) of a **Label** and **Link** each, as Latest and Pages are: the site's home page (the Page at `/`), each ancestor that's published, outermost first, then the page itself.

- A Page at the top, a post, and a tag or index page are given none, so a template shows breadcrumbs only on a subpage.
- A Link List's **Breadcrumbs** option draws them as a trail, the last item as the page's own name.
- The Layout tab's *Add a component bound to it* makes one with Visible bound and Breadcrumbs on.
- It's drawn again when an ancestor's title or address changes.

**The menu stays flat.** Pages, with no Menu, is every top Page by Order then title, so a header's menu doesn't grow with every subpage. A Menu lists whatever it names, a subpage too. A nested menu, a dropdown, is for later.

**Post types keep no sub-types**, nor tag pages parents: a stream's posts are grouped by their tags, which a tag page lists, and a post type's index page is its top.

**At scale** (`npm run perf -- sites`): in a site of 300 Pages four levels deep, publishing a branch of 21 takes about 0.5 s a page, as any page does. Moving its top, the other 20 following, takes about 0.1 s, each file moved and its head said again, with what links to them drawn again behind it. Get Site, with every Page's parent, takes about 70 ms. The Pages list is [the tree](../../editors/sites/list-and-sidebar.md#the-tree)'s.

## Order

**Each Page has an Order**, a whole number, 0 at first, as WordPress's pages have. Pages under the same parent are listed by it, lowest first, then by title, then by address: in the Sites editor's Pages list and its tree, and in a [Pages](posts.md#what-spans-pages) list with no Menu. A Menu keeps its own order.

- The site keeps it by layout key (`order`), so it stays the same through drafts, publishing, moving and a new parent. A Page given to another site, or deleted, leaves its number behind unused.
- **Set Page Order** (`set_page_order`) sets several at once, each a whole number from -1,000,000 to 1,000,000, 0 removing it; a key that isn't one of the site's Pages is refused. Setting it draws again only what lists the Pages.
- Dragging a Page among its siblings in the Pages list sets it ([Order](../../editors/sites/list-and-sidebar.md#order)), numbering them 1, 2, 3 and setting only those that changed, one undo step.

## Nodes

Every capability has its node and its endpoint (`docs/architecture/operations/README.md`, rule 10), in the Add menu's Design › Sites and Design › Posts (`engine/jig/nodes/dashboards/sites.py`, `operations/sites.py`). The [Sites editor](../../editors/sites/README.md) does each through them, and the [Sites skill](../../ai/skills/features.md#the-sites-skill) teaches an agent to run a blog with them and the record nodes:

| Node | What it does | Endpoint |
|---|---|---|
| **List Sites**, **Get Site** | The sites, or one, with its pages and redirects; List Sites leaves out what each page was published with (its values), Get Site gives it | `GET /api/sites`, `GET /api/sites/{id}` |
| **Create Site**, **Update Site**, **Delete Site** | A site made, or started from Simple Site (its Starter) with its sample pages and post, its name, address, theme, side, posts and submissions tables, Post, Tag and Page Templates, Post Address, Menu, Description, Icon, Share Image, Source Code Link, Language and other languages, Posts' Index Template and Address, its post types and its tags' templates changed, or it and its folder deleted | `POST /api/sites`, `PATCH` and `DELETE /api/sites/{id}` |
| **New Page**, **Set Page's Site** | A Page made in a site, a draft there, under a parent Page if given; a Page given to another site, or its draft address changed, the Pages under it following | `POST /api/sites/{id}/pages/new`, `POST /api/sites/page-site` |
| **Set Page's Parent** | A Page put under another of its site, or at the top, and moved under the parent's address with the Pages under it ([Subpages](#subpages)) | `POST /api/sites/{id}/pages/parent` |
| **Set Page Order** | The [Order](#order) of a site's Pages, several at once | `POST /api/sites/{id}/pages/order` |
| **New Translation**, **Set Translation** | A Page's or a post's translation in another of the site's languages, a copy; or one's language and original set ([More than one language](languages.md#translations)) | `POST /api/sites/{id}/translations/new`, `…/translations/set` |
| **Publish Page** | A Page of the site's drawn into it at an address | `POST /api/sites/{id}/pages` |
| **Unpublish Page**, **Move Page** | A page or a redirect removed, or a page moved, leaving a redirect | `POST /api/sites/{id}/pages/unpublish`, `…/pages/move` |
| **Set Visibility**, **Publish Again** | A page made public or unlisted, or pages drawn again as they're published, in the background | `POST /api/sites/{id}/pages/visibility`, `…/pages/again` |
| **List Posts** | A site's posts of one post type, Posts at first, the latest first, each with its status and whether it's changed since it was published | `GET /api/sites/{id}/posts` |
| **Publish Post**, **Schedule Post** | A post drawn in its web template and published, or published at a time | `POST /api/sites/{id}/posts/publish`, `…/posts/schedule` |
| **Unpublish Post**, **Move Post** | A post a draft again, its page taken down, or given another address | `POST /api/sites/{id}/posts/unpublish`, `…/posts/move` |
