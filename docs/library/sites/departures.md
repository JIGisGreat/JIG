# Departures and open questions

> Status: Implemented.

Sites follow WordPress for what a site holds: pages, posts, addresses, visibility. This page lists where they depart from it on purpose, and why, and what's still open.

## Departures from WordPress

| WordPress | JIG | Why |
|---|---|---|
| Pages made by PHP for each visit | Drawn once, when published | A visitor can't make JIG do work or reach the app, and the files are the cache |
| A theme's 404 template, a site icon in the Customizer, Open Graph and sitemaps from plugins | The design system's 404 page drawn in the site's theme, an Icon and Share Image in Settings, and the head, sitemap and robots.txt built in | What a public site needs is there without plugins; a site's own missing page later |
| The site is the app | The site is a folder the app writes | The public reaches a server of its own, which reads only that folder, never the app |
| One site per install, or a network of them | Any number, by their addresses' names on one port | One public server to run, and a site read by its id before it has a name |
| Posts in the site's own database tables | Records in a user table the site names | Agents and nodes write posts with the record operations they have |
| Editing a published post updates it | Published again only by Publish Post | A record write has no hidden side effect; List Posts says which have changed |
| Widgets and the Loop show posts as a page is asked for | Parameters named Latest, Related, All Tags given when it's drawn, and the pages they touch drawn again | Nothing is worked out for a visitor; a page lists what's published |
| A Navigation block's page links worked out as a page is asked for | A Link kept by page (`page:<layout key>`), made relative to the page as it's published, and what links to a page drawn again when it moves | A visitor can't make JIG do work, and the site works under any path |
| The Columns block's Stack on Mobile, below 782 pixels of the window | A Grid's Columns on a Phone, below 600 pixels | A phone's width, so the Layout Editor's preview of a phone shows it; and fewer columns rather than only one |
| A template has one Post Content block, its page's content edited inside the template | Named Slots, each of a Page's components naming the one it fills; the Page edited in the Layout Editor with its template locked around it | A header, a hero and a sidebar filled per page without a block of its own for each |
| A theme ships its templates, and a site has one theme at a time | A starter's templates appended into the user's library and made the site's, changed there as any layout | A site's look is its own layouts, so two sites never share a change, and a starter is only where a site begins |
| A theme's template parts (header, footer) included by each template, and a block theme's templates editing their own copy | A web template drawn in a parent template, its own components in the parent's slots, to any depth | The header and footer are made once in a site template, and each kind of page's template is a layout like any other, with its own style |
| Changing the permalink structure moves every post at once | A post published keeps its address; the Post Address is for those published next | A published page is a file drawn once; Move Post moves one, leaving a redirect |
| A page's parent, its permalink under the parent's; moving the parent changes its children's permalinks | A Page's parent kept by page; moving it moves what's under its address, each leaving a redirect; one typed elsewhere stays | A published page is a file at an address a reader has, so each move leaves its way on, and an address chosen by hand isn't changed behind the user's back |
| Breadcrumbs from a plugin or a block theme's block | A parameter named Breadcrumbs, given when a page is drawn | As Latest and Pages are: a template binds it, and nothing is worked out for a visitor |
| Custom post types registered in code, with archive and single templates in the theme's files; a category's or tag's template by its file name | Post types set in the site's Settings, each with its table, address, Post and Index Template and feed; a tag's own templates beside them | A site's streams are the user's to make without code, and a template is a layout, as every page's is; tags span the types, as one search does |
| Related posts are a plugin's | Built in: most tags shared, then nearest in date | A new post redraws only its neighbours |
| Search asks the server | The page's own script reads a published index | A visitor can't make JIG do work; the public server runs nothing |
| A form plugin, its entries in its own tables, a captcha service | A Form component, its submissions records in the site's table, the visitor's browser proving work | Agents and nodes read them as they read any record, and nothing of a visitor's goes to another service |
| A site's language from Settings › General, and several only by a plugin, each with its own way of addressing them | A Language in Settings; several planned as the main language at the top and each other under a prefix (`/fr/about/`) | Addresses given out at launch never change when a language is added |
| Public, Private and Password Protected | Public or Unlisted | A static site can't check who's reading, and the public server holds no secret |
| A Cover block's overlay and a fixed background; moving backgrounds from a plugin | A Picture's Dim and Blur, and the window's own effects over a page or a section, kept in the window as it scrolls | The effects people already set behind editors, drawn by the same code; the still ones are CSS and the moving ones one small script, still for less motion |
| A widget runs PHP, or a block its own script, for each visit | A widget shows what its workflow gave when published; Tabs, Accordions and Carousels move by the site's one script, and other controls stay as they start | A visitor can't make JIG do work, and a page carries no runtime of the app's |

## Open questions

- **A site's own missing page:** a Page of its own, drawn in its template, rather than the design system's 404 page ([A missing page](publishing-basics.md#a-missing-page)). Later.
- **Settled (November 2026):** no Private or Password Protected pages ([Visibility](publishing.md#visibility)); and what a published page's controls do ([What a visitor can use](forms.md#what-a-visitor-can-use)).
