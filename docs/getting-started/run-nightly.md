# Something run every night

> Status: Implemented.

This walk-through makes a workflow that zips a folder into a backup, then an **automation** that runs it every night at two, with nobody pressing Run. It needs no model, and takes about ten minutes. It uses what [A workflow on a dashboard](workflow-on-a-dashboard.md) showed: adding nodes with **Shift+A**, linking to the Output node, and saving.

You need JIG installed and signed in ([Getting started](README.md#before-you-start)). JIG has to be running at two for the job to run then: in Docker it starts again by itself with the machine; without Docker, it runs while its terminal is open ([Installing JIG](../../install/README.md)).

## A folder to back up

1. **Open the Files workspace** from the tabs along the top. The File Browser shows the files folder ([editors/file-browser/browsing.md](../editors/file-browser/browsing.md)).
2. **Make a folder:** right-click empty space in the list and choose **New Folder**, or press **I**. Name it *Notes* and press **Enter**.
3. **Put something in it:** drop a few files from your computer onto it, or open it and make a text file in the Text Editor beside it.

## The workflow

1. **Open the Workflows workspace,** and in the Node Editor's workflow browser choose **New Workflow**. Name it *Back Up Notes* in the header.
2. **Add Compress:** **Shift+A** over the canvas, type *compress*, **Enter**. It's under **Documents › Archive** too ([Archives and encryption](../editors/file-browser/nodes.md#archives-and-encryption)).
3. **Set it up**, in the fields on the node:
   - **Path:** *Notes*, the folder to compress. A path that isn't whole is taken from the files folder.
   - **Format:** Zip (.zip).
   - **To Folder:** *Backups*, where the archive goes. It's made if it isn't there.
   - **If Exists:** **Number**, so each night's archive is kept beside the last: `Notes.zip`, then `Notes.001.zip`, `Notes.002.zip` and on. Overwrite would keep only the newest, and Error, the default, would stop on the second night.
4. **Link its result:** drag a link from Compress's **Path** output to the Output node's empty socket. Compress changes files, so it runs only if it's linked toward the Output: a node that isn't never runs ([graph/execution/running.md](../graph/execution/running.md#group-output-semantics)). The Input node isn't needed: delete it with **X**, or leave it.
5. **Try it:** **Ctrl+Enter**. Info shows the archive's path, and the Files workspace has `Backups/Notes.zip`.
6. **Make it an asset:** **Node › Mark as Asset** in the header. An automation runs only workflows that are assets, the things JIG offers for reuse ([library/assets.md](../library/assets.md)). The sidebar's **Group** tab (**N**) now shows its asset details: a catalogue, tags and a description, which you can fill in later.
7. **Save it:** **Ctrl+S**.

## The automation

1. **Open the Automation workspace** from the tabs. It has the Automations editor, a table of automations, with Info below ([editors/automations.md](../editors/automations.md)).
2. **Make an automation:** press **New** in the header. A new automation is added and selected, its settings in the sidebar on the right. It's set to run on weekdays at 08:00 until you change it.
3. **Name it:** *Nightly Notes Backup*, in **Name**.
4. **What it runs:** under **Run**, **A Workflow** is chosen. Pick **Back Up Notes** in the workflow menu. It has no inputs to set; a workflow with parameters lists them here, each with its field.
5. **When it runs:** under **Triggers** is its schedule, **Days**, with the days of the week as buttons and the times **At**.
   - Click the two days that aren't lit, Saturday and Sunday, so all seven are.
   - In **At**, remove *08:00* and type *02:00*, then **Enter**. Times are hours and minutes on the 24-hour clock.
   - **If missed** says what happens to a time that passed while JIG was off: **Skip it** (the default), or **Run once at start-up**. For a backup, choose Run once at start-up.
   - **Next runs** lists the next five times it will run, so you can check them.
6. **When to tell you:** under **Runs**, **Notify** is when JIG says how a run went: on failures, always or never.

Every change is saved at once and is a step **Ctrl+Z** undoes. **Enabled**, at the top of the sidebar and in the table's row, turns it off without deleting it.

The time zone is the system's: in Docker, the `TZ` in your `.env` ([Installing JIG](../../install/README.md#env)). A trigger can name another in its **Time zone** field.

## Check it

- **Run it now:** right-click the automation and choose **Run Now**. It runs at once, whether it's enabled or not.
- **Its runs:** under the table, the selected automation's last 20 runs: when, what started it (its schedule, or Run Now), and how long it took, or why it failed, was skipped or was missed ([Layout](../editors/automations.md#layout)).
- **The table's row** says the next run ("Tomorrow 02:00 · in 9 h") and how the last one went.
- **Info** has each run's record, with its results ([editors/info.md](../editors/info.md)).

Upcoming runs also show in the Calendar editor, beside your events and tasks' due dates ([editors/calendar.md](../editors/calendar.md)).

## Other ways to start it

A trigger list can hold several triggers, added with **Add** beside **Triggers**: **Every Interval** (every so many minutes, hours or days), **Once**, a **Cron Expression**, **At Start-up**, a **Calendar Event**, **Mail Received**, **File Changed**, and **Form Submitted** from a published site. Under **Run**, **An Agent** sends an agent a message instead, such as asking it each morning to sum up the day's mail ([automation/automations.md](../automation/automations.md), [automation/triggers.md](../automation/triggers.md)).

## Next

- [Automations](../automation/automations.md) covers what an automation is, its triggers, inputs from a trigger's data, and its nodes.
- [The file nodes](../editors/file-browser/nodes.md) can copy, move, encrypt and delete as well as compress, so a backup could also be encrypted with a passphrase kept as a secret.
- [Getting started](README.md) lists the other walk-throughs.
