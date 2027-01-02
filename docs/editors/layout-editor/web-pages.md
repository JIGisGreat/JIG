# Pages for a site

> Status: Implemented (`SlottedCanvas.svelte`, `FlowSheet.svelte`, `page-marks.ts`).

A site's Pages, and the web templates its Pages and posts are drawn in, are layouts that flow at the reader's width. What a site is, and how its pages are published, is in [library/sites](../../library/sites/README.md). This page covers the Layout Editor's side: web templates and their slots, editing a Page inside its template, previewing at a phone's, a tablet's or a desktop's width, and the marks for what a published page can't use.

## Web templates

A **Web Template** (`web_template`) is what a site's Pages, posts and tag pages are drawn in ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#web-templates-and-document-templates)).

- **It flows** at the reader's width and has no page size; the Layout tab says so in the page size's place.
- **Its theme**, with none, is the site's (The Site's).
- **What It's Given**, in its Layout tab, lists what a post's and a tag's template are given by name (Title, Body, Date, Tags, Summary…), each with **Add a component bound to it** ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#what-a-web-template-is-given)).
- **It's marked** for what a published page can't use, as a Page is ([On a published page](#on-a-published-page)).
- **Made the other kind,** a layout follows: a Web Template loses its page size and its components their places, and a Document Template is given Slides 16:9.

- **Its empty values show samples** while it's built ([Samples while it's built](#samples-while-its-built)).

**A Slot** (Layout › Arrange, offered only in a web template) marks where a Page's own components, or a post's Body, go. Its **Name** (Content at first) is what they name to fill it ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#slots)). In the template it's drawn as a dashed place with its name.

**Drawn In**, in a web template's Layout tab, is the template it's drawn in, its parent, or **None**, drawn alone, as at first ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#templates-in-templates)). A site template with the header and footer, say, holds each kind of page's template.

- A template drawn in this one, however far in, is offered greyed, *(drawn in this one)*, since the engine refuses a loop.
- So is one with no Slot, *(has no slot)*, since nothing could be drawn in it. One that loses its last slot later still draws, the canvas bar warning that it has none.
- **Open** shows the parent.
- With a parent, its own components on the page itself fill the parent's slots as a Page's do, each naming its Slot in the Component tab.

**Format 6** read them apart: a Page Template with no page size is read up as a Web Template, and a sized one stays a Document Template (`layout_versions.py`).

## Samples while it's built

**A component bound to an empty parameter shows a sample** in a web template on the Layout Editor's canvas (`given-samples.ts`), so a Title added bound to its parameter is seen, and its font, size and colour can be chosen by eye. A sample is drawn in the component's own style, never dimmed, as the published page will draw a value.

| Parameter | Its sample |
|---|---|
| Title | *Post Title* |
| Date | `2026-02-01`, a day as a post's is given |
| Summary | A sentence |
| Body | Two paragraphs of Markdown and a heading between them, bold, italics and a link |
| Address | `/2026/post-title/` |
| Tag, Type | *Tag Name*, *Post Type* |
| Tags | Two tags |
| Related, Posts, Latest (a post type's too) | Three posts, each a Title, Link, Date and Summary, as the lists give them |
| All Tags, Pages, Breadcrumbs | Two tags, three pages, three levels |
| Any other (an Author) | Its name |

- **Only what's read takes one:** text (a Text's, a Markdown's, a Button's label) and a list's Items, and a Visible bound to one is shown. A picture, a link, a path or a choice is left empty, so an Image draws its own [placeholder](components/display.md#placeholders).
- **A value there is shown instead:** a parameter's default, or what a Page gives the template it's drawn in. So setting a default, a List's sample say, shows that.
- **Wherever a template is drawn on the canvas:** a Web Template alone, in its parent, or around a Page.
- **Never published.** The publish page draws a template with what it's given, so an empty value stays empty there.

## A page in its template

**Drawn in its template.** A Page that flows is drawn in its web template (its own, or its site's Page Template; `SlottedCanvas.svelte`), and through every template that one is drawn in ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#templates-in-templates)), as WordPress's template editing has it:

- Every template's components are locked and dimmed, as the template is saved, and still (its data sources don't run here).
- Each level's own components are in the slots of the level around it.
- Only the innermost slots, regions outlined in Edit mode, hold the Page's own components.
- Each level is one still instance.
- A web template with a parent is drawn in it the same way, its own components editable in the parent's slots.

**The bar above** names the nearest template, with **Edit Template**, which shows it here (Back returns), and a button for each one further out, *in “Site Template”*, which shows that one. A double-click on a template opens the nearest, and the right-click offers each.

**In Edit mode:**

- A click in a slot selects the Page's components.
- A click on an empty slot chooses it, so what's added next with nothing selected fills it. A component added after another fills the other's slot.
- The Component tab's **Slot** says which slot a component on the page itself fills, for every selected one at once.

**The Layout tab:**

- **Site** is the site the Page belongs to, a draft there until it's published, and given to another while it's a draft ([library/sites/a-site.md](../../library/sites/a-site.md#a-sites-pages)).
- **Template** is the site's (*Site's template: Frame*), **No Template** (drawn alone even when the site has a Page Template), or one of the web templates, with Open.

A Page made another type loses its template and its components their slots, and one given a page size loses its template.

**At scale:** a template of 50 components around a Page of 100 opens in about 0.16 s from the dev server, and selecting one or duplicating it is drawn in about 50 ms, as on a Page alone.

## Widths and zoom

**Previewed at a width.** A page that flows (a Page alone or in its template, a Web Template, or a page with no size; `FlowSheet.svelte`) is previewed at a **width**, as WordPress's editor previews them (`flow-view.ts`):

- the **Area's Width** (at first);
- a **Phone**'s: 390 pixels, an iPhone's;
- a **Tablet**'s: 820, an iPad Air's upright;
- a **Desktop**'s: 1280, a laptop's window.

The width is chosen from the header's icons or View.

**Drawn at that width** in CSS pixels, so what wraps, and what a [grid on a phone](layout.md#a-grid-on-a-phone) does, is what a reader's browser of that width shows. It's zoomed as a sized page is:

- fitted at first, a width wider than the view zoomed out to fit;
- `+` and `−`, Ctrl and the wheel;
- `Home` to fit again and `1` for its size;
- the buttons at the lower left.

At the area's width a zoom is a browser's: zoomed out, the page is a wider window. Choosing a width fits it again. Both are the area's view state (`width`, `flow_zoom`), never saved in the layout or an undo step.

**At scale:** a Page of 200 components in its template takes about 10 ms to draw at another width or zoom, drawn on the next frame.

## On a published page

**What works there.** A Page or a Web Template is drawn as a site's page ([library/sites/forms.md](../../library/sites/forms.md#what-a-visitor-can-use)), which runs no workflow. A data source runs only as the page is published. A control does nothing there, except these:

- a Search, a Tab, an Accordion and a Carousel;
- the controls a Form sends;
- a Button or Icon Button with a [Link](components/links.md#links), or one bound to a Repeat's item (each item's own);
- a Switch or Choice that a component's [Visible](layout.md#visible) is bound to.

**What's marked.** So in a Page or Web Template, the Layout Editor marks what a page can't use (`page-marks.ts`, from `page-still.ts`, which the publish page uses for Still too):

- a control drawn as it starts: by a pointer crossed out in the component tree (its own mark, apart from the eyes that [hide and show](layout.md#visible); the Sites editor marks Still with it too), and a note in its Component tab;
- a data source that runs once (on a timer) or never (only when asked): by a note in the Data tab;
- a Widget or Repeat component whose widget has either, its own or in the widgets it shows; and each widget the Add menu's Widget and the Widget picker offer, saying how many.

It never refuses: what's marked is drawn as it starts.
