# The layout document

> Status: Implemented (`engine/jig/layouts.py`).

A layout is a document built from design-system components, showing and acting on workflows. This page covers what a layout is for, what its document holds, its data sources (a workflow or a single node), and the component descriptors the editor draws it from.

## The idea

A widget is to a dashboard what a group is to a workflow: a **definition with an interface**, placed as **instances** that each set their own parameter values ([graph/groups.md](../../graph/groups.md#definitions-and-instances)). A weather widget has a City parameter, so a dashboard can show it twice with two cities.

Widgets do no work themselves:

- Everything they show comes from static values, their parameters or **workflow runs**.
- Everything they do (a button pressed, a control changed) **runs a workflow**.

So a widget's logic is always a workflow the user can open, test and reuse elsewhere.

## The simplest widget: a workflow form

Any saved workflow, asset or not, can be placed on a dashboard as a **workflow form**, without building anything. Its inputs are fields (the same widgets its sockets have in the node editor), with a Run button, and its outputs are shown as Preview nodes show them ([dashboard/placements.md](../dashboard/placements.md#workflow-forms)). The Layout Editor is for when the user wants a layout of their own.

## Area widgets

An **area widget** puts an editor itself on a dashboard: an area holding a Tasks board, a Chat, the Info log or any other editor ([dashboard/placements.md](../dashboard/placements.md#area-widgets)). It's a kind of placement beside workflow forms and widgets, not a component inside a widget.

## Version 1

The first version is about having widgets on dashboards, not about the editing experience:

- **The widget model** below in full: definitions, parameters, components, data sources, actions, bindings and update modes. Dashboards depend on it, and it's hard to change later.
- **A basic Layout Editor** (named the Widget Editor at first): the component tree as an indented list with Add, Delete, Move Up and Down, Move In and Out, and dragging; the selected component's properties and bindings in the sidebar; and the widget live beside them. There's no drag-and-drop canvas yet.

Drag-and-drop layout and a component gallery come once dashboards are in use. Charts came later, as the [Chart](../../graph/charts.md#in-a-widget) display component.

## Types, name and size

A layout is a document in `data/layouts/<id>.json`, key `layout:<id>`. Its **type** says what it's for:

| Type | What it is | A fixed-size page? |
|---|---|---|
| **Widget** | Placed on dashboards | Never |
| **Layout** | A document of [pages](pages.md#pages) | May be |
| **Document Template** | What a Layout's pages are based on | Always |
| **Page** | A site's page | May be |
| **Web Template** | What a site's Pages and posts are drawn in ([Web templates](web-pages.md#web-templates)) | Never |

A [fixed-size page](pages.md#fixed-size-pages) has a page size; the rest flow.

A layout also has:

- **A name**: its type's (Widget or Page) if it's given none.
- **A description, a catalogue and an icon.**
- **The size it's placed at**, in a dashboard's grid cells: `w` columns (4 at first), and a height, either `fit` (the rows it needs where it's placed, at first) or `h` rows ([dashboard/placements.md](../dashboard/placements.md#fitting-a-widget)). One saved before Fit had its height reads as Fit, its rows kept for Rows.
- **Asset metadata** while it's an asset ([library/assets.md](../../library/assets.md#kinds)).

**A widget doesn't have to be an asset to be used.** A widget made for one dashboard is placed there by New Widget, from a dashboard's Add menu and toolbar (under Others), or by dragging it from the Resource Manager. Marking it as an asset lists it under Assets there instead, and asks for the description and the rest that someone else needs to use it ([library/assets.md](../../library/assets.md#what-assets-are-for)).

## What it holds

- **Its interface** ([Its interface](interface-and-bindings.md#its-interface)): its parameters, set where it's placed, and its outputs and events, what it gives there.
- **Components:** a tree of design-system components. It's kept as a flat list in order, each component naming the container it's in (`parent`; none means the widget's own column). The engine keeps the tree sound (every parent there, nothing inside itself, ids unique), and leaves the component types to the editor's [descriptors](#component-descriptors). The components:
  - **Layout** (containers): Column and Row (wrapping), each with Align and [Justify](layout.md#justify-and-align); Grid (equal columns, fewer [on a phone](layout.md#a-grid-on-a-phone), and a [Row Height](layout.md#justify-and-align)); each of these with a Gap; Stack (layers: text over a picture); Card (with a title); Tabs (a component per tab, named by its Tabs property); Accordion, Form, Carousel and Masonry Grid ([Media and the other containers](components/containers.md#media-and-containers)); the [Spacer](layout.md#justify-and-align) and a [Divider](components/display.md#the-display-components).
  - **Display:** Text (its [type](components/text.md#text-and-headings), colour and alignment), Heading (a level, 1 to 6, in the theme's heading styles), Markdown (styled as Text is), Stat (a label, value, unit and trend), Badge, Progress (a percentage), Image, Icon (chosen with the icon picker, a size in pixels and a colour), and Table, List and the design system's others, by category ([The display components](components/display.md#the-display-components)). An **Image** ([pictures](components/pictures.md#pictures)) is an image resource, a path in the files folder or a web address, with Alt Text, a [Link](components/links.md#links), Opacity and Blur:
    - One from the web loads only when its *Show picture from …* is clicked, as Markdown's do. So a widget can't send what it shows to a server by a picture's address, unless Preferences allows it ([preferences/interface.md](../preferences/interface.md)).
    - It has a Fit; a Max Size in pixels for its longer side; and an Aspect Ratio: the design system's, a Custom Ratio such as `5:4`, or the picture's own.
    - With a Max Size its box is the picture; with none it fills the width.
  - **Controls:**
    - Button (a label, an icon from the icon picker, a style, a size and a colour), with the Icon Button, Button Group and Split Button ([The other controls](components/controls.md#the-other-controls)), and the Theme Switch, a published page's switch between its site's light and dark sides ([library/sites](../../library/sites/publishing-basics.md#light-and-dark)), and the Language Switcher, links to a published page's versions in its site's other languages ([library/sites](../../library/sites/languages.md#the-language-switcher)).
    - Text Field: its Kind is Text, Email or Web Address, the input's type, so a phone shows the right keyboard and the browser offers autofill; what's typed is [checked](components/controls.md#checking-whats-typed).
    - Text Area; Password (hidden as it's typed, with no Starts With, and [kept out of the record](running-and-rendering.md#running)); Code (a one-time code, a box per character); Phone (the whole number, `+15551234567`); Search.
    - Number Field, Counter, Slider, Range (a low and a high), Rating, Switch, Colour.
    - Checkboxes; Choice (radio buttons or segments, either one down or across); Select, Multi Select and Tags (options separated by commas, or a list; a list's value is a list).
    - Date (`YYYY-MM-DD`), Time (`HH:MM`) and Calendar Month ([Media and the other containers](components/containers.md#media-and-containers)).
    - The Image and File Fields ([File fields](components/controls.md#file-fields)), and the Stepper and Pagination.
  - **Colours:** a Text's, an Icon's and a button's colour (a Button's, an Icon Button's, a Button Group's) is either one of the theme's, named (Normal, Accent, Success…), so it follows the theme, or Custom, the user's own from the colour picker (`#rrggbb`). A Button's Normal is its style's own.
  - **Widget:** another widget shown inside this one, its parameters bound here ([A widget in a widget](interface-and-bindings.md#a-widget-in-a-widget)). **Repeat** (Layout › Arrange) shows another widget for each item of a list ([One for each item](interface-and-bindings.md#one-for-each-item)).
  - **Slot** (Layout › Arrange): in a web template, where a Page's own components or a post's Body go, by its Name ([Web templates](web-pages.md#web-templates)).
  - **Layout:** every component has a Layout section too ([Layout](layout.md)), and the widget has its own Background and Padding.
- **Data sources** and **actions** ([below](#data-sources)).

## Data sources

- **Data sources:** each runs either a saved workflow (`lib:<workflow>:<group>`), asset or not, with a binding for each Group Input it sets, or a [node](#a-node-as-a-data-source) (`node`, its type's id), with a binding for each of its inputs. Each has an **update mode**, as a workflow form's does ([automation/triggers.md](../../automation/triggers.md#kinds)):
  - **Only when asked** (the default, as a workflow runs only when asked): by Refresh, or by a control's action.
  - **When it's shown:** whenever the widget is shown.
  - **On a timer, while shown:** every so many seconds (at least 10).
- **Actions:** a component's event runs the data sources it names. The events are a button's **Press**, an Alert's **Action**, and every other control's **Change**. A source that only actions run is one set to Only when asked. Its outputs feed components as any source's do.

**Data sources always run fresh.** Only the node editor's runs use the result cache ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)), so a source that reads changing data needs nothing special.

**Background and interactive runs.** Runs a widget starts by itself are background runs, which wait for the user's own runs ([graph/execution/run-queue.md](../../graph/execution/run-queue.md#run-priority)). Runs from a Button or Refresh are interactive. As with forms, a source doesn't start another background run while its last one is still waiting or running, or when it ran a moment ago.

**A data source can only run its own workflow or node.** The editor sends the inputs its bindings give (control values live in the window). The engine runs what the widget names, with those of the inputs it takes. So nothing else can be run through a widget.

## A node as a data source

A data source can run **one node** rather than a workflow. A list of models then comes straight from List Models, without a workflow that holds only that node.

- **Choosing it:** the Data tab's **Runs a** chooses Workflow or Node. The node is chosen by name from those the engine serves, with a search.
- **Its inputs** are the node's own, each with a binding and the node's widget (a menu's options, suggestions, limits). **Its outputs** are the node's, which components bind to with Data Output, as they do to a workflow's.

**How it runs.** The engine wraps the node in a workflow of one node, with a Group Input socket for each of its inputs and a Group Output socket for each of its outputs (`operations/node_sources.py`). It runs through the same path as a workflow source: the same queue, results, errors, refreshes, timers, password hiding and log. An input that takes any number of links is left unlinked. A node with output lists gives its declared outputs.

**Only a node that changes nothing outside the run** can be one, since a source runs when shown and on timers:

- A node with side effects (Save Text, Web Request) is offered nowhere and refused. It belongs in a workflow, linked to its Group Output on purpose. So are a group's interface nodes and legacy nodes.
- A slow node runs as it would in a workflow: a background run waiting for the user's.
- A node that needs what only a run inside an agent has fails as it would in a workflow, with its message in the Data tab.

**Saved** as `node` beside an empty `workflow`: a source names one or the other, never both. The editor asks what an unsaved one takes through `GET /api/targets/node:<type>`.

**Kept safe:**

- **Imported**, one that runs by itself is set to run only when asked, as a workflow's is ([library/sharing/README.md](../../library/sharing/README.md)), since a node without side effects can still send what another source gives to a web address.
- **In a chat**, a widget an agent made runs a node source only when the user asks ([chat/widgets.md](../chat/widgets.md#what-a-widget-runs)).
- **On a published page** it runs only as the page is published, as any source does ([On a published page](web-pages.md#on-a-published-page)): the public server runs nothing.

## Component descriptors

The Layout Editor draws its Add menu and property panels from **component descriptors** (`components.ts`), as the node editor draws nodes from node descriptors ([architecture/overview.md](../../architecture/overview.md#the-engine-owns-node-types)). Each descriptor says:

- the component's properties, with socket types and defaults, and options for menus;
- its group and category in the Add menu;
- the value it holds when it's a control, and its `value` property, where that starts;
- the events it fires.

The components are the design system's own, so improving one improves every widget. The descriptors live with the editor, because the components do: this is the one registry the editor owns. A component type the editor doesn't know (made by a newer version of JIG) is drawn as a note.

The Widgets skill, which teaches agents to make widgets, lists the components from these descriptors, and the Layouts skill lists those a page is mostly made of. Both are made by `npm run widget-skill` ([ai/skills/features.md](../../ai/skills/features.md#the-widgets-skill)).

**Format versions.** A layout document carries its format's `version`:

- 2 since a Text's Bold became a [Weight](components/text.md#text-and-headings);
- 3 since a component's [Width and Height](layout.md) and its type;
- 4 since a widget's [outputs and events](interface-and-bindings.md#its-interface).
- 9 since Load File's and Save Text's File is empty by default: a [node source](#a-node-as-a-data-source) running one with nothing bound to File is bound to the old default, `notes.txt` or `output.txt` ([graph/model.md](../../graph/model.md#versions-and-migration), version 17).

An older one is brought up to date as it's read or made (Create Layout keeps the version it's given), as a workflow is ([graph/model.md](../../graph/model.md#versions-and-migration)). This is the one place the engine knows a component's properties.
