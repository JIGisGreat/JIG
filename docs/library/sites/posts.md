# Posts

> Status: Implemented (`sites/posts.py`, `sites/post_types.py`, `sites/spans.py`).

A post is a record in one of the site's tables, drawn in a web template when it's published. This page covers posts and publishing them, post types, tags' own templates, what's worked out across pages (latest and related posts, tag pages, menus), the feeds and search index, and the Search control.

## A post is a record

**A post is a record** in the site's posts table in the user database ([architecture/database/records.md](../../architecture/database/records.md#records)). So it's written as any record is, by Create Record and Update Record, an agent, or the Database editor, and read by List Records and Query. JIG reads these fields, and any others are the user's:

| Field | What it is |
|---|---|
| `title`, `body`, `summary`, `tags` | What the template shows; the title is the page's `<title>` and the summary its description |
| `date` | Its date; given today's when it's first published without one |
| `address` | Where it's published; with none, the site's [Post Address](a-site.md#what-a-site-holds) filled in, `/<year>/<its title>/` at first (`/2026/hello-world/`), `-2` and on after its title when a page or a redirect has it, written back |
| `status` | `draft` (or none), `scheduled` or `published`, set by the operations below |
| `template` | A web template of its own, over its tags', its post type's and the site's ([Tag templates](#tag-templates)) |
| `image` | Its own share picture, over the site's Share Image: an image resource, a file or a web address ([What a page's head says](publishing-basics.md#what-a-pages-head-says)) |

**Publish Post** draws a post in its web template, as Publish Page draws a Page (`publish_post`, `sites/posts.py`).

- The template's parameters are given the post's fields by name, as a mail merge's are ([layout-editor.md](../../editors/layout-editor/running-and-rendering.md#filling)). So a parameter Body bound to a Markdown component shows its body.
- A field of your own, such as `hero_image`, is filled in the Sites editor's sidebar once the template has a parameter of its name ([The sidebar](../../editors/sites/list-and-sidebar.md#the-sidebar)).
- Renaming the parameter in the Layout Editor offers to rename that field in the posts drawn in the template ([Rename Post Field](../../editors/sites/list-and-sidebar.md#renaming-a-parameter)).
- An empty field draws the parameter's default, or nothing without one.
- With no template, it's refused: "has no template for its posts: choose its Post Template in the Sites editor's Settings (Update Site's Template)".
- Its record is marked published, with its address.
- Published again after its address changed, the page moves, leaving a redirect as Move Page does.
- A post can't take another page's address.

**Changed since.** A record changed after it's published isn't published again until Publish Post is run. **List Posts** gives each post's status, date, address and web address, and whether it's **changed** since, by a hash of its fields kept with its page. It also gives the record's other fields by their names, one of the same name as its own left out, and the Body only with **Body** on. Publish, Schedule, Unpublish and Move Post give the same, without the Body.

**Scheduling and the rest:**

- **Schedule Post** sets a draft's status to scheduled and its date to when. JIG looks for scheduled posts whose time has come every 30 seconds, and at start-up for those it missed, and publishes them (`watch_posts`). One that fails is logged and stays scheduled.
- **Unpublish Post** takes a post's page down, or a scheduled one off the schedule: it's a draft again.
- **Move Post** gives a post another address, moving its page if it's published.

**Changing the Post Address** leaves what's published where it is, as each post's record keeps its address: the new one is for posts published next. Move Post moves one, leaving a redirect, so a site can move its old posts to the new address one at a time.

**Changing a site's posts table** leaves what's published as it is. Deleting a site leaves its posts' records, which are the user's.

**At scale** (served from the build, as a user's JIG is): 500 posts of 4 KB published one after another take about 90 s, 0.18 s each. With them published, List Posts takes about 50 ms and Get Site about 25 ms, and the look for scheduled ones about 15 ms.

## Tags

**A post's tags** are its record's `tags`, a list or text separated by commas. They're told apart by their addresses' parts, so `Cats` and `cats` are one tag ([Tag pages](#tag-pages)); a tag with no part (only emoji, symbols or punctuation, `🐱`) is told apart by its whole name, spaces and case aside, and its tag page's address is `tag-` and a short hash of it. A tag's name can't have a comma, as tags are separated by commas. List Posts gives each post's tags, and the Sites editor's Tags view lists a site's tags from them, with each one's tag page and templates ([Tags view](../../editors/sites/the-editor.md#views)).

**Rename Tag** (`rename_tag`) renames one across the site:

- in every post of every post type that has it, each record's tags kept as they were kept, a list or text;
- in its own [templates](#tag-templates), and in the site's Menu where it names its tag page;
- each post published and unchanged since is published again in the background, so its page, its tag page and the lists follow; one changed since keeps its changes to publish. The tag page's address changes with its name.

It's refused when the site has the new name already as another tag (merging two is for later), for a name with a comma, for a tag that neither a post nor its templates name, and, before anything changes, when a post to publish again has no template to be drawn in. A tag is at most 100 characters. It gives the posts it renamed the tag in, those published again, and the tags of those that spelled it otherwise (`cats` for `Cats`), so undoing it gives each its spelling back.

**Delete Tag** (`delete_tag`) takes one off the site:

- off every post of every post type that has it, each record's tags kept as they were kept;
- out of its own templates, and the Menu's links to its tag page;
- each post published and unchanged since is published again in the background; one changed since keeps its changes to publish and its published page as it is, with the tag on it until it's published, as Rename Tag leaves it. The tag page goes once no published post has the tag.

It gives what it changed, each post's tags as they were, for undoing it, which puts back the records, the templates and the Menu and publishes again the posts it did. It's refused for a tag that no post, template or Menu entry names, and, before anything changes, when a post to publish again has no template to be drawn in. A post that can't be published again after all is logged, and the rest are published.

## Post types

A site's **post types** are streams of posts of their own beside **Posts**: Projects or Docs, say, as WordPress has custom post types with their own archive and single templates. Each has:

- a **name**, and an **id**, its name made an address's part (`projects`);
- a **table** its posts are records of: its id, or `projects_2` and on when another site's post type has it;
- a **Post Template**;
- an **Address**, `/projects/{slug}/` at first, filled in as the [Post Address](#a-post-is-a-record) is;
- an **Index Template** and **Index Address** (`/projects/`);
- a **feed**.

Posts is the first type, made of the site's own fields as before, so a site from before has Posts alone and reads up unchanged (`sites/post_types.py`).

**Why not collections:** JIG's library already has [collections](../projects.md), records with a type and a parent that hold a project's things, and a site's would be a second meaning of the word in the same Add menu. *Post type* says what it is, a kind of post, and is the followed product's own name. *Section* is a layout's part, and *stream* says nothing a user would look for.

**A post of a type** is a record in its table, written as any post is, and published by Publish Post. Publish Post knows its type by its record's table (or, for a table changed since, by its page).

- It's drawn in its own template, else its tags', else its type's Post Template, else the site's.
- It's published at its type's Address.
- Its page keeps its type (`post_type`, empty for Posts).
- Its **Latest** and **Related** are its own type's. A Page's and a tag page's Latest is Posts'. A parameter named **Latest** and a type's name or id, **Latest Projects**, is that type's anywhere.
- **List Posts** lists one type, Posts at first.

**An index page** lists a type's posts, the latest first, at its Index Address, drawn in its Index Template. The template is given **Posts** and **Type** (its name), as a tag page is given its tag's. A site publishes its index pages only once it has published something else, a Page or a post, and takes them away when it has nothing else published, so a new site has nothing live until its user publishes.

- It's there while the type has an Index Template, drawn again when what it lists changes, and moved when its Index Address is.
- It can't be moved or unpublished by hand.
- A Link or the Menu goes to it by `index:<type id>`.
- Posts has one too, once its Index Template is set.

**Feeds and the rest:** each type has its own Atom feed of its twenty latest: Posts' is `feed.xml`, another's `feeds/<id>.xml`. Its index page is the feed's home, and each of its posts' heads names it.

**The all feed** holds every type's posts together, the twenty latest of them, at `feeds/all.xml`. `all` is reserved, so no type's id can clash with it, and `feeds/` is the folder only feeds are in. It's kept only by a site with more than one type, since with one it would repeat `feed.xml`, and it goes when the second type does. With more than one type, every page's head names two feeds, titled: its own type's (Posts' for a page that's no post's or index page's) and the site's, “Blog · Everything”.

**Across types:** tags, tag pages, All Tags, the search index (each post with its `type`) and the sitemap span every type.

**Setting them.** Update Site sets the types, all at once (`post_types`). One with posts published can't be taken away or have its id changed, so nothing a reader has goes without asking. Two index pages can't share an address.

### Tag templates

**A tag's own templates** (`tag_templates`, all set at once) give it a **tag page template** over the site's Tag Template, a **post template** for the posts that have it, or both: News's page drawn in a news template, and its posts in a news post template.

- A post with several tags takes the first of its tags that has one.
- A tag with a template of its own has its page even when the site has no Tag Template.
- Tags are matched as their addresses are, so `News` and `news` are one.

**At scale:** with three post types and 500 posts (300, 150 and 50), each type with an index page:

- publishing them one after another from the dev server took about 285 s, 0.57 s each, with its index page drawn again behind it;
- List Posts takes 20 to 90 ms a type, and Get Site about 13 ms;
- working out the lists takes about 4 ms a spread, the three feeds about 1 ms, and the sitemap (41 KB) 0.3 ms; an address changed reaches the sitemap in about 0.15 s;
- the Sites editor switches to Posts' 300 rows in about 0.3 s, and Docs' 50 in under 0.1 s, every row drawn.

**Later:** an index page split into pages of so many posts; a post type's own taxonomy apart from tags; a type's own tag pages (`/projects/tags/…`); per-type Related across types. Moving a type's published posts to its new Address is Move Post's, one at a time, as for Posts.

## What spans pages

**Worked out when a page is drawn,** never as it's read (`sites/spans.py`). A page's or a template's **parameters named for it** are given what lists other pages, matched by name as a post's fields are, unless the page's values or the post's record give them already. A list component whose Source is Posts is filled the same way ([Posts lists](building-a-site.md#posts-lists)).

**Each list's items** are objects that a Link List, a Table or a [Repeat](../../editors/layout-editor/interface-and-bindings.md#one-for-each-item) reads by name: a post's **Title**, **Link**, **Date** (`2026-02-01`), **Summary**, **Tags**, **Address** and **Type**. A Link is relative to the page it's on (`../../2026/hello/`), so the site works wherever it's served, and opens in the same tab.

| Parameter | What it's given |
|---|---|
| **Latest** | The ten latest published posts of the page's own [post type](#post-types): a post's, an index page's, or else Posts' |
| **Latest** *type* | The ten latest of a post type, by its name or id: **Latest Projects** |
| **Related** | A post's five of its type sharing the most tags with it, the nearest in date first among those sharing as many |
| **All Tags** | Every tag the posts have, each a Label, Link (its tag page) and Badge (how many) |
| **Tag**, **Posts** | On a tag page, its tag and its posts of every type, the latest first |
| **Type**, **Posts** | On an index page, its post type's name and its posts, the latest first |
| **Pages** | The site's pages for a menu, each a Title, Link, Address and Current (the page it's on): its [Menu](publishing.md#links-to-the-sites-pages)'s, or every top Page by [Order](a-site.md#order) then title |
| **Breadcrumbs** | A [subpage](a-site.md#subpages)'s way down from the site's home through its parent Pages to itself, each a Label and Link; none for a page at the top |

**A post's own fields** are in its item too, but only those its [web template](#a-post-is-a-record) takes: those that give the template's parameters on the post's own page, each under its **parameter's name** (**Price ($)**, whatever record field holds it), which a Repeat takes it by. The rest (`notes`, say) stay out.

Whatever the parameters are named, these stay out: what an item gives itself (Title, Link, Date, Summary, Tags, Address or Type), `template`, `unlisted`, `id`, `status` and the **Body**, which would have each listing page drawn again at every edit of it. The share picture, `image`, is given when the template takes it, as it's on the post's page already.

**Pictures** are given as their [published copies](publishing.md#pictures). A **List** draws a post as its title, linked.

**What a list shows is what's published.** Each post page keeps its title, summary, date, tags and those fields as Publish Post drew it, and the lists are made from those. So a record changed since isn't seen until it's published again, as its own page isn't. A post published before pages kept the fields gives them once it's published again, or by Publish Again while it's unchanged. A page keeps what its lists were given, as a hash.

**After a post is published, moved or unpublished**, and after a page is moved, every page whose lists would now differ is drawn again with them, its other values as it was published. The tag pages, the feed and the index follow, in the background, a site at a time (`operations/spans.py`). One that fails is logged and left as it was. Related posts go by nearness in date, so that a new post changes only its neighbours' lists, not every one sharing a tag.

**Drawn several at once.** The pages are drawn four at a time, as many as Chromium draws at once ([Rendering](../../editors/layout-editor/running-and-rendering.md#rendering)). Once the site changes again, what's left isn't started, since what it would list is out of date: the next pass draws it with what's current.

**At scale:** with 500 posts whose template lists the Latest, one more post changes every page's list, and all 500 are drawn again in about 35 s, in the background. Publish Again draws them in about 40 s. About 12 s of that was the site's document, most of a megabyte by then, read and written for each page. It's now kept as last read until its file changes, and a pass's pages are saved together once it ends, and announced once, so a page's share is under a millisecond however many there are.

**Until a pass ends,** what's sent through a page it drew again is checked against what its Forms took before. And `assets/` keeps what its pages used before, as well as what they use now, since its document on disk still lists those. If JIG stops before a pass ends, the next change to the site draws every page of it again before `assets/` is kept to what they use, as only then are its document and its folder sure to agree.

### Tag pages

With a **Tag Template**, or [one of its own](#tag-templates), every tag a published post has gets a page at `/tags/<tag>/` (`/tags/cats/`), drawn in it.

- Its `<title>` is the tag's name.
- It's given its **Tag** and **Posts** (and Latest and All Tags, if it names them).
- It's drawn again when its posts change, and removed when it has none.
- One whose address another page has isn't drawn, which the log says.
- Changing the Tag Template draws them all again; clearing it removes them.

**Tags are told apart by their addresses,** so `Cats` and `cats` are one, named as first written.

- The letters and digits of another script, which an address's leave out (`日本`), are a short hash of them: alone (`/tags/cf2abf0c/`), or after what's left (`日本 2026` and `2026 日本` are `/tags/2026-cf2abf0c/`), as in a post's title made an address.
- Latin letters such as `ø` are spelled out, and symbols and emoji left out.
- A record's `tags` are a list, or text separated by commas.

### The feed and the search index

**The feed** is Atom, at `feed.xml` beside the pages: the twenty latest of Posts (another [post type](#post-types)'s at `feeds/<id>.xml`, and every type's together at `feeds/all.xml`), each with its title, whole address, dates, summary and tags. A feed needs whole addresses, so it's written only once the site has an address, and removed without one.

**The search index**, `search.json`, holds every published post's title, summary, tags, date and address: about 150 KB for 500 posts with summaries of 200 characters.

Both are written whenever what they hold changes. In a site of more than one language, each language has its own, beside its home (`fr/feed.xml`, `fr/search.json`), as it has its own tag and index pages ([Published in each language](languages.md#published-in-each-language)).

### Search

A **Search** control on a published page searches the site's posts. The publish page draws its field with a hidden list under it (`SiteSearch.svelte`), and the engine links the page to the site's one script (`sites/search.js`, copied into `assets/`, named by its contents).

- Typing lists, under the field, the twenty posts whose title, tags or summary have a word starting with every word typed, titles counting most, each linked. Or it says none match.
- The index is read once, at the first search.
- The script writes only text and links in the site, never HTML. The public server lets that one script run: its own files' and nothing inline.
- The control's Placeholder is the field's.

**At scale:** with 500 post pages listing Latest and Related, working out every page's lists, to tell which to draw again, takes about 70 ms, and the feed and index about 1 ms. Drawing a page again takes what publishing it does, about half a second. A post template with Latest has every post drawn again when one is published, as a static site generator rebuilds; with Related only, its neighbours.
