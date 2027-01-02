---
id: widgets
name: Widgets
description: "Show a widget in the chat: a form for the user to fill in and send back, or a card, table, stats or list that shows something better than text (a chart alone is a `chart` fence, the Charts skill). Use whenever a reply would ask the user for several answers at once, offer choices, or show figures or items laid out, even if they don't say \"widget\" or \"form\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:chats.show_widget"
---

# Widgets

A widget is a small piece of interface drawn under your reply in the chat: fields, buttons, text, stats, tables and pictures, laid out in rows and columns. You make one by calling **Show Widget in Chat** with a layout document, and it's shown with your reply. Loading this skill lent you that tool.

Use one when it helps the user more than text would:

- **A form** when you need several answers, or a choice from a list: the user fills it in and presses a button, and what they entered comes back to you as their next message.
- **A display** when you show figures, items or a status: a few Stats in a row, a Table, a List, a Progress bar.

Keep it small and plain. Say in your reply's text what the widget is for; don't repeat its contents in the text.

## Show Widget in Chat

- `chat`: leave it as `this`.
- `layout`: the layout document, an object (below).
- `parameters`: leave it empty unless the layout has parameters.
- `widget`: leave it empty. It's for showing one of the user's saved widgets by its key (`layout:…`) instead of a layout.

A message shows ten widgets at most. If the tool says the layout is wrong, read what it says, fix that and call it again.

## The layout document

```json
{
  "type": "widget",
  "name": "Order",
  "w": 4,
  "components": [],
  "outputs": [],
  "events": []
}
```

- `type` is always `"widget"`. `name` is what the user sees and what their answer is called.
- `w` is its width in a dashboard's columns, each about 90 pixels: 3 to 6 suit most, and it's never drawn wider than the message. Its height fits what it shows.
- Every `id` (of a component, an output, an event, a parameter, a data source) is 1 to 64 letters, digits, `_` or `-`, unique among its own kind. Pick short, readable ones: `name`, `send`.
- A saved widget's `parameters` are each `{"id", "name", "type", "default"}`; a `list` one holds items the user sets by hand, text, or records whose `fields` it names (`[{"name": "Label"}, {"name": "Link", "kind": "link"}]`, a `kind` of `text`, `link`, `picture` or `icon`), which a Link List or a Repeat binds.

### Components

`components` is the whole tree as a flat list, in order. Each component has an `id`, a `type` (one of those listed below, and only those: any other is drawn as a note saying it's unknown, so an email address is a `textfield` with its `kind` set to `email`), a `parent` (the id of the container it's in, or `null` for the widget's own column) and its `props`. Components in the same container are shown in the order they're listed.

Each property is a **binding**, an object saying where its value comes from. A property left out has its default.

| Binding | Value |
|---|---|
| `{"kind": "static", "value": "Coffee"}` | The value itself, of the property's type |
| `{"kind": "control", "component": "size"}` | What a control in this widget holds now |
| `{"kind": "control", "component": "size", "equals": "Large"}` | Whether that control holds `Large` (or a list holding it): a yes or no, for a `visible` that a Choice shows and hides |
| `{"kind": "param", "param": "who"}` | One of the widget's parameters |
| `{"kind": "output", "source": "data", "output": "total"}` | An output of a data source's last run |
| `{"kind": "options", "source": "data", "input": "key"}` | The options of a data source's menu input, as `{value, label}` items, known before it runs: a Select's `options` |

So a Text is `{"id": "title", "type": "text", "parent": null, "props": {"text": {"kind": "static", "value": "Hello"}, "size": {"kind": "static", "value": "lg"}}}`. A Table's `rows` and a List's `items` take a list as their static value; a Select's `options` take a list of strings or text separated by commas. A Widget or a Repeat shows one of the user's saved widgets: the component's `widget` is its key and its `params` bind its parameters, by their ids, as `props` are bound. A Repeat with no `widget` repeats the components inside it (their `parent` is the Repeat) for each item of its `items`, and a property of one of them shows a field of the item with `{"kind": "item", "field": "name"}` (no `field`: the item itself).

### Answers: outputs and events

A form sends its answer through the widget's **outputs** and **events**:

- `outputs`: the values the answer carries. Each has an `id`, a `name` (what you'll read in the answer), a `type` (`string`, `int`, `float`, `bool` or `json`) and a `value`, a binding, usually a control's: `{"id": "size", "name": "Size", "type": "string", "value": {"kind": "control", "component": "size"}}`.
- `events`: what sends it. Each has an `id`, a `name`, and the control's `component` and `event` (a Button's `press`): `{"id": "send", "name": "Send", "component": "send", "event": "press"}`.

Only the events listed here send, so typing in a field sends nothing until the user presses the button. Their answer comes back as their next message: the widget's and the event's names, then the outputs' values by name as JSON:

```
[Widget: Order, Send]
{"Drink": "Coffee", "Size": "Large", "Notes": ""}
```

Read it as their answer and carry on. The widget stays in the chat showing what they sent, and they can edit it and send again.

### A form

```json
{
  "type": "widget",
  "name": "Order",
  "w": 4,
  "components": [
    {"id": "drink", "type": "select", "parent": null, "props": {"label": {"kind": "static", "value": "Drink"}, "options": {"kind": "static", "value": "Coffee, Tea, Hot chocolate"}, "value": {"kind": "static", "value": "Coffee"}}},
    {"id": "size", "type": "choice", "parent": null, "props": {"label": {"kind": "static", "value": "Size"}, "options": {"kind": "static", "value": "Small, Medium, Large"}, "value": {"kind": "static", "value": "Medium"}, "style": {"kind": "static", "value": "segments"}}},
    {"id": "notes", "type": "textfield", "parent": null, "props": {"label": {"kind": "static", "value": "Notes"}, "placeholder": {"kind": "static", "value": "Anything else?"}}},
    {"id": "buttons", "type": "row", "parent": null, "props": {"justify": {"kind": "static", "value": "end"}}},
    {"id": "send", "type": "button", "parent": "buttons", "props": {"label": {"kind": "static", "value": "Send"}, "icon": {"kind": "static", "value": "lucide:send"}}}
  ],
  "outputs": [
    {"id": "drink", "name": "Drink", "type": "string", "value": {"kind": "control", "component": "drink"}},
    {"id": "size", "name": "Size", "type": "string", "value": {"kind": "control", "component": "size"}},
    {"id": "notes", "name": "Notes", "type": "string", "value": {"kind": "control", "component": "notes"}}
  ],
  "events": [
    {"id": "send", "name": "Send", "component": "send", "event": "press"}
  ]
}
```

### A display

Stats side by side in a Grid, with a Table under them:

```json
{
  "type": "widget",
  "name": "This week",
  "w": 6,
  "components": [
    {"id": "stats", "type": "grid", "parent": null, "props": {"columns": {"kind": "static", "value": 2}}},
    {"id": "done", "type": "stat", "parent": "stats", "props": {"label": {"kind": "static", "value": "Done"}, "value": {"kind": "static", "value": "12"}, "trend": {"kind": "static", "value": "up"}}},
    {"id": "open", "type": "stat", "parent": "stats", "props": {"label": {"kind": "static", "value": "Open"}, "value": {"kind": "static", "value": "5"}}},
    {"id": "list", "type": "table", "parent": null, "props": {"rows": {"kind": "static", "value": [{"Task": "Report", "Due": "Friday"}, {"Task": "Plants", "Due": "Today"}]}}}
  ]
}
```

### Data sources

A widget can run one of the user's saved workflows, or one node that changes nothing (`"node": "ai.list_models"`, its type id, in place of `workflow`; its inputs and outputs are the node's), and show what it gives: `sources`, each with an `id`, a `name`, the `workflow`'s link key (`lib:<workflow>:root`), `inputs` (bindings by the workflow's or node's input ids) and `update` (`"manual"`, run by a button; `"load"`, when shown; `"timer"`, every `every` seconds). A Button's `on` runs them: `"on": {"press": {"run": ["data"]}}`. It runs only a workflow that's one of your own tools and needs no approval, by itself or when pressed; anything else waits for the user to run it by name. Most widgets you show need none: put the values in as static ones.

## Components

Each component's type, its name in the Layout Editor and what it is; a container holds others. A control's value is what a `control` binding reads, and its `value` property is where it starts. Then each property: its id, its type, its choices, its default, and when it applies.

<!-- The components, made from the Layout Editor’s descriptors by `npm run widget-skill`: not edited by hand. -->

### Layout › Arrange

- `column`, Column, a container: Components one under another.
  `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels; `align` enum ("stretch" | "start" | "center" | "end") = "stretch"; `justify` enum ("fill" | "start" | "center" | "end" | "between" | "around" | "evenly") = "start": Where what’s inside sits along it, or Fill to share its free space.
- `row`, Row, a container: Components side by side, wrapping when there’s no room.
  `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels; `align` enum ("stretch" | "start" | "center" | "end") = "center"; `justify` enum ("fill" | "start" | "center" | "end" | "between" | "around" | "evenly") = "fill": Where what’s inside sits along it, or Fill to share its free space; `wrap` bool = true.
- `grid`, Grid, a container: Components in equal columns.
  `columns` int = 2; `phone_columns` int = 1: Its columns on a site’s page narrower than 600 pixels, no more than Columns; a span takes no more of them; `row_height` enum ("auto" | "equal" | "custom") = "auto": Each row as tall as it needs, all as tall as the tallest, or in pixels; `custom_row_height` int = 120, while `row_height` is "custom": In pixels; `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels.
- `stack`, Stack, a container: Components in layers, each over the one before: text over a picture.
- `spacer`, Spacer: Space in a row or column: the free space, pushing what’s after it to the end, or a size.
  `size` enum ("fill" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "fill"; `custom_size` int = 16, while `size` is "custom": In pixels.
- `slot`, Slot: In a web template, where a page’s own components go, or a post’s Body: named, Content first.
  `name` string = "Content": What a page’s components name to fill it: one naming none fills Content, or the first slot.
- `carousel`, Carousel, a container: Components side by side in a strip that slides, dragged or by its buttons.
  `item_width` int = 224: Each component’s, in pixels; `space` int = 16: In pixels; `buttons` bool = true: Previous and Next under it, while it doesn’t all fit.
- `masonry`, Masonry Grid, a container: Components in columns, each under the one before without rows: cards of different heights.
  `columns` int = 3; `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels.
- `divider`, Divider: A line between what’s above it and below.
  `thickness` enum ("sm" | "md" | "lg") = "sm"; `colour` enum ("normal" | "primary" | "accent") = "normal".
- `repeat`, Repeat, a container: The components inside it, or another widget, for each item of a list.
  `source` enum ("items" | "posts") = "items": Items: a list set here or bound to one. Posts: a site’s posts, as the settings below choose; on a site’s page, filled in when it’s published and drawn again when they change; `items` json, while `source` is not "posts": A list: the components inside show each item’s fields by Item bindings, or a widget’s parameters of the same name take them; `posts_site` enum (""), while `source` is "posts": The site whose posts it lists, chosen here or bound to a parameter, so one widget serves several sites. In a site’s own page or template, that site; `posts_status` enum ("published" | "draft" | "scheduled" | "all") = "published", while `source` is "posts": Which posts it lists. Drafts, Scheduled and All show only inside JIG, on a dashboard or in the Layout Editor: a page with one isn’t published; `posts_type` string, while `source` is "posts": A post type’s name, Posts or Projects say; empty, every type; `posts_tag` string, while `source` is "posts": Only the posts with this tag; empty, any; `posts_count` int = 5, while `source` is "posts"; `posts_order` enum ("newest" | "oldest" | "title") = "newest", while `source` is "posts"; `posts_exclude` bool = true, while `source` is "posts": On a post’s page, the post itself isn’t listed; `direction` enum ("column" | "row" | "grid") = "column"; `columns` int = 2, while `direction` is "grid"; `phone_columns` int = 1, while `direction` is "grid": Its columns on a site’s page narrower than 600 pixels, no more than Columns; `gap` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "xs"; `custom_gap` int = 8, while `gap` is "custom": In pixels.

### Layout › Panels

- `card`, Card, a container: Components on a card, with a title.
  `title` string.
- `tabs`, Tabs, a container: One component per tab: the first tab shows the first component inside.
  `labels` string = "One, Two": The tabs’ names, separated by commas.
- `accordion`, Accordion, a container: One component per section, each opened by its name: the first section holds the first component inside.
  `labels` string = "One, Two": The sections’ names, separated by commas; `first` bool = true: The first section starts open; `several` bool = false: Opening a section leaves the others open; off, it closes them.
- `form`, Form, a container: Fields to fill in and a button to send them: on a published page, sent into the site’s submissions table. Events: `submit`.
  `name` string = "Contact": What its submissions are named in the table, and what a Form Submitted trigger matches; `submit` string = "Send"; `message` string = "Thanks, it’s on its way.": Shown under it once it’s sent, on a published page; `then` string: Where a visitor goes once it’s sent: a page of the site, followed when it moves, or a web address; empty stays on this one, its Thank You shown.

### Layout › Another widget

- `widget`, Widget: Another widget, its parameters bound here.

### Display › Text

- `text`, Text: A line or paragraph of text.
  `text` string = "Text"; `size` enum ("2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "4xl" | "5xl" | "custom") = "sm"; `custom_size` int = 72, while `size` is "custom": In pixels: a slide’s title or a poster’s; `weight` enum ("light" | "regular" | "medium" | "semibold" | "bold" | "black") = "regular"; `font` enum ("body" | "display" | "mono" | "quote") = "body"; `italic` bool = false; `underline` bool = false; `strikethrough` bool = false; `transform` enum ("none" | "uppercase" | "lowercase" | "capitalize") = "none"; `line_height` enum ("none" | "tight" | "snug" | "normal" | "relaxed" | "loose") = "normal"; `letter_spacing` enum ("tightest" | "tight" | "normal" | "wide" | "wider" | "widest") = "normal"; `tone` string ("primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "primary"; `align` enum ("left" | "center" | "right" | "justify") = "left"; `vertical_align` enum ("top" | "middle" | "bottom") = "top": Where it sits in a box taller than it.
- `heading`, Heading: A title, level 1 to 6, in the theme’s heading styles: one Level 1 per page reads best.
  `text` string = "Heading"; `level` enum ("1" | "2" | "3" | "4" | "5" | "6") = "2": 1 is the page’s title, 2 a section’s, and so on down to 6: what a screen reader and a search engine read as its outline; `size` enum ("theme" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "4xl" | "5xl" | "custom") = "theme": Theme: as the theme draws it; `custom_size` int = 72, while `size` is "custom": In pixels: a slide’s title or a poster’s; `weight` enum ("theme" | "light" | "regular" | "medium" | "semibold" | "bold" | "black") = "theme": Theme: as the theme draws it; `font` enum ("theme" | "body" | "display" | "mono" | "quote") = "theme": Theme: as the theme draws it; `italic` bool = false; `underline` bool = false; `strikethrough` bool = false; `transform` enum ("none" | "uppercase" | "lowercase" | "capitalize") = "none"; `line_height` enum ("theme" | "none" | "tight" | "snug" | "normal" | "relaxed" | "loose") = "theme": Theme: as the theme draws it; `letter_spacing` enum ("theme" | "tightest" | "tight" | "normal" | "wide" | "wider" | "widest") = "theme": Theme: as the theme draws it; `tone` string ("theme" | "primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "theme": Theme: as the theme draws it; `align` enum ("theme" | "left" | "center" | "right" | "justify") = "theme": Theme: as the theme draws it; `vertical_align` enum ("top" | "middle" | "bottom") = "top": Where it sits in a box taller than it.
- `markdown`, Markdown: Markdown, as chat replies show it.
  `text` string = "**Markdown**"; `size` enum ("theme" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "4xl" | "5xl" | "custom") = "theme": Theme: as the theme draws it; `custom_size` int = 72, while `size` is "custom": In pixels: a slide’s title or a poster’s; `weight` enum ("theme" | "light" | "regular" | "medium" | "semibold" | "bold" | "black") = "theme": Theme: as the theme draws it; `font` enum ("theme" | "body" | "display" | "mono" | "quote") = "theme": Theme: as the theme draws it; `italic` bool = false; `underline` bool = false; `strikethrough` bool = false; `transform` enum ("none" | "uppercase" | "lowercase" | "capitalize") = "none"; `line_height` enum ("theme" | "none" | "tight" | "snug" | "normal" | "relaxed" | "loose") = "theme": Theme: as the theme draws it; `letter_spacing` enum ("theme" | "tightest" | "tight" | "normal" | "wide" | "wider" | "widest") = "theme": Theme: as the theme draws it; `tone` string ("theme" | "primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "theme": Theme: as the theme draws it; `align` enum ("theme" | "left" | "center" | "right" | "justify") = "theme": Theme: as the theme draws it; `vertical_align` enum ("top" | "middle" | "bottom") = "top": Where it sits in a box taller than it.
- `badge`, Badge: A short label in a colour.
  `text` string = "Badge"; `colour` enum ("neutral" | "primary" | "accent" | "success" | "info" | "warning" | "error") = "neutral".

### Display › Status

- `alert`, Alert: A message in a feedback colour, with an action to run. Events: `action`.
  `variant` enum ("info" | "success" | "warning" | "error") = "info"; `title` string = "Title"; `description` string; `action` string: Shown as a link that fires Action; empty for none.
- `callout`, Callout: A note set apart, with an icon for its kind.
  `variant` enum ("neutral" | "info" | "success" | "warning" | "error") = "neutral"; `title` string = "Title"; `description` string.
- `emptystate`, Empty State: What shows when there’s nothing: an icon, a title and a line.
  `icon` string = "lucide:inbox"; `title` string = "Nothing here yet"; `description` string.
- `spinner`, Spinner: A turning ring: something is on its way.
  `size` int = 24: In pixels; `colour` string ("primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "accent".

### Display › Data

- `stat`, Stat: A number with a label.
  `label` string = "Label"; `value` string = "0"; `unit` string; `trend` enum ("none" | "up" | "down" | "neutral") = "none"; `change` string: Shown beside the trend: “+4%”.
- `progress`, Progress: A bar filled to a percentage.
  `value` float = 50; `label` string; `show` bool = true.
- `meter`, Meter: A value in a range, coloured by whether it’s good: disk space, a score.
  `label` string; `value` float = 50; `min` float = 0; `max` float = 100; `low` float = 25: Up to here is low; `high` float = 75: From here on is high; `better` enum ("high" | "middle" | "low") = "high": Which part is good, in green; the far one is bad, in red; `show` bool = true; `unit` string: Shown after the value: “%”, “ GB”.
- `progressring`, Progress Ring: A ring filled to a value out of a most.
  `value` float = 50; `max` float = 100; `label` string: In the middle; empty shows the percentage; `show` bool = true; `size` int = 64: In pixels; `thickness` int = 6: In pixels; `colour` string ("primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "accent".
- `stars`, Stars: A score as stars, halves too, read only; Rating is the one to set.
  `value` float = 4; `max` int = 5; `count` int = 0: How many it’s from, shown after it; 0 for none; `size` int = 16: In pixels.
- `chart`, Chart: A chart or graph: one a data source’s Chart node made, or one written here from a starting point.
  `chart` chart = {"tooltip":{"trigger":"axis"},"legend":{"type":"scroll","top":0},"dataset":{"source":[{"Month":"Jan","Sales":120,"Costs":80},{"Month":"Feb","Sales":132,"Costs":90},{"Month":"Mar","Sales":101,"Costs":70},{"Month":"Apr","Sales":134,"Costs":95},{"Month":"May","Sales":190,"Costs":120},{"Month":"Jun","Sales":230,"Costs":140}]},"xAxis":{"type":"category"},"yAxis":{"type":"value"},"series":[{"type":"bar"},{"type":"bar"}]}: An Apache ECharts option: bind a Chart node’s output, or start from one here and write on; `data` json: Rows the chart is drawn from, as its dataset: each series takes the next column. Empty keeps the chart’s own; `chart_height` int = 240: In pixels; `label` string: What it shows, for screen readers.

### Display › Lists

- `table`, Table: Rows of a list of objects, as columns.
  `rows` json; `columns` string: Fields to show, separated by commas; empty shows the first row’s.
- `list`, List: Each item of a list on a line.
  `source` enum ("items" | "posts") = "items": Items: a list set here or bound to one. Posts: a site’s posts, as the settings below choose; on a site’s page, filled in when it’s published and drawn again when they change; `items` json, while `source` is not "posts"; `posts_site` enum (""), while `source` is "posts": The site whose posts it lists, chosen here or bound to a parameter, so one widget serves several sites. In a site’s own page or template, that site; `posts_status` enum ("published" | "draft" | "scheduled" | "all") = "published", while `source` is "posts": Which posts it lists. Drafts, Scheduled and All show only inside JIG, on a dashboard or in the Layout Editor: a page with one isn’t published; `posts_type` string, while `source` is "posts": A post type’s name, Posts or Projects say; empty, every type; `posts_tag` string, while `source` is "posts": Only the posts with this tag; empty, any; `posts_count` int = 5, while `source` is "posts"; `posts_order` enum ("newest" | "oldest" | "title") = "newest", while `source` is "posts"; `posts_exclude` bool = true, while `source` is "posts": On a post’s page, the post itself isn’t listed; `numbered` bool = false.
- `timeline`, Timeline: Events in order down a line: each a Title, Date, Description, Icon and Colour.
  `source` enum ("items" | "posts") = "items": Items: a list set here or bound to one. Posts: a site’s posts, as the settings below choose; on a site’s page, filled in when it’s published and drawn again when they change; `items` json, while `source` is not "posts": A list: each item’s fields are read by name, or text; `posts_site` enum (""), while `source` is "posts": The site whose posts it lists, chosen here or bound to a parameter, so one widget serves several sites. In a site’s own page or template, that site; `posts_status` enum ("published" | "draft" | "scheduled" | "all") = "published", while `source` is "posts": Which posts it lists. Drafts, Scheduled and All show only inside JIG, on a dashboard or in the Layout Editor: a page with one isn’t published; `posts_type` string, while `source` is "posts": A post type’s name, Posts or Projects say; empty, every type; `posts_tag` string, while `source` is "posts": Only the posts with this tag; empty, any; `posts_count` int = 5, while `source` is "posts"; `posts_order` enum ("newest" | "oldest" | "title") = "newest", while `source` is "posts"; `posts_exclude` bool = true, while `source` is "posts": On a post’s page, the post itself isn’t listed; `compact` bool = true.
- `feeditem`, Feed Item: One entry of a feed: who or what, a title, a line and when.
  `title` string = "Title"; `body` string; `time` string: Shown as written: “2 hours ago”; `name` string: Shown as an avatar, its initial or Picture, instead of the icon; `picture` string: An http(s) address, or a path in the files folder; `icon` string = "lucide:bell"; `variant` enum ("default" | "info" | "success" | "warning" | "error") = "default"; `read` bool = true: Off marks it unread, with a dot; `link` string: A web address, opened in a new tab, or a page of the site, opened in the same tab once published.
- `linklist`, Link List: Links, each a Label, Link, Icon and Badge: a web address in a new tab, or a page of the site; bound to Pages, a site’s menu.
  `source` enum ("items" | "posts") = "items": Items: a list set here or bound to one. Posts: a site’s posts, as the settings below choose; on a site’s page, filled in when it’s published and drawn again when they change; `items` json, while `source` is not "posts": Its links, each a Label and a Link; or a list bound to it, its items’ fields read by name; `posts_site` enum (""), while `source` is "posts": The site whose posts it lists, chosen here or bound to a parameter, so one widget serves several sites. In a site’s own page or template, that site; `posts_status` enum ("published" | "draft" | "scheduled" | "all") = "published", while `source` is "posts": Which posts it lists. Drafts, Scheduled and All show only inside JIG, on a dashboard or in the Layout Editor: a page with one isn’t published; `posts_type` string, while `source` is "posts": A post type’s name, Posts or Projects say; empty, every type; `posts_tag` string, while `source` is "posts": Only the posts with this tag; empty, any; `posts_count` int = 5, while `source` is "posts"; `posts_order` enum ("newest" | "oldest" | "title") = "newest", while `source` is "posts"; `posts_exclude` bool = true, while `source` is "posts": On a post’s page, the post itself isn’t listed; `direction` enum ("down" | "across") = "down": One under another, or side by side as a menu; `divided` bool = false; `compact` bool = true; `breadcrumbs` bool = false: Drawn as a trail: across, small, a › between, the last as the page it’s on, not a link.
- `taggroup`, Tag Group: Badges for each item of a list, wrapping: each a Text and Colour.
  `items` json: A list: each item’s fields are read by name, or text; `colour` enum ("neutral" | "primary" | "accent" | "info" | "success" | "warning" | "error") = "neutral": For a tag without its own.

### Display › Media

- `image`, Image: A picture from the image resources, the files folder or a web address.
  `src` string: An image resource (its reference, image:<id>), a path in the files folder, or an http(s) address; `alt` string: What the picture shows, read to those who can’t see it; left empty, it’s taken as only for its look; `link` string: A web address, opened in a new tab, or a page of the site, opened in the same tab once published; `fit` enum ("contain" | "cover") = "contain"; `max` int = 0: Its longer side at most, in pixels; 0 fills the width; `ratio` enum ("auto" | "square" | "3-2" | "4-3" | "4-5" | "16-9" | "9-16" | "widescreen" | "anamorphic" | "imax" | "custom") = "auto": Width to height; Fit says how the picture fills it; `custom_ratio` string = "5:4", while `ratio` is "custom": Width to height, as 5:4, 5/4 or 1.25; `opacity` int = 100: How much of it shows, in percent: less lets what’s behind it through; `blur` int = 0: How much it’s blurred, in pixels, within its box.
- `icon`, Icon: An icon, in a size and colour.
  `icon` string = "lucide:star"; `size` int = 24: In pixels; `colour` string ("primary" | "secondary" | "tertiary" | "accent" | "success" | "warning" | "error") = "primary".
- `avatar`, Avatar: Someone as a picture, their initial or an icon, with a badge.
  `name` string = "Ada"; `picture` string: An http(s) address, or a path in the files folder; `icon` string = "lucide:user": Shown with no name or picture; `size` int = 40: In pixels; `badge` enum ("none" | "dot" | "count" | "status") = "none"; `count` int = 1, while `badge` is "count"; `status` enum ("info" | "success" | "warning" | "error" | "unknown") = "success", while `badge` is "status".
- `avatargroup`, Avatar Group: People as overlapping avatars, each a Name and Picture, the rest counted.
  `items` json: A list: each item’s fields are read by name, or text; `max` int = 5: Shown before the rest are counted; `size` int = 36: In pixels.
- `thumbnail`, Thumbnail: A picture in a frame of a set shape, with a caption and a link.
  `src` string: An http(s) address, or a path in the files folder; `caption` string; `ratio` enum ("1:1" | "4:3" | "3:2" | "16:9" | "2:3" | "21:9") = "16:9"; `rounded` bool = true; `link` string: A web address, opened in a new tab, or a page of the site, opened in the same tab once published.
- `qrcode`, QR Code: Text or an address as a QR code, to scan with a phone.
  `value` string = "https://example.org"; `size` int = 160: In pixels.
- `shape`, Shape: A rectangle, an ellipse or a line, filling its box: a page’s bands, frames and arrows.
  `kind` enum ("rectangle" | "ellipse" | "line") = "rectangle"; `colour` string ("none" | "primary" | "accent" | "success" | "info" | "warning" | "error" | "text" | "quiet" | "border" | "surface" | "subtle" | "page") = "accent": Its fill, or the line’s colour; `outline` string ("none" | "primary" | "accent" | "success" | "info" | "warning" | "error" | "text" | "quiet" | "border" | "surface" | "subtle" | "page") = "none", while `kind` is not "line"; `thickness` int = 2: The line’s or the outline’s, in pixels; `dashes` enum ("solid" | "dashed" | "dotted") = "solid"; `corners` int = 0, while `kind` is "rectangle": Rounded, in pixels; `direction` enum ("across" | "down" | "down-right" | "up-right") = "across", while `kind` is "line"; `arrows` enum ("none" | "end" | "start" | "both") = "none", while `kind` is "line"; `opacity` int = 100: In percent: 100 is solid, less shows what’s under it.
- `video`, Video: A video to play, from the web or the files folder.
  `src` string: An http(s) address, or a path in the files folder; one from the web loads when asked; `poster` string: A picture shown before it plays; `title` string; `ratio` enum ("16:9" | "4:3" | "1:1" | "21:9") = "16:9"; `loop` bool = false: Starts again when it ends.
- `audio`, Audio: A recording to play, with its title and artist.
  `src` string: An http(s) address, or a path in the files folder; one from the web loads when asked; `title` string; `artist` string; `loop` bool = false: Starts again when it ends.
- `map`, Map: OpenStreetMap’s map of a place, shown when asked.
  `latitude` float = 43.6532: North of the equator, in degrees; south is negative; `longitude` float = -79.3832: East of Greenwich, in degrees; west is negative; `zoom` int = 13: From 1, the world, to 19, a street; `marker` bool = true: A pin at the place; `ratio` enum ("16:9" | "4:3" | "1:1" | "21:9") = "16:9"; `rounded` bool = true.

### Controls › Actions

- `button`, Button: Runs data sources when pressed, or goes to its Link. Events: `press`.
  `label` string = "Run"; `icon` string = "lucide:play"; `link` string: Where it goes when pressed: a web address, in a new tab, or a page of the site, which only a published page follows; Press fires all the same; `variant` enum ("solid" | "outline" | "ghost") = "solid"; `size` enum ("xs" | "sm" | "md" | "lg") = "sm"; `colour` string ("primary" | "accent" | "success" | "warning" | "error") = "primary".
- `iconbutton`, Icon Button: An icon that runs data sources when pressed, or goes to its Link, its Label the tooltip. Events: `press`.
  `icon` string = "lucide:play"; `label` string = "Run": Shown as its tooltip, and read out; `link` string: Where it goes when pressed: a web address, in a new tab, or a page of the site, which only a published page follows; Press fires all the same; `variant` enum ("solid" | "outline" | "ghost") = "ghost"; `size` enum ("xs" | "sm" | "md" | "lg") = "sm"; `colour` string ("primary" | "accent" | "success" | "warning" | "error") = "primary".
- `buttongroup`, Button Group: Buttons side by side, each firing Press; it holds the label of the one pressed. Its value: string. Events: `press`.
  `options` string = "Back, Next": Separated by commas, or a list: text, or items with a Label and an Icon; `variant` enum ("solid" | "outline" | "ghost") = "outline"; `size` enum ("xs" | "sm" | "md" | "lg") = "sm"; `colour` string ("primary" | "accent" | "success" | "warning" | "error") = "primary"; `attached` bool = true: Joined into one bar, or apart.
- `splitbutton`, Split Button: A button with a menu of others beside it, each firing Press; it holds the label of the one pressed. Its value: string. Events: `press`.
  `label` string = "Run"; `icon` string; `options` string = "Run All, Run Again": Separated by commas, or a list: text, or items with a Label and an Icon; `variant` enum ("solid" | "outline" | "ghost") = "solid".
- `themeswitch`, Theme Switch: A button that switches a published page between light and dark, remembered for the reader, on a site whose Side is Both.
  `label` string = "Light or dark": Shown as its tooltip, and read out; `variant` enum ("solid" | "outline" | "ghost") = "ghost"; `size` enum ("xs" | "sm" | "md" | "lg") = "sm".

### Controls › Text

- `textfield`, Text Field: A line of text to type; Change fires on Enter or leaving it. Its value: string. Events: `change`.
  `label` string = "Text"; `kind` enum ("text" | "email" | "url") = "text": What’s typed, and checked: an email or a web address gets its keyboard on a phone, and the browser’s autofill; `value` string; `placeholder` string; `required` bool = false: Events that read it wait until it holds something.
- `textarea`, Text Area: Lines of text to type; Change fires on leaving it. Its value: string. Events: `change`.
  `label` string = "Text"; `value` string; `rows` int = 3; `required` bool = false: Events that read it wait until it holds something.
- `password`, Password: A password, hidden as it’s typed and kept out of the run’s record and the log; Change fires on Enter or leaving it. Its value: string. Events: `change`.
  `label` string = "Password"; `placeholder` string; `required` bool = false: Events that read it wait until it holds something.
- `code`, Code: A one-time code, a box per character; Change fires once it’s filled. Its value: string. Events: `change`.
  `label` string = "Code"; `length` int = 6; `kind` enum ("numeric" | "alphanumeric") = "numeric"; `masked` bool = false: Shown as dots, as a password is; `required` bool = false: Events that read it wait until it holds something.
- `phone`, Phone: A phone number with its country’s code; it holds the whole number, as +15551234567. Its value: string. Events: `change`.
  `label` string = "Phone"; `country` string = "CA": Where its code is from at first, as a two-letter code: CA, GB, US; `value` string; `required` bool = false: Events that read it wait until it holds something.
- `search`, Search: Words to search for; Change fires once typing settles, or on Enter. Its value: string. Events: `change`.
  `placeholder` string = "Search"; `value` string.

### Controls › Choice

- `switch`, Switch: On or off. Its value: bool. Events: `change`.
  `label` string = "Switch"; `value` bool = false; `required` bool = false: Events that read it wait until it holds something.
- `colour`, Colour: A colour, picked or typed, as #rrggbb. Its value: string. Events: `change`.
  `label` string = "Colour"; `value` string = "#3B82F6": #rrggbb, or with its alpha.
- `checkboxes`, Checkboxes: Any of a list of options, each with a box; it holds those checked, as a list. Its value: json. Events: `change`.
  `label` string = "Options"; `options` string = "One, Two, Three": Separated by commas, or a list of text or of items with a Value and a Label or Name; `value` string: Those checked, separated by commas; `direction` enum ("vertical" | "horizontal") = "vertical"; `required` bool = false: Events that read it wait until it holds something.
- `choice`, Choice: One of a few options, all in view: radio buttons or segments. Its value: string. Events: `change`.
  `label` string = "Choice"; `options` string = "One, Two, Three": Separated by commas, or a list of text or of items with a Value and a Label or Name; `value` string; `style` enum ("radio" | "segments") = "radio"; `direction` enum ("vertical" | "horizontal") = "vertical", while `style` is "radio"; `segments_direction` enum ("horizontal" | "vertical") = "horizontal", while `style` is "segments"; `required` bool = false: Events that read it wait until it holds something.
- `select`, Select: One of a list of options. Its value: string. Events: `change`.
  `label` string = "Choice"; `options` string = "One, Two, Three": Separated by commas, or a list; `value` string; `required` bool = false: Events that read it wait until it holds something.
- `multiselect`, Multi Select: Any of a list of options, from a dropdown; it holds those chosen, as a list. Its value: json. Events: `change`.
  `label` string = "Choices"; `options` string = "One, Two, Three": Separated by commas, or a list of text or of items with a Value and a Label or Name; `value` string: Those chosen, separated by commas; `placeholder` string = "Choose…"; `max` int = 0: How many can be chosen; 0 for any; `required` bool = false: Events that read it wait until it holds something.
- `tags`, Tags: Words typed as tags, each added with Enter or a comma; it holds them, as a list. Its value: json. Events: `change`.
  `label` string = "Tags"; `value` string: Separated by commas; `placeholder` string; `required` bool = false: Events that read it wait until it holds something.

### Controls › Number

- `number`, Number Field: A number to type or drag. Its value: float. Events: `change`.
  `label` string = "Number"; `value` float = 0; `min` string: Empty for none; `max` string: Empty for none; `integer` bool = false.
- `counter`, Counter: A whole number to type, or step with − and +. Its value: int. Events: `change`.
  `label` string = "Count"; `value` int = 0; `min` string: Empty for none; `max` string: Empty for none; `required` bool = false: Events that read it wait until it holds something.
- `slider`, Slider: A number between a min and a max, dragged; Change fires once it settles. Its value: float. Events: `change`.
  `label` string = "Amount"; `value` float = 50; `min` float = 0; `max` float = 100; `step` float = 1: What a move changes it by; `unit` string: Shown after the value: “%”, “ °C”; `show` bool = true.
- `range`, Range: A low and a high number between a min and a max; it holds both, as a list. Its value: json. Events: `change`.
  `label` string = "Range"; `value` string = "25, 75": The low and the high, separated by a comma; `min` float = 0; `max` float = 100; `step` float = 1: What a move changes it by; `unit` string: Shown after the value: “%”, “ °C”; `show` bool = true.
- `rating`, Rating: Stars out of a number; it holds how many are chosen. Its value: int. Events: `change`.
  `label` string = "Rating"; `value` int = 0; `max` int = 5; `required` bool = false: Events that read it wait until it holds something.

### Controls › Date and Time

- `date`, Date: A day, as YYYY-MM-DD. Its value: string. Events: `change`.
  `label` string = "Date"; `value` string: YYYY-MM-DD; empty for none; `required` bool = false: Events that read it wait until it holds something.
- `time`, Time: A time of day, as HH:MM, typed or picked. Its value: string. Events: `change`.
  `label` string = "Time"; `value` string: HH:MM; empty for none; `step` int = 5: Between the minutes listed; `required` bool = false: Events that read it wait until it holds something.
- `calendar`, Calendar Month: A month to pick a day on, as YYYY-MM-DD, with days marked: a list’s dates. Its value: string. Events: `change`.
  `value` string: YYYY-MM-DD, the month shown first; empty for none, showing this month; `marked` json: A list of days as YYYY-MM-DD, or items with a Date field, each marked with a dot; `required` bool = false: Events that read it wait until it holds something.

### Controls › Files

- `imagefield`, Image Field: A picture to choose or bring from this computer; it holds its path. Its value: string. Events: `change`.
  `label` string = "Picture"; `value` string; `folder` string = "Uploads": The folder in the files folder a file from this computer goes into; `drop` bool = true: A zone to drop a file on, or click to bring one, while none is chosen; `required` bool = false: Events that read it wait until it holds something.
- `filefield`, File Field: A file to choose or bring from this computer; it holds its path. Its value: string. Events: `change`.
  `label` string = "File"; `value` string; `folder` string = "Uploads": The folder in the files folder a file from this computer goes into; `drop` bool = true: A zone to drop a file on, or click to bring one, while none is chosen; `required` bool = false: Events that read it wait until it holds something.

### Controls › Navigation

- `stepper`, Stepper: Steps one under another, those before the current one done; it holds the current one’s number, set by clicking a step. Its value: int. Events: `change`.
  `steps` string = "Choose, Check, Send": Separated by commas, or a list: text, or items with a Label and a Description; `value` int = 1; `numbered` bool = false: Step 1, Step 2… over each label.
- `pagination`, Pagination: Page numbers with Previous and Next; it holds the page shown. Its value: int. Events: `change`.
  `pages` int = 10; `value` int = 1; `round` bool = false.
- `languageswitch`, Language Switcher: Links to a published page’s versions in the site’s other languages, each named in its own language; a language the page has no version in is left out.
  `label` string: Read out, naming the links; empty, Languages in the page’s language; `show` enum ("names" | "tags") = "names": Each language’s own name, Français, or its tag, FR; `current` bool = true: Show the page’s own language too, marked, not linked.

### Every component’s Layout

- `visible` bool = true: Shown, or hidden and taking no room; bind it to a control for a Switch or a Choice to show and hide it.
- `span_columns` int = 1, in a grid: The grid’s columns it takes.
- `span_rows` int = 1, in a grid: The grid’s rows it takes.
- `width` enum ("auto" | "hug" | "fill" | "fixed") = "auto": Auto as what holds it lays it out, Hug its own size, Fill what’s free, or Fixed in pixels. Not on `spacer`.
- `fixed_width` int = 200, while `width` is "fixed": In pixels. Not on `spacer`.
- `height` enum ("auto" | "hug" | "fill" | "fixed") = "auto": Auto as what holds it lays it out, Hug its own size, Fill what’s free, or Fixed in pixels. Not on `spacer`.
- `fixed_height` int = 120, while `height` is "fixed": In pixels. Not on `spacer`.
- `overflow` enum ("visible" | "scroll" | "hidden") = "visible": What’s too big for its box: shown past it, scrolled, or cut off at its edge. Not on `spacer`.
- `place` enum ("auto" | "top-left" | "top" | "top-right" | "left" | "center" | "right" | "bottom-left" | "bottom" | "bottom-right") = "auto": Where it sits in what holds it. Not on `spacer`.
- `position` enum ("normal" | "sticky") = "normal": Sticky stays at the top as the page scrolls, while what holds it is on screen: a header put straight on the page stays all the way down. Not on `spacer`.
- `sticky_offset` int = 0, while `position` is "sticky": In pixels. Not on `spacer`.
- `padding` enum ("theme" | "none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "theme": Theme: as the theme draws it; None: none at all. Not on `spacer`, `shape`.
- `custom_padding` int = 8, while `padding` is "custom": In pixels. Not on `spacer`, `shape`.
- `margin` enum ("none" | "3xs" | "2xs" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "custom") = "none". Not on `spacer`.
- `custom_margin` int = 8, while `margin` is "custom": In pixels. Not on `spacer`.
- `background` string ("theme" | "none" | "surface" | "raised" | "subtle" | "base" | "primary" | "accent" | "success" | "info" | "warning" | "error" | "picture") = "theme": Theme: as the theme draws it; None: none at all. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_opacity` int = 100, while `background` is not "none" or "theme" or "card" or "picture": How much of its colour shows, in percent: less lets what’s behind it through. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_picture` string, while `background` is "picture": A picture in the files folder or the image resources. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_dim` int = 0, while `background` is "picture": How far the picture fades into the page’s colour, in percent, so what’s over it reads. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_blur` int = 0, while `background` is "picture": How much the picture is blurred, in pixels, within its edges. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_size` enum ("cover" | "contain" | "auto" | "custom") = "cover", while `background` is "picture": Cover fills it, cut to fit; Contain shows all of the picture; Auto at its own size; Custom at a width in pixels. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_custom_size` int = 320, while `background_size` is "custom": In pixels, its height in proportion. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_position` enum ("top-left" | "top" | "top-right" | "left" | "center" | "right" | "bottom-left" | "bottom" | "bottom-right") = "center", while `background` is "picture": Where the picture sits, and what’s kept when it’s cut to fit. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_repeat` enum ("none" | "both" | "x" | "y") = "none", while `background` is "picture": Tiled across, down or both, where the picture is smaller than its box. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `background_attachment` enum ("scroll" | "fixed") = "scroll", while `background` is "picture": Fixed keeps it still in the window as the page scrolls, sized to the window, so it’s the same on a short page and a long one. Not on `spacer`, `shape`, `button`, `iconbutton`, `buttongroup`.
- `backdrop_blur` int = 0: Blurs what’s behind it, in pixels, as frosted glass: give it a Background with less Opacity to see it. Not on `spacer`, `shape`.
- `radius` enum ("theme" | "none" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "pill" | "custom") = "theme": Theme: as the theme draws it; None: none at all. Not on `spacer`, `shape`.
- `custom_radius` int = 8, while `radius` is "custom": In pixels. Not on `spacer`, `shape`.
- `border` enum ("theme" | "none" | "sm" | "md" | "lg") = "theme": Theme: as the theme draws it; None: none at all. Not on `spacer`, `shape`.
- `border_colour` string ("default" | "strong" | "accent" | "success" | "warning" | "error") = "default", while `border` is not "none" or "theme". Not on `spacer`, `shape`.
- `shadow` enum ("theme" | "none" | "xs" | "sm" | "md" | "lg" | "xl" | "2xl" | "inner") = "theme": Theme: as the theme draws it; None: none at all. Not on `spacer`, `shape`.
- `effects` json: Drawn over the background, bottom to top; a published page draws them too, still for a reader who asks for less motion. Only on `column`, `row`, `grid`, `stack`.
- `aspect` enum ("auto" | "square" | "3-2" | "4-3" | "4-5" | "16-9" | "9-16" | "widescreen" | "anamorphic" | "imax" | "custom") = "auto": Width to height. Not on `spacer`, `image`.
- `custom_aspect` string = "5:4", while `aspect` is "custom": Width to height, as 5:4, 5/4 or 1.25. Not on `spacer`, `image`.
- `form` enum ("normal" | "compact") = "compact". Only on `textfield`, `textarea`, `password`, `code`, `phone`, `search`, `number`, `counter`, `slider`, `range`, `rating`, `switch`, `checkboxes`, `choice`, `select`, `multiselect`, `tags`, `date`, `time`, `calendar`.

<!-- The end of the components. -->
