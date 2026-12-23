# Dashboard

> Status: Implemented: dashboards, workflow forms, widgets built in the Layout Editor ([layout-editor/README.md](../layout-editor/README.md)), area widgets, backgrounds, Home and the default Home dashboard, and dashboard apps, with editors that show content fed by wires and logic in the wiring.

A dashboard is a grid of things to use: forms that run workflows, widgets made in the Layout Editor, and whole editors, each in its own cells over a background. Every editor can sit on a dashboard this way, with nothing built for it.

Blender has nothing like it, so dashboards follow **Home Assistant's dashboards**: cards on a grid, arranged in an edit mode, each set up where it sits ([window/editor-types.md](../window/editor-types.md)).

The first workspace tab, Home, shows a dashboard of the user's choice. A dashboard can also fill a screen on a wall, and its widgets can be wired together into an app.

## Its pages

- [Dashboards](dashboards.md): what a dashboard holds, the editor's header, grid, Edit mode, toolbar and sidebar, the toast and outline when runs started by hand end, the background, and its nodes.
- [Forms, widgets and editors](placements.md): what can be placed: workflow forms, widgets, and area widgets that hold an editor, nested dashboards too.
- [Home](home.md): the first workspace tab, which shows one dashboard, and the default Home a new install opens on.
- [A wall display](wall-display.md): one dashboard on a page of its own for a shared screen, view-only, with every step easy to take back.
- [Dashboard apps](apps.md): widgets wired together into an app, what each placement offers, the author's state, a dashboard's parameters, and sharing an app.
- [Wires and logic](wiring.md): how wires are kept and carried, editing them in the Widget tab and the Wiring view, and the logic nodes.
- The departures from Blender and from Home Assistant, and the open questions, are below.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| A fixed first workspace | Every workspace can be changed and deleted | Home is always first and its one area can't be split or changed | A dependable place to land, built by the user from their own widgets |
| Home's header | Headers are shown unless the user hides them | Hidden until the user shows it | Home is for looking at; the default Home's Welcome note says where its settings are |
| Areas inside a dashboard | Areas only tile a window | An area widget holds an area, with any editor, on a dashboard; dashboards nest, drawn three deep, then as outlines | Every editor becomes a widget without one being built for it |
| Wires between placements | Node trees are evaluated by pulling from their output | A dashboard's [wires](wiring.md#wires) push: a press, a change or a run finishing sends values and runs what they name, through Compare, Boolean Math and Switch where the wiring [decides](wiring.md#logic-in-the-wiring) | A dashboard reacts to what happens; workflows keep pulling, and logic beyond the basic stays in them |

## Departures from Home Assistant

| Behaviour | Home Assistant | JIG | Why |
|---|---|---|---|
| What a card shows | Entities: devices and their states | A workflow form, a widget, or an area with any editor in it | Everything shown comes from workflow runs, and every editor can be placed without a card being built for it |

## Open questions

- **A nested dashboard's own session:** each place a dashboard is shown would keep its own values, results and runs, as each group instance has its own. Then a dashboard with parameters could be shown twice with different values. Today they share one ([A dashboard's parameters](apps.md#a-dashboards-parameters)).
- **Results across a reload** (review Q28): a form's last results last only for the session by default. An option to keep them is wanted.
