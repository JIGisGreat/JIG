# Pages and presentations

> Status: Implemented (`PageCanvas.svelte`, `PageStrip.svelte`, `Present.svelte`).

A **Layout** is a document of fixed-size pages of one size, a deck's slides or a brochure's pages, each with its own components and notes. A **Document Template** is what pages are based on, as InDesign's parent pages and a slide master are, its components drawn under a page's. This page covers page sizes, a Layout's pages and their templates, placing components on a page, the page strip, a layout's own theme, and presenting.

In short: components are dragged, resized and snapped into place on the canvas ([Placing on a page](#placing-on-a-page)); pages are added, ordered and given their templates and notes in a strip under it ([The page strip](#the-page-strip)); and [Shapes](components/display.md#shapes) are drawn on them. **Render Layout** draws the pages to a PDF or pictures through headless Chromium, as the editor draws them, its data sources run first, once per item of a list for a mail merge ([Rendering](running-and-rendering.md#rendering)). **Present** shows the pages full screen, the notes in a second window ([Presenting](#presenting)). Agents make, fill, change and render them with the Layouts skill ([ai/skills/features.md](../../ai/skills/features.md#the-layouts-skill)).

## Fixed-size pages

**A page size.** A layout that isn't a widget may have a **page size** (`page`: `w` and `h`, in CSS pixels, 96 to the inch, so A4 is 794 by 1123), for print, a PDF or slides, as Canva and InDesign have them. Without one it flows where it's shown, as a widget always does.

**A place.** Each component on the page itself may have a **place** on it (`box`: `x` and `y`, its top left corner, which may be off the page as a bleed is, and `w` and `h`). What's inside one is laid out as a widget's is.

**What the engine refuses:**

- a page size for a widget;
- a place on a layout without a page size;
- a place on a component inside another;
- a page losing its size while anything on it has a place.

Render Layout draws one to a PDF or pictures ([Rendering](running-and-rendering.md#rendering)), and the Layout Editor draws it as a page and places what's on it ([Placing on a page](#placing-on-a-page)).

**Only a widget is placed.** A Widget area, a canvas's Add menu and a dashboard's offer only widgets, and Show in Widget Area is a widget's alone. Another layout dragged onto a dashboard, a canvas or a Widget area isn't placed, with a warning that only widgets are. A dashboard placement that names something else (made through the API) says it isn't a widget and won't run it.

## Pages

**A Layout is a document of pages** (`pages`, format 5): a deck's slides or a brochure's pages, all its [page size](#fixed-size-pages). Each page has:

- its own components, placed as a fixed-size page's are;
- its **notes**, the speaker's, for presenting;
- the **Document Template** it's based on (`template`, a key), as InDesign's parent pages and a slide master are.

**Components.** A Layout's components are all on its pages, never its own. Their ids are unique across every page, so a control bound elsewhere is found wherever it is. A component's container is on its own page. Only a Layout has pages.

**Older and changed layouts.** A version 4 Layout's components are read as its first page, and a new Layout starts with one, empty. Changing a Layout to another type keeps its one page's components as its own; another type made a Layout keeps its components as its first page.

**Page numbers:** a Text's or a Markdown's `{page}` and `{pages}`, on a page or its template, show the page's number, from 1, and how many there are, in the language's digits. Anywhere else they're left as written.

## Document templates

A **Document Template** (`page_template`; it was called a Page Template before web templates were told apart) is a layout of that type.

- **What it draws:** its components, Background and Padding are drawn under each page based on it, over the Layout's Background, at their places from the page's top left corner. One of another size isn't scaled.
- **Its size:** it always has a page size. Made without one (by Create Layout), it's Slides 16:9, and its Page Size offers no None.
- **Its parameters** are given the values of the Layout's parameters of the same names when it's rendered.
- **What a page can be based on:** only a Document Template. A page based on one that's been deleted is drawn without it, and so is one based on a template that was read up as a [Web Template](web-pages.md#web-templates).

## Placing on a page

**The canvas.** The Layout Editor draws a layout that isn't a widget as a page at its size (`PageCanvas.svelte`), as Render Layout draws it: its Background, its Document Template's components under its own (as the template is saved, its data sources not run), and each component at its place.

- **Zoom.** It's fitted to the view at first. Ctrl and the wheel zoom about the pointer, `+` and `−` zoom in and out, `Home` fits it and `1` shows it at its size, as View's items and the buttons at the lower left do.
- **A Layout** shows a page at a time. Its number and the page size are at the lower right, with buttons to the page before and after (`Page Up` and `Page Down`), and its pages are under it ([The page strip](#the-page-strip)).
- **One without a page size** flows at a width, zoomed as a sized one is ([Widths and zoom](web-pages.md#widths-and-zoom)).

**Moving and resizing,** in Edit mode:

- A component on the page is **dragged** to move it, with the others selected.
- The selected have **handles** on their corners and edges that resize them, down to 8 pixels.
- **Snapping:** edges and middles snap to the page's edges and centre, and to the other components', within 6 pixels on screen, a line showing where they meet, as a canvas's windows snap ([window/canvases.md](../window/canvases.md)). Ctrl turns snapping off.
- The **arrow keys** nudge the selected a pixel, ten with Shift.
- **Align**, on the right-click and above the toolbar's list, lines up the selected by their edges or middles, or one alone with the page, or spaces three or more evenly, as a canvas's Align does.
- Each drag, Align and run of nudges is one undo step.

**Adding.** A component added to a page is placed at its centre, or when something's there, under it, at the first place down the page (then from the top) where it covers nothing; on a page with no such place, a step across and down from one already at the centre. One added after one that flows flows under it instead. One moved into a container loses its place, and one moved out onto the page gets one. In Edit mode a click on empty space, on the page or around it, selects nothing, so Add puts the next component on the page itself.

**Placed or flowing.** Any component on the page itself is placed or flows, and switches either way as one undo step. One without a place flows in a column under the placed ones (on a sheet that flows, as tall as the view, a Height of Fill no less than what's in it). Dragged, it's given the place it's drawn at.

- The Component tab's **Place** has a placed one's X, Y, Width and Height in the page's pixels, Align with the page, and **Flow in the Column**, which takes its place away.
- One that flows has **Place on the Page**.
- Both are on the right-click too, for every selected component at once.

**Page Size**, in the Layout tab: A4, A4 Landscape, Letter, Letter Landscape, Slides 16:9 (1280 by 720) or 4:3 (960 by 720), as PowerPoint's; Custom, typed in pixels; or None, which takes every place away.

## The page strip

A Layout's pages are shown small in a strip under the canvas (`PageStrip.svelte`), as Canva's and PowerPoint's are. Each is drawn as Render Layout draws it, over its Document Template, once it's scrolled into view. Clicking one shows it on the canvas.

**Dragged** along the strip, a page moves before or after another, a line showing where. Its right-click offers:

- **Add Page:** an empty page after it, on its Document Template, as a new slide takes the one before's layout;
- **Duplicate Page:** its components given new ids, as they're unique across the pages, and a binding to a control on it following the control's copy;
- **Delete Page:** with everything on it (a Layout keeps one);
- **Move Earlier** and **Later**;
- **Document Template:** None, or one of them.

**+** at the strip's end adds a page after the one shown. Each is an undo step. View › Page Strip hides the strip. The header's **Page** menu has the same items for the page shown, the strip hidden or not.

**The Layout tab** has the shown page's **Page**: its **Template**, with **Open**, which shows the template in the Layout Editor, where it's edited as a page is (Back returns); and its **Notes**, the speaker's for presenting, typed as one undo step once they settle.

## Its theme

**A theme of its own.** A layout that isn't a widget is drawn in a [theme](../../library/themes.md) of its own, Light or Dark, whatever the window's, as a slide deck carries its theme (`theme`, a theme's key, and `side`). It's drawn so on the canvas, in the page strip, presenting and rendered, so what's printed is what was built.

- The Layout tab's **Theme** picks it, with **Open**, which shows it in the [Theme Editor](../theme-editor.md), and **Side**, each an undo step.
- A page is drawn on its theme's ground (Base), in its body font, its components in its colours and its kinds of control's looks (`page-look.ts`, the Theme Editor's `themeStyle` on the page's own element).

**With none:**

- **None** is JIG Default on the light side, as a theme that's been deleted is drawn.
- A **Document Template**'s theme is its own layer's, under each page based on it. A template with none (The Page's) takes its page's, as a slide master follows the deck's theme.
- A Page or a [Web Template](web-pages.md#web-templates) with none (The Site's) is drawn in its site's theme and side, on the canvas as when it's published: a Page's site is the one it belongs to, a Web Template's the first that draws in it. One of no site is JIG Default.
- A widget has none: it's drawn in the window's, wherever it's placed, so the engine refuses one.

A layout counts as its theme's user, and a package carries the theme with it unless it's built in ([library/sharing/exporting.md](../../library/sharing/exporting.md#links-and-dependencies)).

## Presenting

**Present** shows a Layout's pages full screen, as PowerPoint's and Google Slides' slide shows do (`Present.svelte`). It shows a page at a time from the one shown, each fitted to the screen on black and drawn as Render Layout draws it, but live: it's the editor's own, so its data sources have run and its controls work, unsaved changes and all.

- **Turning pages:** the **arrow keys**, Page Up and Down, **Space**, Enter and a **click** (not on a control). Home and End go to the first and last.
- `F` turns full screen off and on.
- **Esc** stops, on the page it stopped on, as does leaving full screen by the browser's own Esc.
- A bar in the bottom corner, shown under the pointer, has the same.
- Nothing else acts on keys meanwhile.

It's a view, with no node: Render Layout makes what's sent.

**The presenter window:** **Present with Notes**, or `N` while presenting, opens a second window. It shows the page shown, the next one, the shown page's **notes**, its number and the time since it started, with buttons to turn the pages and to stop; its keys turn them too.

- It's drawn by the presenting window, with its styles, so it follows along without asking the engine anything, and it closes when presenting stops.
- A browser lets one click or key ask for a window or for full screen, not both. So Present with Notes starts over the window, and `F` or the bar makes it full screen.
