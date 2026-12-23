# Getting started

> Status: Implemented.

These pages walk through three things to do in your first hour with JIG, each a step at a time in the real window: which workspace, which editor, which menu and which keys. Each step links to the page that covers it, for when you want to know more. [What JIG is](../what-jig-is.md) says what JIG is for, if you haven't read it yet.

## The notice at first start

The first time JIG's window opens, before setup (or, once it's set up, just after signing in), it shows this notice, and goes on once you press **I Understand** ([architecture/safeguards/image-safety-check.md](../architecture/safeguards/image-safety-check.md#the-notice)):

> **Before you start**
>
> JIG is a workbench for your own work: building workflows, running them, and handing jobs to agents. It runs on your machine, under your control. JIG sends nothing anywhere on its own. It reaches the internet only for what you ask of it, such as an account you connect, a model you download or a workflow you run.
>
> We made it to be useful, and we ask that you use it in that spirit:
>
> - Use it within the law where you live.
> - Don't use it to harm, harass, deceive or impersonate people.
> - Don't use it to attack other people's computers or services, or to send them mail or requests they didn't ask for.
>
> What you make with JIG, and what you have your agents do, is yours and your responsibility.

## Before you start

- **JIG installed and signed in.** [Installing JIG](../../install/README.md) sets it up in Docker, and [without Docker](../../install/native.md) as a program of its own. The first time you open it, you make its one account: a username, a password and an authenticator app ([architecture/sign-in/account.md](../architecture/sign-in/account.md#setup)).
- **A model, for the chat.** The first walk-through needs a language model that can use tools. You have three choices, all set in **Edit › Preferences… › AI**:
  - **JIG's own runtime,** with nothing else to install: llama.cpp from Preferences, then a model downloaded from Hugging Face. It runs on your processor, or faster on a graphics card. The [first walk-through](chat-with-files.md#a-model) sets it up.
  - **An Ollama server** you already have, added under **Model Providers** ([ai/models/connections.md](../ai/models/connections.md)).
  - **An online service,** OpenAI, Anthropic or Google, with your own API key, added the same way. Your messages and the files the agent reads then go to that service.

  The other two walk-throughs need no model.

## The walk-throughs

Read them in order the first time: each uses a little of what the one before showed.

- [A chat with an agent that works on files](chat-with-files.md): a model set up, an agent made with tools to read and save files, and a chat in which it reads a file and writes another, asking you first.
- [A workflow on a dashboard](workflow-on-a-dashboard.md): a small workflow built in the Node Editor, run, saved, and put on Home as a form with a Run button.
- [Something run every night](run-nightly.md): a workflow that zips a folder, made an asset and run by an automation at two every morning.

## After these

- Every editor has its page: **Help › Docs for This Editor** opens the one under the pointer.
- More workspaces come with JIG than open at first: **+** at the end of the tabs, then its **Workspace** tab, has **Calendar**, **Contacts**, **Mail**, **Images**, **Media** and **3D**, and its **Canvas** tab a **Canvas** ([editors/window/workspaces.md](../editors/window/workspaces.md#adding-a-workspace)).
- The ways of reaching the same workflow are all here: a workflow can be [an agent's tool](../ai/tools/workflows-as-tools.md), [a node in other workflows](../graph/groups.md#linked-workflows), [a dashboard's form](../editors/dashboard/placements.md#workflow-forms) and [an automation's job](../automation/automations.md).
- [The map](../README.md) lists every page.
