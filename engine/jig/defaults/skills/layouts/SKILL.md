---
id: layouts
name: Layouts
description: "Change or make slides, posters, flyers, certificates and other pages, and PDFs or pictures of them. A deck, presentation or set of slides the user has in JIG is a Layout, not a file or a task: use this to change one of theirs by its name (a note for the speaker on a slide, kept in its notes and not drawn on it; a slide's text; a slide added, moved or deleted) as well as to make one. A Layout is fixed-size pages, each its text, pictures, shapes and charts placed on it and its speaker's notes, based on a Document Template, and drawn to a PDF or PNGs, once or for each item of a list (a mail merge). Use whenever the user mentions a slide, a deck, a presentation, a poster, a flyer, a certificate, or name badges or letters filled from a list, even if they don't say \"layout\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:layouts.list"
  - "node:layouts.get"
  - "node:layouts.create"
  - "node:layouts.update"
  - "node:layouts.rename_item_field"
  - "node:layouts.render"
  - "node:themes.list"
  - "node:image.load"
---

# Layouts

A **Layout** is a document of pages of one size, a deck's slides or a brochure's pages: each page has its components placed on it, its speaker's notes and the Document Template it's based on. A **Document Template** is what pages are based on, as a slide master is: its components (a band of colour, a logo, a footer) are drawn under each page's. JIG draws a Layout to a PDF or a PNG of each page, and the user can open it in the Layout Editor to change it by hand and present it. Loading this skill lent you eight tools: List Layouts, Get Layout, Create Layout, Update Layout, Rename Item Field, Render Layout, List Themes and Load Image.

A document of flowing text (a report, a letter, notes) isn't a Layout: write it as Markdown with Make PDF or Write Document (the Documents skill). A form or a display in the chat is a widget (the Widgets skill).

## Making one

1. **Create Layout:** Type `layout`, a Name, and the Page Width and Height in pixels, 96 to the inch: slides 1280 by 720 (16:9) or 960 by 720 (4:3), A4 794 by 1123, Letter 816 by 1056, turned for landscape. It gives the layout's key (`layout:…`), with one empty page.
2. **Update Layout** with Changes `{"pages": [...]}`, every page in order, each `{"components": [...], "notes": "...", "template": null}`. Pages is the whole list each time: a page you leave out is deleted.
3. **Render Layout** to the file the user wants: Format `pdf` for every page in one file, `png` for a picture of each (named for File and numbered: `slides 1.png`).
4. Say the layout's name and the file's path. The user can change the layout in the Layout Editor, or ask you to.

Render Layout needs Chromium. If it says Chromium isn't installed, tell the user to install it in Preferences › System › Runtimes, and don't try another way.

## A page's components

A component is `{"id", "type", "parent", "props", "box"}`, as a widget's are, its properties bindings: `{"kind": "static", "value": ...}` for a value, `{"kind": "param", "param": "<id>"}` for one of the layout's parameters.

- **Ids** are unique across every page: give them the page's number (`p2-title`, `p2-points`).
- **`box`** is where it is on the page: `{"x", "y", "w", "h"}` in pixels, its top left corner and its size. Each component on the page itself has one, and `parent` null. Keep them inside the page, apart unless one is meant to be over another (later ones are drawn over earlier), with a margin at the edges: about 64 pixels on a slide, 48 on an A4 page.
- **A container** (a Column, a Row) placed on the page holds others, which name it as their `parent`, have no `box` and are laid out in it as a widget's are. Most pages need none: place each component itself.
- **Text** is what most pages are. On a slide, set `size` to `custom` and `custom_size` in pixels: a title 48 to 64, its text 24 to 32, a footer 14 to 16; on an A4 page, half that. Its text keeps line breaks, so points are lines starting with `• `. A box taller than its text places it by `vertical_align`.
- **Colours and fonts** are the layout's theme's, by name (`accent`, `primary`, `subtle`), never hex, so a layout follows its theme. Fonts are `body`, `display`, `mono` and `quote`.
- **A Shape** is a band, a frame, a circle or an arrow, filling its box; put it before what's drawn over it. **An Image** is a picture in the files folder, by its path, or an image resource, by its reference (`image:<id>`); give it `alt`, what it shows in words, unless it's only for its look. **A Chart** is ECharts options, as a `chart` fence holds; its `chart_height` is its box's height.
- **Notes** are what the speaker says, shown in the presenter window, never on the page. A note the user asks for on a slide ("add a note for me on the sales slide") goes in that page's `notes`, its components left as they are; only text they ask to show on the slide is a component.

A page's `{page}` and `{pages}` in a Text show its number and how many there are: a footer's `{page} / {pages}`.

## Its theme

A Layout or a Document Template is drawn in a theme of its own, wherever it's shown and rendered, whatever the window's: none is JIG Default on the light side. To give it one, Update Layout with Changes `{"theme": "theme:warm", "side": "dark"}`: a theme's key from List Themes, and its side, `light` or `dark`. On the dark side its ground is dark and its text light, so name colours rather than giving hex. A Document Template with no theme takes its page's. To make a new theme for it, load the Themes skill.

## Document Templates

A layout's own `surface`, bound as a component's properties are, takes `padding`, `background` (as below, `background_dim` and `background_blur` for a picture) and `effects`, background effects over it: a list of layers drawn bottom to top, each `{"id": "s", "effect": "snow"}` with any of its settings (`grid`, `dots`, `gradient`, `rain`, `particles`, `code`, `snow`, `grain` or `scanlines`; `colour` `primary`, `accent` or a hex colour, `opacity` 0 to 100, `size` `sm`, `md` or `lg`, `amount` `sparse`, `normal` or `dense`). A Column's, a Row's, a Grid's or a Stack's `effects` is the same.

To give pages the same background, header or footer, make a Document Template: Create Layout with Type `page_template` and the Layout's page size, then Update Layout with its `components`, each with a box, as a page's. Each page based on it names its key as its `template`. A Document Template's parameters take the values of the Layout's of the same names.

## Web Templates and a site's Pages

A site's pages flow at the reader's width, and have no page size or `box`. A **Web Template** (Create Layout with Type `web_template`) is what a site's Pages, posts and tag pages are drawn in: its components flow in a column, and a **Slot**, `{"type": "slot", "props": {"name": {"kind": "static", "value": "Content"}}}`, marks where a Page's own components go, or a post's Body. Give a template a header and a footer around a Content slot; more slots (`Hero`, `Sidebar`) are named. A **Page** (Type `page`) belongs to one site, made there by the Sites skill's New Page, and names its template as `template` (null: its site's Page Template; `"none"`: no template, drawn alone), and each of its own components names the slot it fills as `slot`, `"Content"` when it names none. A Slot is only filled in a Web Template, and only the components on a Page or a Web Template itself name one. A Web Template can be drawn in another, its parent, as its `template` (null: none): build a **site template** once with the header widget, the footer and a Content slot, then give each page, post or tag template `"template": "<site template's key>"`, its own components naming the parent's slot they fill and its own Content slot inside them. A parent must have a Slot, and a template can't be drawn in one drawn in it: Update Layout refuses both. A Link to a page of the site is `page:<layout key>`, never a typed address, and so is a Form's `then`; a header's menu is a Link List bound to a parameter named Pages, and a subpage's breadcrumbs one bound to a parameter named Breadcrumbs, its Visible bound to it too (an empty list is off). A page is read on phones too: a Grid's `phone_columns` (1 at first) are its columns on a page narrower than 600 pixels, so cards side by side on a desktop stack on a phone; a Row wraps. The Sites skill publishes them and says more.

**Start from the Simple Site** rather than from nothing when a site needs its templates: the Sites skill's Create Site with Starter `simple` appends them, named for the site. Its site template has a Widget showing its header widget (the site's name, and a Link List across bound to Pages), a Column 760 pixels wide at most holding the Content slot, and its footer widget; its Page Template (a Content slot), Side Page Template (a Grid of a Content slot two columns wide and a Side slot), Post Template (a Text bound to Title, one to Date, a Tag Group bound to Tags, and a Content slot for the Body) and Posts index (Type, and a Repeat over Posts, each a Row of a ghost Button with the item's title and link and a Text of its date) are drawn in it. Change them with Update Layout as any layout, rather than making new ones beside them.

## Filling a layout

A layout can have **parameters** (`parameters`, each `{"id", "name", "type", "default"}`, `type` `string`, `int`, `float`, `bool` or `list`), shown where its components bind them: a certificate's name, a badge's title. A `list` holds items a person sets by hand, a menu or a feature list: text (`["Fast", "Local"]`), or records whose `fields` it names, each `{"name", "kind"}`, `kind` `text`, `link`, `picture` or `icon`: `"fields": [{"name": "Label"}, {"name": "Link", "kind": "link"}]`, `"default": [{"Label": "About", "Link": "page:layout:…"}]`. Bind a Link List's `items` or a Repeat's to it, and a Repeat's components to an item's field with `{"kind": "item", "field": "Label"}`. To rename a field, use **Rename Item Field** rather than Update Layout: it renames it in every list already set (the Default, where the layout is shown, its Pages) and in the Item bindings of a Repeat over it, which Update Layout leaves with the old name. **Get Layout** tells you a layout's parameters, pages and components; List Layouts finds it by name.

- **Render Layout's Parameters** set them for one copy: `{"name": "Ana Silva"}`, by id or name.
- **Items** makes a mail merge: a list, the pages drawn once for each item into the one file, each item's fields setting the parameters of the same names: `[{"name": "Ana"}, {"name": "Ben"}]`. Ask for the list if the user hasn't given it; don't make one up.
- A layout's data sources run before it's drawn, by themselves.

## Changing one

Get Layout first, then send what changes. Pages is the whole list, so send every page with its `id`, and each component you didn't mean to change as it was: a page or a component left out is deleted, and there's no undo for you. Changes may hold other fields too: `name`, `page`, `parameters`.

## Looking at it

If you can see pictures, look at a new layout before you say it's done: Render Layout as `png` with Scale 1, then Load Image the pictures you need from its Paths. Text running out of its box, overlapping or too small to read is fixed by changing boxes and sizes, then rendering again. Say which files you wrote, and the user can delete them. If you can't see pictures, keep to the sizes above.

## An example

Two slides on a Document Template with a band down the left and the page's number, given its key as `layout:band` here:

```json
{"components": [
  {"id": "band", "type": "shape", "parent": null, "box": {"x": 0, "y": 0, "w": 24, "h": 720}, "props": {"colour": {"kind": "static", "value": "accent"}}},
  {"id": "number", "type": "text", "parent": null, "box": {"x": 1080, "y": 664, "w": 136, "h": 32}, "props": {"text": {"kind": "static", "value": "{page} / {pages}"}, "size": {"kind": "static", "value": "custom"}, "custom_size": {"kind": "static", "value": 16}, "tone": {"kind": "static", "value": "secondary"}, "align": {"kind": "static", "value": "right"}}}
]}
```

```json
{"pages": [
  {"template": "layout:band", "notes": "Welcome everyone.", "components": [
    {"id": "p1-title", "type": "text", "parent": null, "box": {"x": 96, "y": 240, "w": 1088, "h": 120}, "props": {"text": {"kind": "static", "value": "Quarterly Review"}, "size": {"kind": "static", "value": "custom"}, "custom_size": {"kind": "static", "value": 64}, "weight": {"kind": "static", "value": "bold"}, "font": {"kind": "static", "value": "display"}}},
    {"id": "p1-sub", "type": "text", "parent": null, "box": {"x": 96, "y": 380, "w": 1088, "h": 48}, "props": {"text": {"kind": "static", "value": "The third quarter, 2026"}, "size": {"kind": "static", "value": "custom"}, "custom_size": {"kind": "static", "value": 28}, "tone": {"kind": "static", "value": "secondary"}}}
  ]},
  {"template": "layout:band", "notes": "Halifax led the rise.", "components": [
    {"id": "p2-title", "type": "text", "parent": null, "box": {"x": 96, "y": 64, "w": 1088, "h": 72}, "props": {"text": {"kind": "static", "value": "Sales"}, "size": {"kind": "static", "value": "custom"}, "custom_size": {"kind": "static", "value": 48}, "weight": {"kind": "static", "value": "bold"}}},
    {"id": "p2-points", "type": "text", "parent": null, "box": {"x": 96, "y": 176, "w": 520, "h": 420}, "props": {"text": {"kind": "static", "value": "• Up 12%, to $48,000\n• Led by the new shop in Halifax\n• Moncton opens in February"}, "size": {"kind": "static", "value": "custom"}, "custom_size": {"kind": "static", "value": 28}, "line_height": {"kind": "static", "value": "relaxed"}}},
    {"id": "p2-chart", "type": "chart", "parent": null, "box": {"x": 664, "y": 176, "w": 520, "h": 420}, "props": {"chart": {"kind": "static", "value": {"dataset": {"source": [{"Quarter": "Q1", "Sales": 39000}, {"Quarter": "Q2", "Sales": 42800}, {"Quarter": "Q3", "Sales": 48000}]}, "xAxis": {"type": "category"}, "yAxis": {"type": "value"}, "series": [{"type": "bar"}]}}, "chart_height": {"kind": "static", "value": 420}, "label": {"kind": "static", "value": "Sales by quarter"}}}
  ]}
]}
```

## Components

The components a page is mostly made of, from the Widgets skill's: each one's type, its name in the Layout Editor and what it is, then each property: its id, its type, its choices, its default, and when it applies.

<!-- The components, made from the Layout Editor’s descriptors by `npm run widget-skill`: not edited by hand. -->

### Layout › Arrange

- `column`, Column, a container: Components one under another.
  `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels; `align` enum ("stretch" | "start" | "center" | "end") = "stretch"; `justify` enum ("fill" | "start" | "center" | "end" | "between" | "around" | "evenly") = "start": Where what’s inside sits along it, or Fill to share its free space.
- `row`, Row, a container: Components side by side, wrapping when there’s no room.
  `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels; `align` enum ("stretch" | "start" | "center" | "end") = "center"; `justify` enum ("fill" | "start" | "center" | "end" | "between" | "around" | "evenly") = "fill": Where what’s inside sits along it, or Fill to share its free space; `wrap` bool = true.
- `divider`, Divider: A line between what’s above it and below.
  `thickness` enum ("sm" | "md" | "lg") = "sm"; `colour` enum ("normal" | "primary" | "accent") = "normal".

### Display › Text

- `text`, Text: A line or paragraph of text.
  `text` string = "Text"; `size` enum ("2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "4xl" | "5xl" | "custom") = "sm"; `custom_size` int = 72, while `size` is "custom": In pixels: a slide’s title or a poster’s; `weight` enum ("light" | "regular" | "medium" | "semibold" | "bold" | "black") = "regular"; `font` enum ("body" | "display" | "mono" | "quote") = "body"; `italic` bool = false; `underline` bool = false; `strikethrough` bool = false; `transform` enum ("none" | "uppercase" | "lowercase" | "capitalize") = "none"; `line_height` enum ("none" | "tight" | "snug" | "normal" | "relaxed" | "loose") = "normal"; `letter_spacing` enum ("tightest" | "tight" | "normal" | "wide" | "wider" | "widest") = "normal"; `tone` string ("primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "primary"; `align` enum ("left" | "center" | "right" | "justify") = "left"; `vertical_align` enum ("top" | "middle" | "bottom") = "top": Where it sits in a box taller than it.
- `markdown`, Markdown: Markdown, as chat replies show it.
  `text` string = "**Markdown**"; `size` enum ("theme" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "4xl" | "5xl" | "custom") = "theme": Theme: as the theme draws it; `custom_size` int = 72, while `size` is "custom": In pixels: a slide’s title or a poster’s; `weight` enum ("theme" | "light" | "regular" | "medium" | "semibold" | "bold" | "black") = "theme": Theme: as the theme draws it; `font` enum ("theme" | "body" | "display" | "mono" | "quote") = "theme": Theme: as the theme draws it; `italic` bool = false; `underline` bool = false; `strikethrough` bool = false; `transform` enum ("none" | "uppercase" | "lowercase" | "capitalize") = "none"; `line_height` enum ("theme" | "none" | "tight" | "snug" | "normal" | "relaxed" | "loose") = "theme": Theme: as the theme draws it; `letter_spacing` enum ("theme" | "tightest" | "tight" | "normal" | "wide" | "wider" | "widest") = "theme": Theme: as the theme draws it; `tone` string ("theme" | "primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "theme": Theme: as the theme draws it; `align` enum ("theme" | "left" | "center" | "right" | "justify") = "theme": Theme: as the theme draws it; `vertical_align` enum ("top" | "middle" | "bottom") = "top": Where it sits in a box taller than it.
- `badge`, Badge: A short label in a colour.
  `text` string = "Badge"; `colour` enum ("neutral" | "primary" | "accent" | "success" | "info" | "warning" | "error") = "neutral".

### Display › Status

- `callout`, Callout: A note set apart, with an icon for its kind.
  `variant` enum ("neutral" | "info" | "success" | "warning" | "error") = "neutral"; `title` string = "Title"; `description` string.

### Display › Data

- `stat`, Stat: A number with a label.
  `label` string = "Label"; `value` string = "0"; `unit` string; `trend` enum ("none" | "up" | "down" | "neutral") = "none"; `change` string: Shown beside the trend: “+4%”.
- `progress`, Progress: A bar filled to a percentage.
  `value` float = 50; `label` string; `show` bool = true.
- `chart`, Chart: A chart or graph: one a data source’s Chart node made, or one written here from a starting point.
  `chart` chart = {"tooltip":{"trigger":"axis"},"legend":{"type":"scroll","top":0},"dataset":{"source":[{"Month":"Jan","Sales":120,"Costs":80},{"Month":"Feb","Sales":132,"Costs":90},{"Month":"Mar","Sales":101,"Costs":70},{"Month":"Apr","Sales":134,"Costs":95},{"Month":"May","Sales":190,"Costs":120},{"Month":"Jun","Sales":230,"Costs":140}]},"xAxis":{"type":"category"},"yAxis":{"type":"value"},"series":[{"type":"bar"},{"type":"bar"}]}: An Apache ECharts option: bind a Chart node’s output, or start from one here and write on; `data` json: Rows the chart is drawn from, as its dataset: each series takes the next column. Empty keeps the chart’s own; `chart_height` int = 240: In pixels; `label` string: What it shows, for screen readers.

### Display › Lists

- `table`, Table: Rows of a list of objects, as columns.
  `rows` json; `columns` string: Fields to show, separated by commas; empty shows the first row’s.
- `list`, List: Each item of a list on a line.
  `source` enum ("items" | "posts") = "items": Items: a list set here or bound to one. Posts: a site’s posts, as the settings below choose; on a site’s page, filled in when it’s published and drawn again when they change; `items` json, while `source` is not "posts"; `posts_site` enum (""), while `source` is "posts": The site whose posts it lists, chosen here or bound to a parameter, so one widget serves several sites. In a site’s own page or template, that site; `posts_status` enum ("published" | "draft" | "scheduled" | "all") = "published", while `source` is "posts": Which posts it lists. Drafts, Scheduled and All show only inside JIG, on a dashboard or in the Layout Editor: a page with one isn’t published; `posts_type` string, while `source` is "posts": A post type’s name, Posts or Projects say; empty, every type; `posts_tag` string, while `source` is "posts": Only the posts with this tag; empty, any; `posts_count` int = 5, while `source` is "posts"; `posts_order` enum ("newest" | "oldest" | "title") = "newest", while `source` is "posts"; `posts_exclude` bool = true, while `source` is "posts": On a post’s page, the post itself isn’t listed; `numbered` bool = false.

### Display › Media

- `image`, Image: A picture from the image resources, the files folder or a web address.
  `src` string: An image resource (its reference, image:<id>), a path in the files folder, or an http(s) address; `alt` string: What the picture shows, read to those who can’t see it; left empty, it’s taken as only for its look; `link` string: A web address, opened in a new tab, or a page of the site, opened in the same tab once published; `fit` enum ("contain" | "cover") = "contain"; `max` int = 0: Its longer side at most, in pixels; 0 fills the width; `ratio` enum ("auto" | "square" | "3-2" | "4-3" | "4-5" | "16-9" | "9-16" | "widescreen" | "anamorphic" | "imax" | "custom") = "auto": Width to height; Fit says how the picture fills it; `custom_ratio` string = "5:4", while `ratio` is "custom": Width to height, as 5:4, 5/4 or 1.25; `opacity` int = 100: How much of it shows, in percent: less lets what’s behind it through; `blur` int = 0: How much it’s blurred, in pixels, within its box.
- `icon`, Icon: An icon, in a size and colour.
  `icon` string = "lucide:star"; `size` int = 24: In pixels; `colour` string ("primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "primary".
- `qrcode`, QR Code: Text or an address as a QR code, to scan with a phone.
  `value` string = "https://example.org"; `size` int = 160: In pixels.
- `shape`, Shape: A rectangle, an ellipse or a line, filling its box: a page’s bands, frames and arrows.
  `kind` enum ("rectangle" | "ellipse" | "line") = "rectangle"; `colour` string ("none" | "primary" | "accent" | "success" | "info" | "warning" | "error" | "text" | "quiet" | "border" | "surface" | "subtle" | "page") = "accent": Its fill, or the line’s colour; `outline` string ("none" | "primary" | "accent" | "success" | "info" | "warning" | "error" | "text" | "quiet" | "border" | "surface" | "subtle" | "page") = "none", while `kind` is not "line"; `thickness` int = 2: The line’s or the outline’s, in pixels; `dashes` enum ("solid" | "dashed" | "dotted") = "solid"; `corners` int = 0, while `kind` is "rectangle": Rounded, in pixels; `direction` enum ("across" | "down" | "down-right" | "up-right") = "across", while `kind` is "line"; `arrows` enum ("none" | "end" | "start" | "both") = "none", while `kind` is "line"; `opacity` int = 100: In percent: 100 is solid, less shows what’s under it.

### Every component’s Layout

- `padding` enum ("theme" | "none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "theme": Theme: as the theme draws it; None: none at all. Not on `shape`.
- `custom_padding` int = 8, while `padding` is "custom": In pixels. Not on `shape`.
- `background` string ("theme" | "none" | "surface" | "raised" | "subtle" | "base" | "primary" | "accent" | "success" | "info" | "warning" | "error" | "picture") = "theme": Theme: as the theme draws it; None: none at all. Not on `shape`.
- `background_picture` string, while `background` is "picture": A picture in the files folder or the image resources. Not on `shape`.
- `background_dim` int = 0, while `background` is "picture": How far the picture fades into the page’s colour, in percent, so what’s over it reads. Not on `shape`.
- `background_blur` int = 0, while `background` is "picture": How much the picture is blurred, in pixels, within its edges. Not on `shape`.
- `radius` enum ("theme" | "none" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "pill" | "custom") = "theme": Theme: as the theme draws it; None: none at all. Not on `shape`.
- `custom_radius` int = 8, while `radius` is "custom": In pixels. Not on `shape`.
- `border` enum ("theme" | "none" | "sm" | "md" | "lg") = "theme": Theme: as the theme draws it; None: none at all. Not on `shape`.
- `border_colour` string ("default" | "strong" | "accent" | "success" | "warning" | "error") = "default", while `border` is not "none" or "theme". Not on `shape`.
- `shadow` enum ("theme" | "none" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "inner") = "theme": Theme: as the theme draws it; None: none at all. Not on `shape`.
- `effects` json: Drawn over the background, bottom to top; a published page draws them too, still for a reader who asks for less motion. Only on `column`, `row`.

<!-- The end of the components. -->
