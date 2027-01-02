# Resource Manager

> Status: **Implemented** (`src/lib/editors/assets/`). Everything made in JIG, asset or not: workflows, behaviours, agents, skills, prompts, dashboards, layouts, saved workspaces, themes, fonts and images ([graph/images/image-values.md](../graph/images/image-values.md#images-as-resources)). It grew from Blender's Asset Browser, which showed only assets; the library and catalogues it works on are described in [library/assets.md](../library/assets.md). Its editor type id is still `assets`, so saved layouts keep working.

## Header

**On the left:**

- **New:** New Workflow, New Behaviour, New Agent, New Skill, New Prompt, New Dashboard, New Widget, New Layout, New Document Template, New Web Template, New Page, New Theme, Import Image…, Add Font…, and New Catalogue. Each is made in the catalogue shown, the kinds as File › Add makes them ([window/commands.md](window/commands.md#top-bar-menus)), and selected; a new theme opens in the Theme Editor too, since it's JIG Default's look until it's changed there. Then New Collection, made inside the collection shown or in the window's project.
- **Resource:** the selected resource's right-click menu ([below](#resources)).
- **View:** List or Thumbnails, Sort By, Columns, catalogues, sidebar, refresh, and the area options.

**In the middle**, first, the **asset library** shown, Blender's library menu: **This Install** (the default), **All Libraries**, or one library, Essentials or one set in Preferences ([library/assets.md](../library/assets.md#asset-libraries)). A library's assets are read only:

- their name, catalogue and metadata can't be changed;
- their right-click and the sidebar offer **Append**, which copies one into this install with what it uses;
- a workflow or prompt is linked by dragging it onto a node editor.

**Then the [search and filter](window/area-header.md#search-and-filter).** Search goes by name, description, tags, author, and what it is or where. The filters are:

- **All / Assets / Unmarked**, to show resources by whether they're offered for reuse (Unmarked: not marked as assets);
- **Unused Only**, what nothing uses ([below](#users)), as Blender's Outliner shows Orphan Data;
- **some kinds**, a check per kind (Workflows, Behaviours, Agents, Skills, Prompts, Dashboards, Layouts, Workspaces, Themes, Fonts, Images), as Blender's File Browser filters by file type. So workflows and behaviours, or agents, prompts and skills, show together.

How the kinds work:

- **They combine with the tree's choice**: Workflows' tree with only Behaviours checked shows nothing. The trees' counts follow them.
- **The funnel's label** says which kinds show: their names while there are one or two, else how many.
- **A narrowed filter stays narrow.** The area keeps the kinds it shows (`kinds_shown`, nothing while that's every kind), so a kind added to JIG later is left out until it's ticked. Showing a resource from elsewhere, as the command palette does a font, ticks its kind.
- **Filters saved up to 0.8.0** kept the kinds they hid, and are read once, as the area is (`assets/kind-filter.ts`): such a filter shows every kind but those it hid. But the filter the Workflows workspace shipped with, exactly, shows Workflows and Behaviours alone, as it was meant to.
- **All Kinds**, above them, turns every kind back on when any is off, and every kind off when none is, to turn on only the one or two wanted. With every kind off, the empty list says so and offers Reset Filters.
- **With the filters in the header**, the checks are a toggle per kind, an icon each, after one for All Kinds.

**On the right:** while thumbnails show, a slider for their size (a button that opens it while the header is too narrow); then List and Thumbnails as icon buttons, refresh, and the panel toggles.

## Catalogues (T)

The panel on the left has, from the top:

- **New**: the header's New menu as buttons, an icon each, centred in the panel: Workflow, Behaviour; Agent, Skill, Prompt, Dashboard, Widget; then Catalogue and Collection. Its gaps are where the menu has separators. Each makes one in the catalogue shown, a new catalogue inside it.
- **Collections**, [below](#collections).
- **All**: every resource, with the whole catalogue tree under it and Unassigned.
- **Each kind**: Workflows, Behaviours, Agents, Skills, Prompts, Dashboards, Layouts, Workspaces, Themes, Fonts and Images, each with the catalogues that hold that kind (and their parents) and Unassigned. A kind's row folds its catalogues away; the panel remembers which are open.

Choosing a row shows that kind (or every kind) in that catalogue and the catalogues inside it. Catalogues are shared by every kind ([library/assets.md](../library/assets.md#catalogues)), so a catalogue made, renamed or deleted in one tree changes in all of them. The Agents, Prompts and Skills editors show the same catalogues as folders in their lists ([library/assets.md](../library/assets.md#folders)).

- **New catalogues** come from the New Catalogue button at the top (inside the catalogue shown) or a catalogue's right-click menu. Catalogue changes are engine operations, the same ones the catalogue nodes use ([architecture/operations/README.md](../architecture/operations/README.md)), and changes made elsewhere show at once.
- **Double-click or F2** renames; Delete deletes.
- **Dragging a catalogue** onto another moves it inside (onto a tree's top row, to the top).
- **Dragging a resource** onto a catalogue files it there, asset or not.

## Collections

Above the catalogues are the window's project's collections, as Blender's Outliner shows a scene's ([library/projects.md](../library/projects.md#collections), `CollectionTree.svelte`).

- **In a project:** the project's name at the top, its collections nested under it.
- **Outside a project:** *Collections*, with every project's collections under a row for the project, then those in none, as the Outliner's Blender File view shows every collection.
- **A collection linked into two places** shows in both, with a link mark. Each shows how many things it holds.

What you can do with them:

- **Clicking a collection** shows what's in it, resources and then its **files** (`CollectionFiles.svelte`). It also makes it the window's **active collection**, named in bold with its icon coloured, as Blender's active collection is highlighted: what's made in the window then joins it. Outside a project, only a collection in no project can be active, as what's made there joins no project. Clicking the top row, or a catalogue, shows the catalogues again; the top row makes none active.
- **Folders:** the collections inside the one shown are listed first, as folders. Outside a project, with no catalogue, kind or search chosen, the projects are too (`CollectionFolders.svelte`). Double-click or Enter shows what's in one, a project's as a collection's.
- **Its files** follow the List or Thumbnails above them: a row each with its path, or a tile each at the thumbnail size. A tile has its picture as the File Browser's Thumbnails draw it (an image, a PDF's first page or a video's frame, [file-browser/previews.md](file-browser/previews.md#videos)), else its icon.
  - **A file in one** opens as the File Browser would on double-click: a folder in a File Browser, a picture in an Image Viewer, a video or sound in a Media Player, a text file in a Text Editor. One JIG can't show is selected in its folder there.
  - It's dragged as the File Browser's are: onto a [Video Sequencer](sequencer.md) as a strip, or onto a node editor as a node that loads it.
  - Its right-click has Open, Show in File Browser and Remove from Collection. One moved outside JIG is struck through.
- **Adding and removing:** drag resources onto a collection, or onto the top row for the project. Or right-click resources here, files in the File Browser, or agents, skills, prompts, chats, tasks, task lists and automations in their lists, and use **Add to**. It lists the window's project and its collections; outside one, every project with its collections under it, then the collections in none. **Remove from Collection** and **Remove from Project** are there too while the resource is in them; nothing is deleted. Each is an undo step.
- **The collections themselves:**
  - New Collection is in the New menu and its buttons. It's made inside the collection shown (or at the top), and shown, active.
  - The right-click has New Collection Inside; Rename (or F2 or double-click); **Link to Project** (into another project as well, with what's in it); **Unlink** (out of the place it's shown under, when it's in another); and Delete (the Delete key too), which deletes the collections only it held and unlinks the others.
  - Dragging one onto another moves it inside; onto the top row, to the top. With Ctrl it's linked there as well, as Ctrl-dragging links in the Outliner.

## Resources

In a project, only the project's resources are listed, unless **All Projects** is on in the filters ([library/projects.md](../library/projects.md#being-in-a-project)).

The resources fill the middle, as **Thumbnails** (the default) or a **List**, Blender's File Browser's two displays:

- **Thumbnails:** tiles with an asset's preview ([library/assets.md](../library/assets.md#previews)) or an icon for the kind (a workflow, a behaviour, a group, an agent's own icon, a skill, a prompt), the name, and a line under it (an agent's model, the workflow a group is in, a prompt's variables). They're 16, 32, 64 (the default), 128 or 256 pixels wide, set by the header's slider and kept in the area. At 32 or less each is a row, its icon beside its name and its marks after it, as the File Browser's are ([file-browser/departures.md](file-browser/departures.md#departures-from-blender)).
- **List:** a row each, with columns for its **Type** (that line), **Catalogue**, **Users** ([below](#users)) and when it was last **Modified**. As the File Browser's do ([file-browser/README.md](file-browser/README.md)):
  - a heading sorts by its column, and again the other way;
  - a heading's right-click, or View › Columns, chooses which show (the name always);
  - a column's left edge sets its width; a double-click, or Columns › Fit Column Widths, fits what it holds. Widths are kept in the area.

**Sorting** is by **Name**, **Type** (in the catalogue panel's order of kinds), **Catalogue**, **Users** or **Date Modified**, reversed or not, ties by name: View › Sort By, or a list heading. There's no date made, as in Blender: files don't keep one on every system. Display, Thumbnail Size, Sort By and Reverse are [view options](window/toolbar-and-sidebar.md#view-options). Assets have a bookmark mark; a dot marks a workflow that's open with unsaved changes.

- **Double-click (or Enter) opens it:**
  - a workflow in this workspace's node editor;
  - an agent in its Agents editors ([agents.md](agents.md)), a skill in its Skills editors ([skills.md](skills.md)), a prompt in its Prompts editors ([prompts.md](prompts.md));
  - a dashboard in this workspace's Dashboard editor (never Home's, [dashboard/home.md](dashboard/home.md)), a widget in its Layout Editor ([layout-editor/README.md](layout-editor/README.md));
  - a saved workspace added as a tab ([window/workspaces.md](window/workspaces.md#saved-workspaces));
  - a theme in its Theme Editor ([theme-editor.md](theme-editor.md)).

  New makes dashboards, layouts and themes too.
- **Dragging:**
  - a workflow asset or a prompt onto a node editor adds it there (a workflow asset linked from its workflow);
  - an agent onto a node editor adds a Send to Agent node with it picked;
  - an image onto a node editor adds a Load Image with it;
  - any saved workflow onto a dashboard places it as a workflow form, and any widget onto a dashboard places it.
- **Right-click** has:
  - Open; Chat with It (agents); Open SKILL.md (skills, in a Text Editor);
  - Open in Text Editor and Export… (prompts, [library/sharing/exporting.md](../library/sharing/exporting.md#a-single-prompt));
  - Set as Home (dashboards, [dashboard/home.md](dashboard/home.md); also in the sidebar);
  - Duplicate Theme (themes, in Open's place, a built-in one's only way to be changed, [library/themes.md](../library/themes.md#themes-as-assets); also in the sidebar);
  - Move to Catalogue, Mark as Asset or Clear Asset;
  - Share… (an asset: the Share Assets dialog with it chosen, [library/sharing/exporting.md](../library/sharing/exporting.md#backups-and-shared-packages));
  - and Delete (any kind but a group inside a workflow, asking first: [below](#deleting)).
- **Pictures:** an agent's picture and an image show on their tiles, from a small copy. Double-clicking an image shows it full size; its right-click, the Resource menu and the sidebar offer Copy Reference and Save As… too, as a Preview's does.
- **Fonts** are added with New › Add Font… or dropped here ([library/fonts.md](../library/fonts.md#in-the-resource-manager)).
- **Images** are imported with New › Import Image… (a file, in the file dialog), or by dropping pictures from this computer on the resources, into the catalogue shown. Files that aren't pictures are left out, saying so; pictures are cleaned up and made WebP ([graph/images/image-values.md](../graph/images/image-values.md#images-as-resources)). An image is never an asset: a workflow naming it is its user, and what picks one elsewhere keeps its own copy. Its sidebar has its Description in place of the Asset section.
- **Several** are selected as the File Browser selects them: Ctrl+click, Shift+click, A and Alt+A, and a box dragged from empty space ([window/area-header.md](window/area-header.md#selecting-many)).
  - The arrow keys move the selection, as in Blender's File Browser: Left and Right a tile and Up and Down a row of thumbnails, or Up and Down a row of the List.
  - Their right-click and the Resource menu then offer Move to Catalogue, Mark as Asset and Clear Asset, Share… (the assets among them), and Delete, each on those it can, as one undo step.
  - Dragging one onto a catalogue files them all; X or Delete deletes them, asking once.

**What's listed:** every saved and open workflow (unsaved changes included), groups inside workflows that are assets, and every agent, skill, prompt, dashboard, layout, saved workspace, theme (the built-in ones first among them, read only), font and image.

## Users

As Blender counts a data-block's users, a resource's users are what uses it: every saved document that names it besides its own. That's:

- a workflow that links it (a workflow asset, or a prompt);
- an agent (its behaviour, prompt, tools and skills);
- a dashboard placing it, or a widget whose data sources or actions run it;
- a skill whose tools are it;
- an automation's or a task's target;
- a workflow naming an image in an Image socket or constant, or a layout naming one ([layout-editor/components/pictures.md](layout-editor/components/pictures.md#pictures)).

Not counted: a group used inside its own workflow, chats (an agent's history, not something built on it), and the window's layout. Users are counted from what's saved, so an open workflow's unsaved links count once it's saved. The engine finds them (`Operations.resource_users`). While a Resource Manager shows them, they're read again whenever something that can name one changes.

## Deleting

Delete is in a resource's right-click, the Resource menu and the sidebar, for every kind, and asks first.

- **A workflow or a behaviour** is deleted after a question listing what uses it. What links it shows the link as missing until it's back, as Blender leaves a deleted library's links.
- **A workflow open in node editors** is closed in all of them, which show none, and unsaved changes go with it. One that was never saved is only closed. The Node menu's Delete Workflow… does the same for the workflow shown ([node-editor/header-and-sidebar.md](node-editor/header-and-sidebar.md#header)).
- **A locked workflow** is unlocked first.
- **A group inside a workflow that's an asset** has no Delete here. Removing a group is the node editor's job, and Clear Asset takes it off the list.
- **Every other kind's question** is its own, saying what goes with it and whether undo brings it back (`assets/delete-asked.ts`): a font's names the themes whose font families name it, which fall back to their next font, and a theme's says when the window is drawn in it, which goes back to JIG Default.

Deleting is an undo step for every kind but skills and prompts, whose files go. An image's picture waits in the cache for undo. Undo saves a workflow again, though it stays closed. Several are deleted after one question, which says how many are used; undo brings back all of them that it can.

## Sidebar (N)

With several selected, it shows how many. With one, it shows the selected resource's:

- **Name**, what it is, and **Open**.
- **Catalogue**, for any resource. A group inside a workflow is filed only as an asset.
- **Asset**: Mark as Asset, with what being an asset does for that kind; or the asset's metadata (description, tags, author, licence, copyright) and Clear Asset. A skill, a prompt, a theme or a font is always an asset.
- **Its interface:** a workflow asset's inputs and outputs with their descriptions, which a model reads when it's used as a tool ([ai/tools/workflows-as-tools.md](../ai/tools/workflows-as-tools.md)). A prompt's variables (inputs) and its Text (output), and a problem with its template. A skill's tools.
- Its **Users**, each by name and kind, or that nothing saved uses it.
- When it last changed, and Delete.

Settings inside a resource aren't here: an agent's model and prompt are edited where the agent opens, a skill's instructions in the Skills editor, a prompt's template in the Prompts editor. A resource in a locked workflow can't be changed; the sidebar says so, with Unlock ([graph/model.md](../graph/model.md#locked-workflows)).

Every change is an undo step ([window/saving-and-undo.md](window/saving-and-undo.md#undo)). A workflow's name and catalogue are written to the saved workflow at once, even while it's open with unsaved changes, and an open one takes them in without them becoming unsaved changes of its own ([Saving](window/saving-and-undo.md#saving)). Other changes to an open workflow, its asset's metadata and the groups inside it, are its own edits, saved with it.

## Nodes

List Resources (by kind, assets only or not; each with when it changed and its users), Move to Catalogue, and Import, Update and Delete Image ([graph/images/image-values.md](../graph/images/image-values.md#images-as-resources)). Beside them are the asset and catalogue nodes ([library/assets.md](../library/assets.md)) and the agent and skill nodes ([ai/agents/chats.md](../ai/agents/chats.md#nodes), [ai/skills/how-skills-work.md](../ai/skills/how-skills-work.md#nodes)).

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Where the browser is | A mode of the File Browser | Its own editor type | JIG's File Browser is for the user's files; resources are kept by the engine |
| Renaming or filing what's open | Changes the open file, saved with it | Written to the saved workflow at once; an open one takes it as saved, its own edits still unsaved | A workflow is a document of its own in a library, not part of one file: the library's change shouldn't wait on the editor's save |
| What it lists | Assets only | Everything made in JIG, with a filter for assets | One place to find and organize everything, whether or not it's offered for reuse |
| Catalogues | Hold assets only | Hold any resource; assets keep theirs in their metadata | Organizing doesn't have to mean offering for reuse ([library/assets.md](../library/assets.md#catalogues)) |
| Catalogue list | One tree | A tree for All and one per kind | Kinds are used in different places, so they're browsed apart |
| The list's columns | The File Browser's, at widths of their own | Chosen at a heading and widened at their edges, as JIG's File Browser's are | A long catalogue path or type is widened to read |
| Images | Not in the Asset Browser: data-blocks in the .blend file, listed in the Outliner | A kind of resource, never an asset, its users the workflows naming it; double-clicking one shows it full size | What picks a picture for an agent or a dashboard copies it, so deleting one breaks only workflows that name it ([graph/images/image-values.md](../graph/images/image-values.md#images-as-resources)) |
| The library shown | All, at first | This Install, at first | It's where this install's things are changed; Essentials would show every default twice ([library/assets.md](../library/assets.md#departures-from-blender)) |
| Users | The Outliner's Blender File view and Orphan Data | A column, a sort and an Unused Only filter in the browser itself | The Resource Manager is where everything made is listed, so what uses it is shown there too |

## Planned

- Showing whether a workflow asset is ready to be a tool (a description, and descriptions on its inputs).
- Export (not shared) from the right-click menu, for one thing and what it uses ([library/sharing/README.md](../library/sharing/README.md)).
