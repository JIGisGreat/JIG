# Sites

> Status: Implemented: a site, its folder and theme; Pages published, unpublished and moved, drafts in their site, and subpages in their Order; posts and post types drawn in web templates, scheduled and moved; templates drawn in templates, slots and starters; latest and related posts, tags renamed, tag pages, feeds and search; a site's Language, and more than one language, Pages' and posts' translations under each language's prefix, each language published as its own with a Language Switcher and `hreflang`; links kept by page and the Pages menu; pictures, background effects and publishing basics; Forms; what a visitor can use; public or unlisted pages, published again; a server of its own; the [Sites editor](../../editors/sites/README.md) and the Sites skill.

A **site** is pages people outside JIG can read: a blog an agent writes, or JIG's own website.

JIG doesn't serve a site from the app. A page is **drawn when it's published**, by the same Chromium that renders layouts, into a folder of plain files. A small server of JIG's own serves that folder to the public ([The public server](public-server.md)), on its own or behind the user's reverse proxy. So a visitor never reaches the app, its API or a workflow, and can't make JIG do work: the files are the cache.

WordPress is the reference for what a site holds: pages, posts, addresses and visibility. A static site generator such as Hugo is the reference for how it's made. The [Sites editor](../../editors/sites/README.md) is where a site is run, and the [Layout Editor](../../editors/layout-editor/README.md) builds its pages and templates.

## Its pages

- [Building a site](building-a-site.md): what a site is made of, web templates and document templates, what a template is given, slots, and templates drawn in templates.
- [A site](a-site.md): what a site holds, starting from a starter, a site's Pages and subpages, their Order, and the nodes.
- [Publishing](publishing.md): publishing a Page, pages that read at any width, links between the site's pages, pictures, background effects, unpublishing and moving, and visibility.
- [Publishing basics](publishing-basics.md): what a page's head says, the sitemap and robots, the missing page, the source code link, and a site's Language.
- [More than one language](languages.md): a site's other languages, each under a prefix of its tag, a Page's or a post's translations, what happens when an original goes, each language's lists, and each published as its own, with its links, `hreflang`, feeds and the Language Switcher.
- [Posts](posts.md): posts as records, tags, post types, tags' templates, what spans pages, tag pages, feeds, and search.
- [Forms and visitors](forms.md): Forms sent to the public server, their limits, and what a visitor can use on a page.
- [The public server](public-server.md): turning it on, what it reaches and sends, and running it behind a reverse proxy or in Docker.
- [Departures and open questions](departures.md): where sites depart from WordPress, and why; and what's still open.
