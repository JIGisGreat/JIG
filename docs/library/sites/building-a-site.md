# Building a site

> Status: Implemented (`page_looks.py`, `template-chain.ts`, `sites/post_lists.py`).

A site is built from four things: the site itself, its pages and posts, the web templates they're drawn in, and widgets for what repeats. This page covers that model, how web templates differ from document templates, what a web template is given, slots, templates drawn inside other templates, and lists of posts placed anywhere.

## The model

A site is made of four things, and the UI says so where they're made: the Sites editor's empty list and Settings, the Add menu's Web Template, and a web template's Layout tab.

- **The site**: a name, an address, a theme, and the tables its posts and what visitors send go into ([A site](a-site.md)).
- **Pages and posts.** Each is drawn in a web template.
  - A **Page** is a layout of its own, built in the Layout Editor. It belongs to one site, and is a draft there until it's published at an address ([A site's Pages](a-site.md#a-sites-pages)).
  - A **post** is a record, written in the Sites editor or by an agent ([Posts](posts.md)), of Posts or another of the site's [post types](posts.md#post-types).
- **Web templates**: what a site's Pages, posts and tag pages are drawn in.
  - A web template flows at the reader's width, as a web page does.
  - Its **slots** mark where a Page's own components, or a post's Body, go ([Slots](#slots)).
  - It's given each post's Title, Date and the rest by parameters of those names ([Web templates](#web-templates-and-document-templates)).
  - A web template can be drawn in another. So a **site template** holds the header, the footer and a Content slot once, and the page, post and tag templates are drawn inside it ([Templates in templates](#templates-in-templates)).
- **Widgets** for what repeats: a header, a footer or a menu is a widget placed in a web template, so changing it changes every page drawn with it.

In a sentence, as the UI has it: *pages, posts and tag pages are drawn in a web template, whose slots show where each one's own content goes; a header, footer or menu is a widget placed in it.*

**How a site is usually built:**

1. A site template: its header widget, footer widget and Content slot.
2. A template for each kind of page, drawn inside it (Pages, each post type, tags), which gives each kind its own style.
3. A Page's own content added in its template's slots, or a post's Markdown filling its post type's template.

A Page that's unlike the rest picks another template, the site template itself, or none. A page filled from data, a product's say, is a post of a post type whose template shows its fields. **New Simple Site** makes a site already built this way ([Starters](a-site.md#starters)).

## Web templates and document templates

JIG has two kinds of template, each named for what it lays out:

- **A Web Template** (`web_template`) is for a site's flowing pages: its Pages, its posts of every [post type](posts.md#post-types), its [tag pages](posts.md#tag-pages) and its index pages. It has no page size, and is drawn in its own theme or, with none, the site's. A site's **Page Template**, **Post Template** and **Tag Template** are web templates, and a Page or a post may name its own.
- **A Document Template** (`page_template`, its id from before) is for fixed-size pages: what a Layout's slides or printed pages are based on, drawn under each ([layout-editor.md](../../editors/layout-editor/pages.md#document-templates)). It always has a page size.

**Read up from before.** In layouts before format version 6, both were a Page Template. Format 6 reads one up as it's read: a Page Template with no page size (it flowed) is a Web Template, and one with a size stays a Document Template. Sites name templates by key, and keys don't change, so a site's templates keep working.

A site whose Post or Tag Template is a sized one keeps it, and its posts are still drawn in it. But the Sites editor's Settings marks it "(Document Template)" and offers only web templates, and Update Site refuses choosing one: "A site's pages, posts and tag pages are drawn in a Web Template".

### What a web template is given

A web template is given values by parameters of these names ([What spans pages](posts.md#what-spans-pages)):

| A template for | Is given |
|---|---|
| A post | Its **Title**, **Body**, **Date** (its day, `2026-02-01`, as the lists give it), **Tags**, **Summary**, **Address**, any other field of its record, and its **Related** posts |
| A tag page | Its **Tag** and **Posts** |
| An index page | Its **Posts** and **Type** |
| A Page | Its Page's parameters of the same names, and a subpage's **Breadcrumbs** ([Subpages](a-site.md#subpages)) |
| Any of them | The site's **Latest**, **Latest** of a post type by name (**Latest Projects**), and **All Tags** |

**Add a component bound to it.** A web template's Layout tab lists these, each with **Add a component bound to it**. That makes the parameter, if there's none, and binds to it the component that shows it best (a Text for Title, Markdown for Body, a Link List for Latest), as one undo step. Until the page is published, a bound component shows its parameter's default, and while that's empty, a sample in the Layout Editor ([Samples while it's built](../../editors/layout-editor/web-pages.md#samples-while-its-built)).

**Lists.** A list (Tags, Related, Posts, Latest, All Tags, Pages) is made a [List parameter](../../editors/layout-editor/interface-and-bindings.md#list-parameters) of the fields the lists give, so its sample is set by hand. Renaming one of a template's List's fields renames it in the lists its Pages set and were published with, and in the Item bindings of a Repeat over it too ([Renaming an Item Field](../../editors/layout-editor/interface-and-bindings.md#renaming-an-item-field)).

### Slots

A **Slot** (Layout › Arrange) marks where a page's own content goes in a web template: a Page's own components, or a post's Body.

- It's named, Content at first.
- A template may have several (a Hero, a Content and a Sidebar), anywhere in its tree.
- The Add menu offers it only in a web template. One elsewhere (made through Update Layout) is drawn as a note in Edit mode, and as nothing otherwise.

**A Page is drawn in a web template:** its own (`template`), or else its site's **Page Template** (`page_template`). A Page with neither, with **No Template** (`none`), or with a page size is drawn alone.

- Each of its own components, those on the page itself, names the slot it fills (`slot`). One naming none, or a slot the template hasn't, fills Content, or else the template's first slot.
- A template with no slot has the page's components drawn after its own.
- In slots, a Page's Padding goes round what fills them rather than round the whole page, so its own components sit in from the edge as the template's header and footer do.
- A slot is a component's field rather than a page's list, as its place on a fixed-size page is. So it moves, is copied and is deleted with the component, in the one ordered list.

**A post's Body** goes in its template's Content slot, or the first, drawn as Markdown, when the template has a slot. A component bound to Body shows it too, so templates made before slots keep working. A tag page's slots are empty.

**Format 7** (`LAYOUT_VERSION`) added a Page's `template` and its components' `slot`. A layout from before has neither, and only its number changes as it's read, so an older JIG, which would drop them, refuses the file. Update Layout sets a Page's `template` and its components' `slot`, and Update Site a site's `page_template`, as the editors do.

### Templates in templates

**A Web Template may be drawn in another**, its **parent**, named as its `template`, as a Page names the template it's drawn in.

- It's picked as **Drawn In** in its Layout tab, **None** (drawn alone) at first, so templates made before are unchanged.
- Its own components on the page itself fill the parent's slots as a Page's do, each naming its `slot` (Content when it names none).
- Its own Slots, placed among them, are what's inside it fills: a Page, a post's Body, or another template.
- Parents can go on to any depth.

**What follows the chain.** A Page names one template, its own or its site's Page Template, and that template's parents are followed outward. A post's template (its own, its tag's, its type's or the site's) is followed the same way, and so are a tag page's and an index page's. The site has no Site Template setting of its own: each template says what it's drawn in, so the chain reads in one place. A Page that wants to be different picks a template with another parent, the site template itself, or None.

**A loop is refused.** Create and Update Layout refuse saving a template drawn in itself, or in one drawn in it however far out: “Page Template” can't be drawn in “Site Template”: that's drawn in “Page Template”, so it would be drawn in itself.

- The Layout tab doesn't offer such a template.
- A loop that came some other way ends where it repeats, when a page is drawn or published.
- The chain is followed with a loop, never recursion (`page_looks.py`' `_template_chain`, the editor's `template-chain.ts`).

**A parent has a slot.** A template other templates are drawn in must have at least one Slot, since there'd be nothing to draw in otherwise.

- Create and Update Layout refuse naming one with none: “Page Template” can't be drawn in “Site Template”: it has no slot to be drawn in.
- The Drawn In picker greys it, *(has no slot)*.
- This is for a template's parent only: a Page's own template with no slot still has the page's components drawn after its own.
- A parent that loses its last slot later keeps what's drawn in it saving and drawing as before, and the Layout Editor's bar warns that it has none.

**Through the chain:**

- **Slots**: each level's own components fill the slots of the level around it. A level with no slots has what's inside it drawn after its own. A post's Body goes in its own template's Content slot.
- **Parameters**: every template around a page is given the page's values by name: a Page's parameters (their defaults where it's given none), or a post's template's. So a post's fields reach an outer template through its own template's parameters of the same names. Each is given what spans pages by name too ([What spans pages](posts.md#what-spans-pages)), as `template/<id>/<parameter>`, unless the page gives it. A [List](../../editors/layout-editor/interface-and-bindings.md#list-parameters) given text at any level is its lines.
- **Theme**: the innermost level's that sets one, outward, then the site's. **Effects** likewise: the innermost that sets any. **Background and Padding**: each level's over the one around it, a level's Padding round what it fills its parent's slots with.
- **Head, links, Visible and Forms** are each level's, as they are on one: every level's links are made relative, and its Forms and its Still named.
- **Behind**: a page's hash of what it's drawn from has every template in its chain. So changing the outermost marks every page under it behind, and Publish Again draws them through the chain as it is now ([Visibility](publishing.md#visibility)).

**Format:** a Web Template's `template` was added within layout version 8, unreleased till then. A template without one has no parent, as before. Update Layout sets it, as the editor does.

**At scale:** a Page of 100 components in a three-level chain (75 template components) opens in the Layout Editor in about 0.22 s, as one in a single template of the same size does, with 300 Pages in its site. With 150 Pages and 150 posts published through such a chain, changing the outermost template has Get Site mark all 300 behind in about 23 ms (each template's chain read once a listing), and List Posts its 150 in about 36 ms. Publish Again then draws them at a page's usual pace.

## Posts lists

**A list of posts can go anywhere**, not only where a template is given one: "the five newest posts tagged News" in a Page's sidebar, a site template's footer, or a post's own page. A **List**, **Link List**, **Timeline** or **Repeat** has a **Source** property, **Items** at first. Set to **Posts**, its Items are a site's posts instead, and its settings are set where it's placed:

| Setting | What it does |
|---|---|
| **Site** (`posts_site`) | The site whose posts it lists, by its key, id or name, chosen or bound to a parameter. Only in a layout that isn't a site's (a widget, for a dashboard): a Page or a Web Template lists its own site's, and so does a widget shown inside one |
| **Status** (`posts_status`) | **Published** at first; **Drafts**, **Scheduled** or **All** (the three) only where it's drawn inside JIG ([below](#posts-lists-inside-jig)) |
| **Post Type** (`posts_type`) | A post type's name or id, Posts or Projects; empty, every type's |
| **Tag** (`posts_tag`) | Only the posts with this tag, matched as tags are (`News` and `news` are one); empty, any |
| **How Many** (`posts_count`) | 5 at first, from 1 to 100 |
| **Order** (`posts_order`) | **Newest First**, **Oldest First** or **By Title** |
| **Leave Out This Post** (`posts_exclude`) | On at first: on a post's page, the post itself isn't listed |

**Filled when its page is published.** A published page runs no workflow, so the engine works the list out as it draws the page, from the posts the other lists are made from ([What spans pages](posts.md#what-spans-pages)): each item a **Title**, **Link**, **Date**, **Summary**, **Tags**, **Address** and **Type**, its Link relative to the page it's on, and the post's [fields that its template takes](posts.md#what-spans-pages), by its parameters' names. Unlisted posts and drafts are left out.

- **Drawn again when they change.** The list is kept with what the page spans, named for its layout and the components down to it (`list/<layout id>/<path>`), so a post published, moved, unpublished or retagged draws again every page whose list would differ, in the background, as a page listing **Latest** is.
- **Where it can be:** in a Page, in any Web Template around it, and inside a widget a Widget component of theirs shows, however deep. One inside a Repeat lists the same posts for each item.
- **Its settings** are read as they're set, or a parameter's default where one is bound to a parameter.
- **In the Layout Editor** the canvas shows the posts it would list now, from its site's (a Page's site, or the site a Web Template is drawn for, or else its Site), followed as they change; while there are none, or it has no site, the [samples](../../editors/layout-editor/web-pages.md#samples-while-its-built).
- **Setting it** is setting a component's properties, so the Layout nodes that set them set it too, and the Layout Editor's Component tab. **Published Posts** (`sites.published_posts`, `GET /api/sites/{id}/posts/listed`) lists what one would show, for an agent or a workflow, with the same Status.

### Posts lists inside JIG

**On a dashboard**, a widget's Posts list lists the posts of its **Site**. Bound to a parameter of the widget, and that to one of the dashboard's ([apps.md](../../editors/dashboard/apps.md#a-dashboards-parameters)), one widget can serve several sites. With no Site, it says "Choose a site to list its posts" instead of drawing nothing, and with one that isn't there, "No site" and its name. The Layout Editor shows the samples in its place.

**Its Status** chooses which posts:

| Status | What it lists |
|---|---|
| **Published** | What's published, as a page's list does: each post as its page was drawn |
| **Drafts** | The posts whose records' status is a draft (or none), from their records as they are now |
| **Scheduled** | Those waiting for their time, from their records |
| **All** | The three together, in its Order |

A draft or a scheduled post is given as a published one is, from its record: its title, date, summary, tags, address (empty until it has one, and its Link with it) and type, and the fields its template takes. Each item, of any Status, gives its record's **Id** and **Status** as well. Unlisted posts are left out, as everywhere.

**Only inside JIG.** Drafts, Scheduled and All are for a dashboard and the Layout Editor. Publishing a page whose list has another Status is refused, naming the layout that has it, wherever the list is (a Page, the Web Templates around it, a widget a Widget component shows). A page published before and changed so since isn't drawn again, and the log says why. A published page's lists are only ever given published posts, whatever they ask. The Layout Editor marks such a list in a Page or a Web Template.

**Opening a post.** Drawn inside JIG, each item opens its post in a Sites editor, to be written there: a Link List's links and a List's titles are buttons, and so is a Repeat's whole item, but for a control of its own inside it. So a draft can be found on a dashboard and finished. A Timeline's items don't open.

**At scale:** with 300 drafts, the engine lists the latest 100 in about 30 ms, and a dashboard shows a Link List of them about 150 ms after it's opened; a Repeat of them draws its first 40 as soon, the rest as they're scrolled near.

## What a site uses

A site names the layouts and the theme it's drawn in by key: its Page, Post, Tag and Index Templates, its post types' and tags' templates, its theme, the Pages it has published, and the Web Template each Page or template is Drawn In. **Deleting one of them asks first**, wherever it's deleted (the Layout Editor, the Resource Manager, the Theme Editor), naming what uses it: "“Home Page Template” is in use. Delete it anyway?", with its uses listed.

- **Deleted anyway**, it's taken out of what uses it, in the same undo step as the delete (`sites/site-uses.ts`): the site's field falls back to no template or no theme, a template or Page drawn in it is drawn alone, and a Page published from a layout that's going is unpublished. Undo makes it again and puts it back in each.
- **The engine copes with one gone all the same**, as a node or an agent deletes without asking: a template that's gone is no template (a Page drawn alone, Update Site keeping the site's other fields), a theme that's gone is JIG Default, and a post whose template is gone is refused with a message naming the site's Settings rather than the key it can't find.
