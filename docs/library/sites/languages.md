# More than one language

> Status: Implemented: a site's other languages, Pages' and posts' translations, their addresses under each language's prefix, each language's own lists, and each published as its own, each post type's name in each language, with its links, `hreflang`, tag and index pages, feeds, search index and sitemap, a Language Switcher and the Sites editor's lists by language (`sites/translations.py`, `sites/language_lists.py`, `sites/language_links.py`, `operations/site_languages.py`, `operations/site_language_settings.py`).

A site can be written in several languages: its main one, and others beside it. This page covers a site's languages, where each one's pages are, a Page's or a post's translations, what happens when an original goes, the lists each language's pages are given, each language published as its own, a post type's name in each language, the Language Switcher, and the nodes. A site's main language is its [Language](publishing-basics.md#language).

WordPress with Polylang is the reference: each translation is a page or post of its own, in a language, linked to the others as one group.

## A site's languages

**Its other languages** (`languages`) are language tags beside its main Language, tidied as the Language is: `fr`, `pt-BR`. A site has at most 50.

- **They need a main one.** A site with other languages has its Language set, and its main language isn't among them: "A site in more than one language needs its main Language first".
- **The main language can't change** once a page is published in another, since the pages at the site's top would say the wrong language: "The site's main Language can't change while a page is published in another language".
- **Adding one** is refused while a page or a draft of the main language is at or under its prefix (`/de/` before German is added): its address would become German's.
- **Removing one** is refused while a page is published under its prefix ("fr has a published page, /fr/about/: unpublish it first") or a draft Page is in it ("delete it, or choose another Language for it"). A draft whose layout is deleted doesn't count, and goes. Its posts not yet published go back to the main language; a translation into the main language of one that did is a page of its own, as a group has one of each language.
- **Update Site** sets them with the rest (`languages`, a list, or tags separated by commas or spaces), and the Sites editor's Settings as **Other Languages**, beside Language. One that isn't a language tag refuses the whole change, naming Other Languages.

A site's format went to 5 with them ([Format](a-site.md#a-sites-pages)). An older site has none, and reads as it did: one language, everything at the top.

## Addresses

**The main language is at the site's top, each other under a prefix of its tag**, lowercased: `/about/` in English, `/fr/about/` in French, `/pt-br/about/` in Brazilian Portuguese. So a site made in one language at its launch gains others later without an address it has given out changing, and no link to it breaks.

**A page's language is where it's published.** An address under a language's prefix is that language's, any other the main one's. JIG keeps this true wherever an address is given (`_placed_in`):

- **A new Page takes the language its address is under**: New Page at `/fr/salut/` makes a French one, as Set Page's Site does for a Page that joins a site there. One under a parent is in its parent's language.
- **Publish Page, Publish Post, Move Page, Move Post, Set Page's Site and Set Page's Parent** put a page in another language under its prefix when it's given without it: a French Page published at `/about/` is at `/fr/about/`.
- **An address under another language's prefix is refused**, the main language's too: "/fr/x/ is under /fr/, where “Blog”'s fr pages are: this one is in en-CA".
- **A post with no address of its own** is given the site's post address under its language's prefix: `/fr/2026/bonjour/`.
- **A site's post and index addresses** ([Post Address](a-site.md#what-a-site-holds), each post type's [Address and Index Address](posts.md#post-types)) are the main language's, so none is under a prefix: Update Site refuses it, and refuses adding a language whose prefix one is under. A post titled `fr` doesn't take `/fr/`.
- **A language's home** is its prefix, `/fr/`: its title is the site's name alone, as the home page's is, and it's the first of its Breadcrumbs.

## Translations

**A Page or a post has a language**, the main one at first. The site keeps each one that isn't in the main language, or is a translation, by target (`translations`: `page:<layout key>` or `post:<record id>`), with its `language` and the original it's a translation of (`of`). Those in the main language with no original have no entry.

**A translation is a Page or a post of its own**, its own layout or record, drawn, published, moved and unpublished as any other. Its original and the original's other translations are one **group**; a translation of a translation is of its original, so a group never nests.

**New Translation** (`new_translation`) makes one in one of the site's languages, the main one's too (a page first written in French translated into English):

- **A Page's** is a copy of its layout, named from its group's original with its language (*About (fr)*, and *About (de)* even when copied from the French one), a draft of the site at the original's address, without any language's prefix, under the language's (`/fr/about/`, `-2` and on when that's taken). Its parent is the original's parent's translation in that language when there is one, and its Order the original's. Its name is its title in menus, breadcrumbs and its head, suffix and all, so readers see *About (fr)* until it's renamed. The suffix tells the copies apart in the Layout Editor, and the Sites editor asks for the rename as the copy is made.
- **A post's** is a copy of its record in the same table, a draft, with no date, its address the original's under the prefix when it had one and it's free.
- **Refused** for a language it's in already, one the site hasn't ("“Blog” isn't in de: add it to its Languages first"), and one its group has already: "“About” has a translation in fr already: “About (fr)”". A member whose layout or record is gone doesn't count.

**The suffix follows the language.** When Set Translation (or the sidebar's Language) changes a draft Page's language while its name is still the one New Translation gave it (*About (fr)*), the suffix changes with it (*About (de)*). A name given since, or an original renamed since, is kept as it is.

**Set Translation** (`set_translation`) sets a Page's or a post's language, and its original (`of`; none, a page of its own), to link pages made apart. A draft Page moves under its new language's prefix, and a post's record's address follows. A draft Page's parent stays in its language: it goes under its parent's translation in the new one, or, with none, to the top. Published pages in the group have their heads, Language Switchers and links brought up to date. It's refused for:

- one published in another language, whose language is where it's published: "unpublish it first";
- one with translations of its own made another's, as a group doesn't nest;
- a group with one in that language already, an original's own group too;
- a draft Page with subpages, which would be left in the other language.

**Subpages and languages.** A Page's parent is in its own language: Set Page's Parent refuses another's ("“About” is in another language"), and New Page under a French Page makes a French one.

## When an original goes

**Its translations stay sound**: each is a page of its own, so nothing of theirs is taken down or moved.

- **Unpublished**, the original is a draft again, as any page is; its translations stay published.
- **Deleted** (its layout or record), its translations keep naming it as their original, so they're still one group, and New Translation of one of them joins it. Made again with the same id (undo), it's their original again.
- **A translation deleted** leaves its group, so another can be made: its entry is dropped (a deleted original's too, once it has no translations). One still at an address, published or a draft Page's, keeps its language, as that's where it is. Made again with the same id, it's a page of its own until Set Translation links it (New Translation's redo does).
- **Two of one language in a group** (a deleted original's replacement): the one published in it is the version linked, else a draft Page.
- **Given to another site**, its entry leaves this site, and its translations here stay one group, as for one deleted. In the other site it's a page of its own, so a name still ending as New Translation named it, *About (fr)*, loses the ending (or takes the ending of the language its new address is under). Undoing the move puts the entry back, its language, original and name.
- **Set Translation** with no original makes a translation a page of its own, out of its group.

## Lists

**Each language's pages are given its own lists** (`sites/language_lists.py`): a French page's Latest, Related and Posts lists are of French posts, its Breadcrumbs of French Pages from the French home, and its **Pages** of French Pages. A page with no version in a language is left out of that language's lists, rather than shown in another.

- **A Menu names originals** (or any page), and each language's Pages shows each item's version in that language, in the Menu's order; an item with none there is left out. With no Menu, it's every top Page of the language by Order then title.
- **Published Posts** lists one language's posts, given its tag (`language`), the main language's without one; the Layout Editor's canvas shows a translated Page's lists in its language.

## A post type's name

**A post type can be called something else in each language** (`type_names`): by the type's id, a name for each language tag, `{"posts": {"fr": "Articles"}}`. Where a language has none, the type's own name is used (*Posts* for the first), so an older site reads as it did.

- **It names** that language's index page (its title), a post type's own feed (in the feed's title and the pages' heads; Posts' feed is the site's, titled with the site's name) and the **Type** its Index Template is given. The main language's is under its own tag, so a French site can call Posts *Articles* too.
- **A Posts list's type** still matches the type's id or own name.
- **Setting it:** Update Site's `type_names`, all at once, or Settings' **Names by Language**, shown once the site has its main Language, each field labelled by type and language (*Posts · Français*): Posts in every language, and each other type in the other languages, as its Name is the main one's.
- **Only the site's own.** A tag that isn't one of the site's languages, a post type it hasn't, or another type than Posts in the main Language, is refused. Removing a language or a post type drops its names.
- **A new main Language** takes the old one's names (Posts') to its own tag, unless it has a name there already or the old one stays as another language; with no Language, they go. Undo in the editor puts them back.

## Published in each language

**Each language is published as a site of its own under its prefix**, beside the others (`sites/language_links.py`).

- **Links.** A link to a page of the site (`page:<key>`, `post:<id>`) goes to that page's version in the language of the page it's on, where one is published, else to the page itself. So a translation's copied links go to the translations once there are some, without changing them. A link to a tag page (`tag:<tag>`) or an index page (`index:<type>`) goes to its language's own, else the main language's.
- **Tag pages** are each language's own, under its prefix (`/fr/tags/chats/`), listing its posts with the tag; its All Tags link them.
- **Index pages** too (`/fr/posts/`), once the language has something else published, as the main language's are once the site has.
- **Feeds** are each language's own, beside its home (`fr/feed.xml`, `fr/feeds/<id>.xml`, `fr/feeds/all.xml`), saying its language (`xml:lang`); a page's head names its language's. So is the **search index** (`fr/search.json`), which a page's Search reads. An address under a prefix can't start with these: "An address can't start with /fr/feeds/".

**Drawn again only where it's needed.** A page keeps where each link went as it was drawn. When a translation is published, moved or unpublished, the next spread draws again only the pages of its language that link its group, whose links now go elsewhere; the rest are as they were.

### Versions and `hreflang`

**A page's versions** are its group's members published in each of the site's languages, its own among them. The [Language Switcher](#the-language-switcher) links every one, unlisted too; search engines are told only of listed ones.

- **Its head names them**, whole addresses once the site has one: `<link rel="alternate" hreflang="fr" href="…/fr/about/">` for each, and `x-default` the main language's, so a search engine sends each reader to theirs. A page with no other version names none.
- **The sitemap** names them beside each page's address (`xhtml:link`, in the sitemap's `xhtml` namespace).
- **Unlisted** versions are named in neither, and an unlisted page's head names none, as a search engine is told of no unlisted page.
- **Kept true in place.** Each page keeps what its head names, as a hash (`alternates`). When a version is published, moved, unpublished or made unlisted, the heads that name it are said again at the end of the spread, without drawing the pages again.

### The Language Switcher

**A Language Switcher** (Controls › Navigation, in the Layout Editor) links a published page's versions, each named in its own language (*Français*), or by its tag (**Show**: Names or Tags).

- **Its own language** is shown marked, not linked, or left out (**Current** off).
- **A language the page has no version in is left out**, rather than linking that language's home. A reader switching languages expects the same page, and one that isn't there would be a surprise; a Menu or a Link can name each language's home.
- **Unlisted versions are linked too**: a reader on a page may go to any version of it. Only the `hreflang` and the sitemap leave them out.
- **Its Label**, read out, is empty at first, and reads *Languages* in the page's language, not JIG's: *Langues* on a French page. A published page has no translation catalogue, so the word is a table by the tag's language (`site-links.ts`' `languagesWord`); for a language not in it, the switcher is read out as its languages' own names.
- **Drawn as it's published**, from the versions the engine gives the page, as plain links: it needs no script. The page keeps them among its links, so it's drawn again when one is published, moved or unpublished.
- **On the canvas** it shows the site's languages, the Page's own marked, linking nowhere; a layout of no site's shows JIG's language and one beside it.

## Publishing

- **Its `<html lang>`** is its language's tag, or the site's Language for the main one, as it's drawn and whenever the heads are said again ([Language](publishing-basics.md#language)).
- **Nothing is drawn again** when a language is added: nothing is under its prefix yet.

**At scale:** in a site of 600 Pages, 200 in each of three languages, working out every language's lists takes about 3 ms, New Translation about 0.1 s, and a spread with nothing to draw about 0.25 s, against 0.7 s for 600 Pages in one language, whose lists are three times as long. With those 600 published, each linking a Page of the main language, and 60 posts: a spread with nothing to draw takes about 0.04 s, the sitemap (240 KB, each page with its versions) about 10 ms, and every page's versions about 2 ms. Publishing that Page's French translation draws again the 200 French pages that link it and nothing else, and the heads of its two versions are said again in place.

## Nodes

In the Add menu's Design › Sites, with the Sites skill's tools ([Nodes](a-site.md#nodes)):

| Node | What it does | Endpoint |
|---|---|---|
| **New Translation** | A Page's or a post's translation in another of the site's languages, a copy, a draft in its group | `POST /api/sites/{id}/translations/new` |
| **Set Translation** | A Page's or a post's language and original set, a draft Page moved under its prefix | `POST /api/sites/{id}/translations/set` |
| **Published Posts** | What a Posts list would show, of one language by its **Language** | `GET /api/sites/{id}/posts/listed` |

**In the Sites editor**, a row's right-click and the Page menu offer **New Translation**, a language each, the group's own greyed, once the site has other languages; it's an undo step that deletes the copy. The sidebar sets a row's language and original with Set Translation, greying the languages the group has, and lists its other versions by language name. Each row shows its language, and the header's filter narrows the lists to one ([Languages](../../editors/sites/list-and-sidebar.md#languages)).
