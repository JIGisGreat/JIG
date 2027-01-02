# Layouts and the Layout Editor

> Status: Implemented: the layout document by type, fixed-size pages, widgets inside widgets and one for each item of a list, component descriptors with the design system's components, layouts asset or not, the Layout Editor, widgets on dashboards, workflow forms and area widgets, Layouts of pages and their Document Templates placed, rendered, presented and made by agents, and List parameters. Planned: more components and a gallery. (`engine/jig/layouts.py`, `src/lib/editors/layout/`)

A **layout** is an interface built from the design system's components, showing and acting on workflows. Its logic is always a workflow: a layout shows what workflows give and runs them when a control is used, but does no work itself.

A layout has a type, which says what it's for:

- a **widget**, a small one placed on dashboards ([dashboard/README.md](../dashboard/README.md)), in a Widget area or on a canvas;
- a **Layout**, a document of fixed-size pages: slides, a brochure, a report to print;
- a **Document Template**, what a Layout's pages are based on;
- a site's **Page**, and the **Web Template** its Pages and posts are drawn in ([library/sites](../../library/sites/README.md)).

The **Layout Editor** builds them all: a tree of components on the left, the layout live in the middle, and the selected component's properties and bindings in the sidebar.

## Its pages

- [The layout document](layout-document.md): what a widget is for, what a layout holds, data sources from a workflow or a single node, and the component descriptors.
- [The Layout Editor](the-editor.md): the editor's header, tree, canvas and sidebar, its keys, saving, the Widget area, making a layout, and the nodes.
- [Components](components/README.md): the display components, links, pictures, media and the other containers, the other controls, checking what's typed, text, shapes and file fields.
- [Layout](layout.md): every component's Layout section, what's left to the theme, rows and columns, grids on a phone, Visible, and background effects.
- [Interface and bindings](interface-and-bindings.md): a widget's parameters, outputs and events, List parameters, the kinds of binding, and widgets inside widgets, once or for each item.
- [Running and rendering](running-and-rendering.md): where a widget's sources run, keeping passwords out of the record, Render Layout and Chromium, and filling a layout before it's drawn.
- [Pages and presentations](pages.md): fixed-size pages, a Layout's pages and Document Templates, placing on a page, the page strip, a layout's theme, and presenting.
- [Pages for a site](web-pages.md): web templates and slots, a Page in its template, previewing at a width, and what a published page can't use.

## Departures from Blender

Blender has no layout builder; its closest relative is the Python UI, panels built from layout calls. JIG's layouts are built visually, and their logic is workflows.

## Departures from Appsmith

Where Blender has nothing to copy, the Layout Editor follows **Appsmith**: components on a canvas, bound to data and to actions ([window/editor-types.md](../window/editor-types.md)).

| Behaviour | Appsmith | JIG | Why |
|---|---|---|---|
| Logic | Queries and JavaScript bound to components | Workflows, run by a control or on load | A widget's logic can be opened, tested and reused like any workflow |
| Showing and hiding | A Visible toggle, or a JavaScript expression bound to it | Visible, bound as any property; a control holding a choice gives a yes or no by its Is | No expressions: the binding names a control and a value, and anything more is a workflow's or the dashboard's wiring |
| Sizes | Widgets snapped to a grid of the canvas's columns and rows | Hug, Fill or Fixed, as Figma's auto layout | A widget lays out by flowing in its rows and columns, as a dashboard's cell gives it room; a [fixed-size page](pages.md#fixed-size-pages) places what's on it by position |
| A look left to the theme | A style property left empty, the app's theme drawing it | **Theme**, named by what the theme gives it (*SM (Theme)*), apart from None | A user who picks None expects none, and sees what Theme would go back to ([The theme's value](layout.md#the-themes-value)) |
| Reuse | An app is built page by page | A widget is a definition with parameters, placed as instances on any dashboard | The same pattern as groups ([graph/groups.md](../../graph/groups.md#definitions-and-instances)) |

## Open questions

- **Controls' values across reloads** (review Q28): they're the session's by default, as forms' results are; an option to keep them is wanted.
