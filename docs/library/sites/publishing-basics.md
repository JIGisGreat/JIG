# Publishing basics

> Status: Implemented (`operations/site_files.py`, `sites/head.py`); Planned: a site in more than one language (v0.9).

What makes a published site a proper public one, besides its pages: what each page's head says, its icon, its language, its light and dark sides, the files search engines read, a page for an address that isn't there, and a link to JIG's source. Each is kept up as the feed is, at the end of every [spread](posts.md#what-spans-pages), in the background (`operations/site_files.py`). So a page published, moved, unpublished or made unlisted, or a change to the site, is followed within moments.

## What a page's head says

**The title** is the page's own with the site's: `About · Garden Notes`.

- The home page's (`/`), or one named as the site is, is the site's name alone, as a home page names itself by its site.
- A Page's own title is its layout's name, a post's its title, and a tag page's its tag.

**The description** is the Page's layout's description, or a post's Summary, or else the site's **Description**, so the home page says what the site is.

**What a link shows where it's shared**, Open Graph's and a card's: `og:site_name`, `og:title` (the page's own title), `og:type` (`article` for a post, `website` otherwise), `og:description`, and `twitter:card`, a large picture when there is one.

**The share picture** is a post's own, its record's `image` (an image resource, a file, or a web address kept as it is), or else the site's **Share Image**. It's made no wider than 1,200, as a JPEG, or a PNG if it's see-through.

**The icon** is the site's **Icon**, `<link rel="icon">`, made a PNG no larger than 256 pixels a side. An SVG is refused: it can hold scripts, and nothing here draws one.

Both pictures are copied into `assets/` by their contents, as a page's pictures are, and a site naming an image resource is its [user](../../editors/resource-manager.md#users).

**A whole address needs the site's.** The canonical link, the feed's, `og:url` and `og:image` (a share picture from the site's files) are left out until it's set, as the Settings view says. The title, description, icon and the rest are there from the first.

**Kept true in place** (`sites/head.py`). The head, from its title to its generator line, is said again in each page's file whenever what it says of the site changes, without drawing the page again. That's the site's name, address, description, icon, share picture or [Language](#language), kept as a hash (`headed`), with the post types' names when there's more than one. A page moved has its own head said again from where it is. A page published before heads were kept has its canonical and feed links taken into it as it's said again.

## Language

**A site's Language** (`language`) is the language its pages are written in, a BCP 47 language tag: `en-CA`, `fr`, `pt-BR`, `zh-Hant-TW`. It's what each published page's `<html lang>` says, so a browser, a screen reader and a search engine read it in that language, and its feeds' `xml:lang`.

- **With none**, a page says JIG's own language, the one the editor speaks as it's published, and its feeds say none. Settings shows which that is.
- It's tidied as it's set (`en_ca` is `en-CA`, `ZH-hant` is `zh-Hant`), and anything that isn't a language tag is refused, saying so (`sites/language.py`).
- **Changing it** says it again in every page's head in place, as the rest of the head is, without drawing the pages again, and the feeds are written again. Cleared, the pages keep what they said until they're published again.

### Planned: more than one language

For v0.9.

**A site in several languages** keeps its main language at its top and each other one under a prefix of its tag: `/about/` in English, `/fr/about/` in French. So a site made in one language at its launch gains others later without an address it has given out changing, and no link to it breaks.

- A Page or post has a copy for each language, linked as one, each published at its own address with `<link rel="alternate" hreflang>` naming the others, and the sitemap listing them as alternates.
- The menu, tag pages, feeds and search index are each language's own; a page with no copy in a language is left out of that language's lists rather than shown in another.
- The main language can't change once a page is published in another, since that would move every address.

## Light and dark

**A site's Side** is the side of its theme a page with no theme of its own is drawn on: **Light** (at first), **Dark**, or **Both**.

- **Both** follows each reader's system. A published page carries both sides of its theme in its theme's stylesheet, the light side unless the browser says the reader prefers dark (`prefers-color-scheme`), so it needs no script.
- **A Theme Switch**, a component among the Controls' Actions, lets a reader choose: a button that switches the page to the other side, remembered in their browser (`localStorage`) for every page of the site, and for that site alone, as its key includes where the site's pages are served. Its script (`sites/sides.js`, copied into `assets/` and named by its contents, as the search's is) is linked from pages with a switch, and from every page of a site on Both, and runs as the head is read, so the side shown is set before the page is drawn. It sets `data-side` (the reader's choice), `data-theme` and `color-scheme` on `<html>`, so the design system's styles and the browser's form fields and scrollbars follow the side shown, and follows the reader's system as it changes while they've chosen none.
- **A page's `<html>`** says `data-theme` and a `color-scheme` meta of the site's side: `light`, or `dark`; on Both, light and `light dark` until the script says which side is shown.
- On a site drawn on one side, or a page with a theme of its own, a Theme Switch is left out of the published page, as there's nothing to switch to.
- **A page with its own theme** keeps its own theme and side.
- **In the Layout Editor**, a Page or Web Template of a site on Both is shown on its light side; View › **Dark Side**, or pressing a Theme Switch on the canvas out of Edit mode, shows the dark side, as a reader whose system is dark sees it.
- What's drawn as a picture as it's published, a chart's colours, is drawn on the light side.

## Sitemap and robots

**`sitemap.xml`**, beside the pages, lists every page that isn't unlisted by its whole address, with the day it was last published. A sitemap needs whole addresses, so it's written only once the site has an address, and removed without one, as the feed is.

**`robots.txt`** lets every search engine in and, with the address, names the sitemap. An unlisted page asks not to be indexed in its own head instead, which a search engine has to read the page to see. A site served under a path (`https://example.com/blog`) has its `robots.txt` there, which search engines don't read: the host's own is where to name its sitemap.

Both are removed when the site has no page.

## A missing page

**An address that isn't there** is answered with the site's **missing page**: the design system's 404 page (`ErrorPage.svelte`, the app's own error page's), drawn by the publish page in the site's theme and side. It shows its first line rather than one at random, and its button goes to the site's home.

- It's written at the site's top as `404.html`, as static hosts look for it.
- Its files are named from the path the site's address gives (`/assets/…`, `/blog/assets/…`), since it's sent for any address however deep.
- It asks not to be indexed.
- The public server answers a missing address in a site with it and a 404, its files named from where the site is read (`/<id>/assets/…` before it has an address).

**Drawn again** only when what it's drawn from changes: the site's theme (as it was when it last changed or published; editing the theme catches up at the next publish or site change) and side, name, icon and address, and JIG's version, whose design system draws it. It's removed with the site's last page.

**Later:** a site's own missing page, a Page of its own in its template ([Open questions](departures.md#open-questions)).

**At scale:** with 300 Pages and 500 posts published, pages of 30 KB:

- the sitemap (66 KB) is made in under a millisecond;
- saying all 800 pages' heads again after the site's description changes takes about 0.2 s;
- when nothing's changed, the site's own files are looked at in about 3 ms, and a spread with nothing to draw takes about 7 ms;
- the missing page is drawn once, in about half a second, as a page is.

## Source code link

JIG's licence, the GNU AGPLv3, asks anyone who modifies JIG and lets others use it over a network to offer those users their version's source (§13). A published site's visitors use JIG's public server, and send its Forms to JIG, so a site can offer it too.

**Its Source Code Link**, off at first, ends every page, the missing page too, with a small centred line, *Source code*. It links to where JIG's source is, the same address About JIG links ([deployment/releases.md](../../architecture/deployment/releases.md#source-code)).

It's a site's own setting rather than always there, since an unmodified JIG owes it to no one, and it's the site's design that a visitor sees. Whoever runs a modified JIG for others turns it on.

**Kept as the head is** ([What a page's head says](#what-a-pages-head-says)):

- A page published while it's on has it.
- Turning it on or off, or a JIG whose source address changed, says it again in every page in place, without drawing them again (`head.foot`, `with_foot`), and draws the missing page again.
- It's in English, the line JIG writes rather than the site's own text. A site that wants it in its own words or place turns it off and puts a link in its footer widget.
