# Home

> Status: Implemented.

Home is the user's primary dashboard, shown in the first workspace tab. This page covers how the Home tab works, how to choose what it shows, and the default Home a new install opens on.

## The Home tab

- **Always first:** Home can't be moved, renamed or deleted, and other tabs can't be moved in front of it. Duplicate makes an ordinary workspace showing the same dashboard.
- **One fixed area:** Home's one Dashboard area fills it. It can't be split, joined, swapped, maximized or closed, and its editor type can't be changed: its header has no editor-type menu and its corners no action zones.
- **Its header starts hidden,** so Home is only the dashboard. The tab at the top (or right-click, [window/area-header.md](../window/area-header.md#header-options)) shows it again, and `E`, `T`, `N` and `Ctrl+R` work either way. Shown, it has only what applies on Home:
  - View (Edit Mode, Refresh All, the toolbar and sidebar, the header options), and Add in Edit mode;
  - the dashboard's name, read-only, after a house in the browser's place;
  - the Edit, Refresh All, toolbar and sidebar buttons.

  The Dashboard menu and the browser aren't there, since what Home shows is chosen elsewhere.
- **Opening other editors from Home** uses the pop-up window, whatever Preferences › Interface › Open Editors says, since Home's area can't be swapped ([window/editor-types.md](../window/editor-types.md#opening-editors)). Move to Area is off there. New Widget is the exception: it opens the new widget in a workspace with a Layout Editor (Layouts), where there's room to build it.
- **Choosing what it shows:** **Set as Home** (in another Dashboard editor's Dashboard menu or sidebar, or the Resource Manager's right-click menu and sidebar), **Home Shows** in Home's own sidebar (its Dashboard tab), and Preferences › Interface › **Home**. None makes Home list the dashboards to choose from. The choice is saved with the layout, as Home's area state. Showing a dashboard from elsewhere (the Resource Manager's Open) never changes Home: it uses another Dashboard area, or the pop-up.
- **With nothing chosen,** Home lists the dashboards to choose from, with New Dashboard. The first dashboard made there is called Home.
- **Deleting the dashboard Home shows** asks first, wherever it's deleted from (the Dashboard menu, the Resource Manager), since Home then has nothing to show; deleted from the Resource Manager, alone or among several, its own question is the question, asked once. Undo brings it back, as for any dashboard, one step with the rest.
- **Elsewhere:** the same dashboard can be shown in any area of any other workspace too, where areas split and swap as usual. Home is fixed only as the Home tab.
- **The user's to change:** everything inside Home (the widgets, their layout, the background).
- **On a phone,** Home is the first tab ([window/phone.md](../window/phone.md)). It shows the dashboard Home shows, view-only as every dashboard is there, with its header shown for the sidebar and Refresh All. With nothing chosen, it says to choose it in Preferences › Interface › Home.

A layout saved before Home existed gets Home added in front when it's loaded.

## The default Home

A new install opens on Home, showing the default **Home** dashboard (`defaults/dashboards/home.json`, a default like the shipped workflows, [library/sharing/defaults.md](../../library/sharing/defaults.md)). Three columns side by side, each the grid's full height:

- **Welcome**, a widget (`defaults/layouts/welcome.json`) about JIG and where to start: Help › Docs and its *Getting started* walk-throughs, Help › Docs for This Editor, the chat and the Inbox beside it, and where **+** keeps the workspaces that ship closed. It also says how to make Home one's own: `E` for Edit mode, remove this note with `X` (`Ctrl+Z` brings it back), drag something in from the toolbar, move and resize, then `E` again; and that on a phone Home is view-only. It's one Markdown component, so it reads whole at a phone's width.
- **Chat**, an area widget with the Chat editor on a new chat with the Assistant, its list hidden. Until a chat model is chosen it says so, and offers one that can use tools ([chat/chat-editor.md](../chat/chat-editor.md#no-model-yet)).
- **Tasks**, an area widget with the Tasks editor showing the Inbox's open tasks, without its header.

The engine writes Home into a new install's layout, first and active, showing `dashboard:home` (`sharing.HOME_DASHBOARD`). An install from before it was shipped sees Home and Welcome as new in Restore Defaults, and Home keeps showing what it showed. Using an area widget saves its editor's state into the dashboard. That doesn't make the default *changed*: only which editor each area widget shows counts (`sharing.compared`).
