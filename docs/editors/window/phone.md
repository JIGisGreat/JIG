# On a phone

> Status: Implemented.

A window 480px wide or narrower (the design system's `--breakpoint-sm`) is a phone's. It's chosen by the width alone: any phone held upright is one, while a desktop window narrowed to half a screen keeps its areas. Turning a phone on its side, or widening a window, brings the desktop layout back.

Blender has no phone layout, so the window follows a phone's own apps here (iOS's tab bar, Material's navigation bar). Its departures from them are in [Departures from phone apps](departures.md#departures-from-phone-apps).

## How it's laid out

- **One editor at a time,** under a **tab bar** of Home, Chat, Tasks, Automations and Preferences, in place of the top bar, the workspaces and the status bar. Pressing the tab shown again goes back to where it started. Home is Home's dashboard ([dashboard/home.md](../dashboard/home.md)). Every dashboard on a phone is view-only: you can use it, and its forms and widgets run, but you edit it on a desktop.
- **Lists open into details,** as a phone's own apps do, each with Back:
  - Chat starts on the Chats list, and a chat tapped opens in its place ([chat/chats-list.md](../chat/chats-list.md#on-a-phone));
  - a task tapped in Tasks opens as a Task editor ([tasks.md](../tasks.md#on-a-phone));
  - an automation opens into its page, and New Automation is a form ([automations.md](../automations.md#on-a-phone));
  - Preferences' categories open into their pages ([preferences/layout.md](../preferences/layout.md#on-a-phone)).
- **Opening an editor** goes to its own tab and turns that into it, with Back, rather than swapping an area or popping one up ([Opening editors](editor-types.md#opening-editors)). A reply's Go to Chat, or a chat in the tray, shows the Chat tab; a task, the Tasks tab; whichever tab was shown. An editor without a tab of its own turns the tab shown into it. One a phone doesn't show (a workflow's graph opened from a chat) says it needs a desktop, with Back.
- **The header** has Back as its arrow alone, and the menus as one button, with **Undo** and **Redo** after them, named by their steps as the Edit menu's are, since there's no top bar. Saved is its tick. Each editor leaves out of its header what its menus have, so it never scrolls sideways.
- **The toolbar and sidebar** slide in from their edges over the whole screen above the tab bar, one at a time: opening one closes the other. They're opened from the editor's header.
  - Each has a header with Close, and a swipe towards its edge closes it too. A swipe that starts on something scrolling sideways that can still go that way, such as a wide table, scrolls it instead, as a phone's own sheets do.
  - One an editor can't close that way stays docked instead.
  - An [area widget](../dashboard/placements.md#area-widgets)'s regions stay docked in its widget, as on a desktop (`dockRegions`), so only the tab's own editor slides any in.
  - The file dialog is the same on a phone, with its Places and sidebar starting closed ([file-browser/file-dialog.md](../file-browser/file-dialog.md#on-a-phone)).
- **Controls big enough to tap:** headers, buttons and compact fields grow, and menus and pickers too. Text typed in is at least 16px, so iOS doesn't zoom into the field.
- **Menus** open a submenu in their own place, with a Back row naming it, rather than beside them. They leave out an item's keys, which a phone has none for, while other hints stay (`PopupMenu`, an item's `keys` rather than its `hint`).
- **What Play Media plays** shows in a bar above the tab bar, since there's no status bar: *Playing “brief.wav”*, with its square for Stop, and a tap anywhere on it stops it ([status-bar.md](status-bar.md#playing-media)). It goes when it ends, and hides with the tab bar while the keyboard is up.
- **The on-screen keyboard** never covers what's typed. The window is the part of the screen the keyboard leaves (`phone/keyboard.ts`: the visual viewport, which is all iOS shrinks, and `interactive-widget` for Android's Chrome), and the tab bar hides while the keyboard is up.

## What it changes, and what it doesn't

- **What's on screen** is the tab shown, for whatever asks. A reply or an agent's question in the chat shown isn't toasted, and the tray dismisses what the tab shows (`areasOnScreen`). Go to Chat and Show Workflow, from a toast or System Notifications, show it in a tab without switching the desktop's workspace.
- **The desktop's layout is never changed by a phone.** Each tab is an area of its own in no workspace (`apart`, `src/lib/app/phone/`), kept in that browser and never in `config/layout.json`. What a tab does to the user's data (a task ticked, Preferences changed) is the same as anywhere.
- **Nor does a phone change a dashboard.** An area widget's editor there is the phone's own copy, made from what's saved and never saved back, and view-only reads Edit mode as off without writing it.
- **A tab not shown** keeps what it holds, as a workspace in the back does: a temporary chat stays while a tab holds it.

## Adding it to the home screen

A **web app manifest** (`static/manifest.webmanifest`) lets a phone add JIG to its home screen, where it opens standalone, without the browser's bar.

- Android takes its icon from the manifest's SVG.
- iOS takes only a PNG, so `static/apple-touch-icon.png` is linked from `src/app.html` for it: 180 by 180, made once from `jig-icon.svg` on the light background, as iOS fills what's clear with black.
- There's no service worker yet, which Android needs for notifications.
