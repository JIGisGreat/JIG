# A workflow on a dashboard

> Status: Implemented.

This walk-through builds a small workflow in the Node Editor, runs it, saves it, and puts it on Home, the dashboard in JIG's first tab, as a form with a field and a Run button. The workflow, *Folder at a Glance*, says how many things are in a folder and lists their names. It needs no model, and takes about ten minutes.

You need JIG installed and signed in ([Getting started](README.md#before-you-start)). A few files in the files folder make the result more interesting ([Some files to work with](chat-with-files.md#some-files-to-work-with)).

## Words used here

- A **node** is one step: it takes values through its **input sockets** on the left and gives results through its **output sockets** on the right. Every input has a field you can type in until a link feeds it ([graph/model.md](../graph/model.md)).
- A **link** joins an output to an input, carrying the value along.
- A workflow's **Input** node holds its parameters, the values it's given when it runs, and its **Output** node its results. Only what feeds the Output runs ([graph/execution/running.md](../graph/execution/running.md#group-output-semantics)).

## Build it

1. **Open the Workflows workspace:** click **Workflows** in the workspace tabs. It has the Resource Manager on the left, a Node Editor beside it and Info below, where runs' results are listed ([editors/info.md](../editors/info.md)).
2. **Make a workflow:** in the Node Editor's header, open the workflow browser (the button left of the name) and choose **New Workflow** under Create. An empty graph opens with an **Input** and an **Output** node ([header](../editors/node-editor/header-and-sidebar.md#header)).
3. **Name it:** click the name in the header (*Untitled* at first), type *Folder at a Glance* and press **Enter**.
4. **Add a node:** with the pointer over the canvas, press **Shift+A**. The Add menu opens there. Type *load folder*, and press **Enter** to place **Load Folder** at the pointer ([The Add menu](../editors/node-editor/editing.md#the-add-menu)). You'll find it without searching under **Documents › File** too.
5. **Make its folder a parameter:** the Input node has an empty socket at its end. Drag a link from that empty socket to Load Folder's **Folder** input socket. The Input node gains a **Folder** socket, linked to Load Folder: it's now the workflow's parameter ([graph/model.md](../graph/model.md#special-nodes)).
6. **Make its results the workflow's:** drag from Load Folder's **Count** output to the Output node's empty socket, then from its **Names** output to the new empty socket below it. The workflow now has two results, *Count* and *Names*.
7. **Arrange it:** drag a node by its header to move it. **Home** frames the whole graph. **Ctrl+Z** undoes any step ([Keymap](../editors/node-editor/keymap.md)).

Load Folder's other inputs keep their fields on the node: **Show** (All, Files or Folders), **Types** to keep only some kinds of file, and **Recursive** to count what's in the folders inside it too ([File nodes](../editors/file-browser/nodes.md#the-nodes)). Its **Folder**, now a parameter, is empty, which means the files folder itself.

## Run it and save it

1. **Run it:** press **Run** at the right of the header, or **Ctrl+Enter**. The run's results show in Info, below: the count and the list of names. A run that fails says why there, and marks the node that failed ([graph/execution/running.md](../graph/execution/running.md)).
2. **Save it:** **Ctrl+S**, or **Save** beside the name. Until it's saved, a dot at the end of the name says there are changes. A dashboard places only saved workflows ([saving](../editors/window/saving-and-undo.md#saving)).

To see a value inside a workflow as you build, without running it all, **Ctrl+Shift+click** a node: its first output goes to a Viewer, and only what that needs runs ([Run to Here](../graph/execution/running.md#run-to-here)).

## Put it on Home

**Home** is the first workspace tab, showing a dashboard of your own: at first the one named Home, with a welcome note, a chat and your tasks ([editors/dashboard/home.md](../editors/dashboard/home.md)). Its header starts hidden, so it's only the dashboard; the keys work all the same.

1. **Go to Home:** click **Home**, the first tab.
2. **Edit it:** with the pointer over the dashboard, press **E**. Edit mode shows the grid's columns ([Edit mode](../editors/dashboard/dashboards.md#layout)).
3. **Place the workflow:** press **Shift+A** over the dashboard. Choose **Workflows**, then under **Others**, **Folder at a Glance**. It takes the first free spot, four columns by three rows; the dashboard scrolls to it and outlines it a moment, since that spot may be further down. Workflows marked as assets are under **Assets** instead, and widgets are under **Widgets** the same way.
4. **Move and size it:** drag its header to move it, and its corner to resize it. What it lands on moves down out of its way.
5. **Leave Edit mode:** press **E** again, or **Esc**.

Each change to a dashboard is saved as you make it, and **Ctrl+Z** undoes it.

## Use it

The workflow is now a **form** on Home: a **Folder** field, its parameter, and **Run** in its header ([Workflow forms](../editors/dashboard/placements.md#workflow-forms)).

1. **Type a folder** in **Folder**, such as *Chat Attachments*, or leave it empty for the files folder.
2. **Press Run.** While it runs, the form says *Running…*. Then it shows the results, Count and Names, a toast says it finished, and the form's outline flashes the success colour for a moment ([Runs by hand](../editors/dashboard/dashboards.md#runs-by-hand)).

What you type in the field is kept with the form. **Ctrl+R** over the dashboard runs every form on it again.

**Running by itself.** In Edit mode, select the form and open the sidebar (**N**): its **Widget** tab sets its title, whether its header shows, whether its inputs show, and **Runs**: **When Run is pressed**, **When it's shown**, or **On a timer, while shown**, every so many seconds.

## Changing it later

Right-click the form and choose **Open in Node Editor**. Change the workflow, save it, and the form follows: a new parameter is a new field, and a new result shows with the others. Every place that uses the workflow (a dashboard, an automation, an agent) uses the saved one.

## Next

- [Something run every night](run-nightly.md) runs a workflow on a schedule, with nobody pressing Run.
- [Dashboards](../editors/dashboard/dashboards.md) covers the rest: new dashboards, backgrounds, widgets made in the Layout Editor, whole editors placed on a dashboard, and wires between placements.
- An agent can use this workflow as a tool: in the Agents editor, its **Tools › Add Workflow** ([Workflows as tools](../ai/tools/workflows-as-tools.md)).
