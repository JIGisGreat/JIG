# What JIG is

> Status: **Living**. A first look at JIG for someone who has never used it: what it is, who it's for, what you can do with it, and where to go next.

JIG is a workbench you run on your own computer, or on a server of your own, and use from a web browser. You build **workflows** in it: small programs drawn as boxes joined by lines, each box a step. Then you run them when you need them: by hand, on a schedule, from a dashboard, or by asking an agent, which uses them as tools. You can also chat with **agents**, models that answer you and use JIG's tools to get things done.

A jig is a tool a woodworker builds once to make a repeated job quick and exact. A workflow is that: built once, then used as often as the job comes up.

## Who it's for

JIG is for one person and their agents. It's for someone who has jobs they do again and again with files, notes, pictures, mail or data, and who wants them done the same way each time without writing a program. It's also for someone who wants to work with AI models on their own machine, with their own files, and see what the models do.

You don't need to know how to program. If you've used a node editor before, such as Blender's, JIG's will feel familiar.

## What you can do with it

- **Build workflows.** The **Node Editor** is where a workflow is built. Each node does one thing: loads a file, does some maths, asks a model, saves a picture, sends a mail. Links carry values from one node to the next. A workflow's inputs and outputs make it a tool you can reuse ([editors/node-editor/](editors/node-editor/README.md), [graph/model.md](graph/model.md)).
- **Run them in many ways.** The same workflow can be run by hand in the Node Editor, put on a **dashboard** as a form with a Run button ([editors/dashboard/](editors/dashboard/README.md)), started by an **automation** on a schedule, at start-up, when mail comes or when a file changes ([automation/automations.md](automation/automations.md)), or given to an **agent** as a tool ([ai/tools/README.md](ai/tools/README.md)).
- **Chat with agents.** An agent is a model with instructions and a set of tools. You talk to it in the **Chat** editor, and it can read and write files, keep tasks, remember things and use your workflows, asking you first before anything that changes things ([editors/chat/](editors/chat/README.md), [ai/agents/](ai/agents/README.md)).
- **Run models yourself.** JIG installs and runs language models itself, so nothing else is needed for them. It can also reach an Ollama server, or online services such as OpenAI, Anthropic and Google, with your own keys ([ai/models/](ai/models/README.md)). It also makes pictures, video, speech, music and 3D models with its own image runtime.
- **Keep your work in one place.** JIG has editors for tasks, calendars, contacts and mail; files, text, spreadsheets and documents; pictures, video and 3D; a database; widgets and small websites; a terminal and containers. Each is an editor that any area of the window can show, and they're listed on [editors/window/editor-types.md](editors/window/editor-types.md).

## How it's different

- **Local and yours.** JIG runs on your machine or your server, and keeps your work there, in folders you can back up and copy ([architecture/deployment/running.md](architecture/deployment/running.md#files-and-storage)). Models can run there too. Nothing goes to an online service unless you set one up.
- **For one person, signed in.** One account, with a password and a code from an authenticator app, even on your own machine ([architecture/sign-in/](architecture/sign-in/README.md)). It isn't a service for many users.
- **Everything the window does, a node can do.** Each thing you can do to your data in the window is also a node, using the same code. So a workflow can do anything you can, and so can an agent given that workflow or node as a tool ([architecture/operations/](architecture/operations/README.md)).
- **Nothing happens behind your back.** A workflow shows its results and doesn't save them unless it has a node that saves. An agent asks before a tool changes anything, unless you tell it not to ask ([ai/tools/approving.md](ai/tools/approving.md)).
- **Open.** JIG is free software under the GNU AGPLv3, with every feature in it ([architecture/deployment/releases.md](architecture/deployment/releases.md#licence)).

The ideas behind these, and the rules every part of JIG follows, are in [PHILOSOPHY.md](PHILOSOPHY.md).

## The window

JIG's window works like Blender's. It's divided into **areas**, each showing an **editor**, and a set of areas is a **workspace**, a tab along the top. A new install has workspaces ready for chat, tasks, automations, workflows, agents, files and more, with **Home** first, a dashboard of your own ([editors/window/](editors/window/README.md)).

- **Help › Docs** opens these pages inside JIG, and **Help › Docs for This Editor** the page for the editor under the pointer ([editors/docs.md](editors/docs.md)).
- **F3** opens the command palette, which finds anything the menus can do by typing ([editors/window/commands.md](editors/window/commands.md#command-palette)).
- **Edit › Preferences…** holds JIG's settings, models among them ([editors/preferences/](editors/preferences/README.md)).

## Where to go next

- **Install it:** [Installing JIG](../install/README.md), with Docker or without it ([without Docker](../install/native.md)).
- **Try it:** [Getting started](getting-started/README.md) walks through three things to do in your first hour: a chat with an agent that works on your files, a workflow put on a dashboard, and a job that runs every night.
- **Understand it:** [PHILOSOPHY.md](PHILOSOPHY.md), for what JIG is for and the principles it follows.
- **Look something up:** [the map](README.md) lists every page of these docs, by subject.
