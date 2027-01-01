---
id: sites
name: Sites
description: "Run a site the public can read: a blog's posts written, published, scheduled, moved and unpublished, its pages published from Pages made in the Layout Editor, made public or unlisted, and the site's address, theme and templates set. Use whenever the user asks for a blog post, a website or a page people outside JIG can read, or to change one (\"write a post about the garden and publish it Friday\", \"take the old pricing page down\", \"make the draft unlisted\"), even if they don't say \"site\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:sites.list"
  - "node:sites.get"
  - "node:sites.create"
  - "node:sites.update"
  - "node:sites.list_posts"
  - "node:sites.published_posts"
  - "node:database.get_record"
  - "node:database.create_record"
  - "node:database.update_record"
  - "node:sites.publish_post"
  - "node:sites.schedule_post"
  - "node:sites.unpublish_post"
  - "node:sites.move_post"
  - "node:sites.rename_tag"
  - "node:sites.delete_tag"
  - "node:sites.new_page"
  - "node:sites.page_site"
  - "node:sites.page_parent"
  - "node:sites.page_order"
  - "node:sites.new_translation"
  - "node:sites.set_translation"
  - "node:sites.publish"
  - "node:sites.unpublish"
  - "node:sites.move"
  - "node:sites.visibility"
  - "node:sites.again"
  - "node:layouts.list"
---

# Sites

A **site** is pages people outside JIG can read: a blog, or a website. JIG draws each page once, when it's published, into a folder of plain files that a small public server of its own serves; nothing a reader does reaches JIG. Loading this skill lent you twenty-seven tools: List Sites, Get Site, Create Site and Update Site; List Posts and Published Posts, and Get Record, Create Record and Update Record for a post's fields; Publish Post, Schedule Post, Unpublish Post, Move Post, Rename Tag and Delete Tag; New Page, Set Page's Site, Set Page's Parent, Set Page Order, New Translation, Set Translation, Publish Page, Unpublish Page, Move Page, Set Visibility and Publish Again; and List Layouts.

## Find the site first

**List Sites** gives each site's key (`site:…`), name, address and pages. Use a key exactly as it came; if there's no site and the user wants one, **Create Site** with a Name, and its Address once they know it (`https://mywebsite.com`). Unless they want to build its templates themselves, give it **Starter** `simple`: the Simple Site's templates are appended and set as its own, a site template (a header with its name and a menu of its pages, a Content slot, a footer) with a Page Template, a Side Page Template, a Post Template (title, date, tags and its body) and a Posts index drawn in it, named for the site, so it can publish at once. Its **posts** field is the table its posts are records of (`posts`, or `posts_2` for a second site) and **template** the Web Template they're drawn in, which flows as a web page does, and is given each post's fields by parameters of their names. A post's Body goes in its template's Content slot, if it has one, and a component bound to Body shows it too. A site with no template can't publish posts: List Layouts shows the Web Templates (`"type": "web_template"`), and Update Site's Changes `{"template": "layout:…"}` sets one. A Document Template (`page_template`) is for a Layout's fixed-size pages, never a site's. Making a template is the Layouts skill's work, not yours.

A Simple Site comes with **samples**, drafts to make the user's: a Home Page at `/` (its Latest list bound to its Latest parameter, which publishing fills), an About Page at `/about/` in the Side Page Template (its Content and Side slots filled), and A Sample Post. Get Site lists the Pages among its drafts and List Posts the post. Rewrite them as the user asks (Update Record for the post, the Layouts skill for a Page) rather than adding pages beside them, and publish them once they're the user's; its Menu already names Home, About and Posts' index.

## Writing a post

A post is a **record** in the site's posts table, so it's written with the record tools:

1. **Create Record** with Table the site's `posts` and Data its fields: `{"title": "Our first tomatoes", "body": "…Markdown…", "summary": "One or two sentences for lists and search.", "tags": ["garden", "summer"]}`. It gives the id (`posts:…`); keep it.
2. Change it with **Update Record**, its ID and only the fields that change. **Get Record** reads it as it is.
3. **Publish Post** with the site's key and the id. It's drawn in its template, given today's date if it has none, and if it has no address, the site's **post_address** filled in (`/{year}/{slug}/` at first: `/2026/our-first-tomatoes/`). It gives the address and the web address: say them.

The fields JIG reads are `title`, `body` (Markdown), `summary`, `tags`, `date` (`{"$datetime": "2026-12-01T09:00:00Z"}`), `address` (`/garden/tomatoes/`), `template` (a Web Template of its own) and `unlisted`; any other field is the user's, and a template with a parameter of that name shows it. **Never set `status` yourself**: Publish, Schedule and Unpublish Post do.

A post changed after it's published **isn't** published again until Publish Post is run on it: List Posts says which are `changed`. When the user asks for a fix to a published post, change it and publish it again, and say so.

**Scheduling:** Schedule Post with an At, a date and time with its zone (`2026-12-05T09:00:00-05:00` for 9 a.m. in Toronto); JIG publishes it then. Ask the time zone if the user gives a time without one and you can't tell it. **Unpublish Post** takes a post's page down, or a scheduled one off the schedule: a draft again, its record kept. **Move Post** gives it another address, leaving a redirect at the old one.

**The site's post address** is Update Site's `post_address`, with `{year}`, `{month}`, `{day}` and `{slug}` (the title made an address) filled in: `{"post_address": "/news/{slug}/"}`. It's for posts published next; those published already keep theirs, and Move Post moves one.

## Post types and tags' templates

A site can have **post types** beside its Posts, streams of their own such as Projects or Docs: Get Site's `post_types`, each with its `id`, `name`, `table` (its posts are records there), `template`, `address` (`/projects/{slug}/`), and an index page listing them, drawn in its `index_template` at its `index_address` (`/projects/`). Add one with Update Site's Changes `{"post_types": [...the ones there, {"name": "Projects", "template": "layout:…", "index_template": "layout:…"}]}`: the whole list each time, a new one's id, table and addresses made from its name. A post of it is a record in its `table`, published with Publish Post as any post is; **List Posts** with its Post Type lists them. One with posts published can't be taken away. Posts itself has an index page too: Update Site's `index_template` and `index_address` (`/posts/`).

**A tag's own templates** are Update Site's `tag_templates`, the whole list each time: `[{"tag": "news", "template": "layout:…", "post_template": "layout:…"}]`, its tag page's and its posts' Web Template, over the site's. A post is drawn in its own `template`, else its first tag's post template, else its post type's, else the site's. **Rename Tag** renames a tag in every post that has it, its own templates and the Menu, publishing again the posts that were published as they are, so its tag page follows; **Delete Tag** takes one off every post that has it, its own templates and the Menu, and its tag page goes. Update Site's `language`, a BCP 47 tag (`en-CA`, `fr`), is what every page's `html lang` and the feeds say; empty, JIG's own.

## Pages

A **Page** is a layout (`"type": "page"` in List Layouts) that **belongs to one site**: a draft there, listed in Get Site's `drafts` with its address, until it's published. **New Page** makes one in a site, a draft at its name made an address (or the Address given); build it with the Layouts skill, then publish it. **Set Page's Site** gives a Page to another site or changes its draft address; one published in its site is unpublished there first. Publish Page refuses a Page of another site, and a page Get Site marks `elsewhere` is that site's. A Page is drawn in a Web Template: its own (its `template`), `none` for none, or else the site's **page_template**, which Update Site sets. The template's header, footer and menus are drawn around it, and its own components go in the template's Slots, each naming its slot (`"slot": "Content"`, Content when it names none). A Page with neither is drawn alone. A template can itself be drawn in a parent template (the Layouts skill): a site template with the header and footer around a Page Template and a Post Template, so pages and posts share them; Get Layout's `template` on a web template names its parent, which must have a Slot. A post's own fields beyond title, body, date, tags and summary (a product's `price`) reach its template's parameter of the same name, and outer templates through it. **Publish Page** draws one at an address in the site, its draft address unless the user wants another: `/` the home page, `/about/` a page of its own; its Parameters are given by name, and what's there is replaced. Unpublished, it's a draft of the site again. **Move Page** moves one, leaving a redirect; **Unpublish Page** takes one down, or a redirect away. Its Still output names what a reader can't use on it: a published page runs no workflow, so only a Search, a Form's fields, Tabs, Accordions and Carousels, and a Button with a Link work there.

## Links between pages

Link to a page of the site by what it is, never a typed address, so the link follows it when it moves: `page:<layout key>` for a Page (`post:<record id>` a post, `tag:<tag>` a tag page), as a Link List item's, a Button's, a Feed Item's or a Thumbnail's Link, a Form's `then` (where a visitor goes once it's sent), or in Markdown (`[About us](page:layout:…)`). JIG makes each relative to the page it's on as it's published, opened in the same tab, and draws again what links to a page that moves. One not published yet links nowhere, and Publish Page's Unlinked names it: publish it, and the pages linking to it follow. For a menu, give the template a parameter named **Pages** bound to a Link List with Direction `across`: it's given the site's pages, each a Title, Link and Current; Update Site's `menu`, a list of targets, sets which and their order (none: every top Page by its Order, then title; **Set Page Order** gives a Page its Order, lower first, 0 for none).

A Page can be **under another** of its site, a subpage: New Page's Parent makes one under it, at its name under the parent's address (`/about/team/`), and **Set Page's Parent** puts one under another, or at the top with none, moving it there. Moving a parent (Move Page, or a draft's address) moves every Page under it whose address is under its, each leaving a redirect; one given an address elsewhere stays. A loop, or a parent in another site, is refused. Get Site's `parents` maps each Page to its parent, by layout key. A template parameter named **Breadcrumbs** is given a subpage's way down from the home page, each a Label and Link (none for a page at the top): bind a Link List with Direction `across` to it, and its Visible to it too, so it shows only on subpages. Post types have no sub-types: group posts with tags.

**A list of posts anywhere**, a sidebar's "five newest tagged News" say, is a Link List, List, Timeline or Repeat whose **Source** is `posts` (static bindings of its properties `source`, `posts_type`, a post type's id or name or empty for every type, `posts_tag`, `posts_count`, 5 at first, `posts_order`, `newest`, `oldest` or `title`, and `posts_exclude`, true to leave out the post it's on): its Items are filled with the site's published posts when its page is published, and the page is drawn again when they change. On a dashboard's widget, `posts_site` names the site (its key, id or name), and `posts_status` can be `draft`, `scheduled` or `all` as well as `published`: those three only inside JIG, as a page with one is refused when it's published. **Published Posts** lists what one would show, with the same Status, each with its record's `id` and `status`.

## More than one language

A site can be in several languages: Update Site's `language` is its main one, and `languages` its others, a list of tags (`["fr", "pt-BR"]`). The main language's pages are at the site's top (`/about/`), each other's under its tag lowercased (`/fr/about/`), so adding one later moves nothing. **New Translation** makes a Page's or a post's translation in one of them: a copy, a draft, linked to the original, a Page named with its language at the original's address under the prefix, a post a new record with the original's address there. Then rewrite its text in that language (the Layouts skill's Update Layout for a Page, renaming it too, as its name is its title; Update Record's `title`, `body` and `summary` for a post), and publish it as any other: an address given without its prefix is put under it. Each language's pages list only its own: Latest, Related, a Posts list and Breadcrumbs, and Pages, whose Menu items each show their version in that language. A page in no other language is left out of its lists. **Set Translation** sets a Page's or post's language and original, to link pages made apart. Get Site's `translations` maps each page and post not in the main language, or a translation, to its `language` and original (`of`). The main language can't change once a page is published in another, and a language with pages can't be removed. Each language has its own tag and index pages, feeds and search under its prefix, and Published Posts' `language` lists one language's posts. A link to a page of the site (`page:<key>`) goes to its version in the language of the page it's on once that's published, so a translation's copied links need no change; each page's head names its versions for search engines, and a Language Switcher component (the Widgets skill's) links them.

## What a page says where it's shared

Each page's `<title>` is its own with the site's (`About · Garden Notes`; the home page the site's name alone), and its description its layout's, a post's `summary`, or else the site's **description**. Update Site sets the site's `description`, its **icon** (shown in a browser's tab) and its **image** (shown with a link to its pages where they're shared), each an image resource (`image:<id>`) or a picture's file: `{"description": "Notes from a small garden", "icon": "image:…"}`. A post's own `image` field, a resource, a file or a web address, is over the site's. A shared picture, the sitemap and each page's whole address need the site's **address**, so suggest setting it once it's known. Every published page follows these at once, without being published again, and so do the site's `sitemap.xml`, `robots.txt` and missing page. Update Site's `source_link`, `true` or `false` (off at first), ends every page with a link to JIG's source code, for whoever runs a modified JIG for others.

## Public or unlisted

A page is **public**, or **unlisted**: at its address for whoever has the link, but in no list of posts, tag page, feed or search, and asking search engines not to index it. **Set Visibility** changes a published page or post's, by its address. A draft is made unlisted by its record's `"unlisted": true`, and is published that way. There's nothing private: anything published can be read by anyone with its address, so a page the user wants kept to themselves isn't published at all.

## After a look changes

Changing the site's theme or template, or a layout (a template around others too), changes only what's published next. Get Site marks each page `behind` that's drawn from what's changed since; **Publish Again** draws those (Addresses, or empty for every page) as they're published, in the background, about half a second a page. Say how many it's drawing.

## Saying what you did

Name the post or page and its address, and its web address when the site has one. A site with no address and the public server off has none yet: say the page is published, and that the user sets the address, or turns the public server on, in the Sites editor's Settings or Preferences › Environment (`JIG_PUBLIC_PORT`). The user sees and changes all of it in the **Sites** editor.
