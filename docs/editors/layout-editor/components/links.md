# Links

> Status: Implemented.

Where a component's Link goes: a web address or a page of the site, and the components that take one.

## Links

A **Link** is set in the sidebar as one of two kinds:

- **Web Address:** http(s) or mailto, opened in a new tab.
- **A Page of This Site:** picked from a list of the site's pages, Pages first, the home page (`/`) first of all, marked with a house, then posts and tag pages, each with its address. A page is kept by what it is (`page:<layout key>`), so the link follows the page when it moves. Once published, it's linked in the same tab ([library/sites/publishing.md](../../../library/sites/publishing.md#links-to-the-sites-pages)).

**Which site's pages.** The list is the site that's published the Page being edited; for a Web Template, each site that draws in it; with none known, every site's. A page picked that isn't published is marked *(not published)*: it links nowhere until it is. In the app (a dashboard, a widget), a page of a site links nowhere, and anything else typed is drawn, not linked.

**A Form's Then Go To** is set the same way. A page picked is where the published form sends a visitor, followed when the page moves. A web address typed sends them there, and an address in the site (`/thanks/`) still works ([library/sites/forms.md](../../../library/sites/forms.md#forms)).

**A Link List's items** are edited as a list, each a Label and a Link, added, removed and moved up or down. Or they're bound to a list, as any property is (a site's [Pages](../../../library/sites/publishing.md#links-to-the-sites-pages), for a menu).

- **Direction** lays them Down, or Across and wrapping, as a menu.
- **Breadcrumbs** draws it as a trail: across, in small, quieter text, with a › between the items (‹ right to left). The last item is the page it's on, as plain text with `aria-current="page"` rather than a link. The whole is in a `nav` named *Breadcrumbs*, the same in the app and on a published page.

**An Image with a Link** is a link around the picture, as a Thumbnail's is: a header's logo going to the home page. It's the same Link, checked the same way: a web address opens in a new tab anywhere, a page of the site in the same tab once published, and anything else (a `javascript:` address) is drawn without a link. Its Alt Text is the link's name, read out. In Edit mode a click selects it.

**Buttons with a Link.** A **Button** or **Icon Button** with a Link is a link drawn as the button on a published page. In the app its Press fires as before, a web address opens in a new tab, and a page of a site does nothing.

**Markdown's links.** On a published page, a **Markdown** component's links to the site work too: relative ones, `/about/` (the site's own address, made relative), and `page:<layout key>`. In the app, and everywhere else Markdown is drawn, only http(s) and mailto are links.
