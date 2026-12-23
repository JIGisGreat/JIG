# Skills

> Status: Implemented.

A **skill** is a set of instructions an agent loads when it needs them: a folder with a `SKILL.md` and any files it refers to, in the **Agent Skills** format. Only each skill's name and description are in the agent's system prompt, so an agent can have many skills for little context. A skill can also lend the agent tools while it's loaded.

JIG ships skills for its own features, such as widgets, its docs and building workflows, and for the user's files and data, such as documents, spreadsheets and the database. JIG's Assistant has them, and any agent can be given them. How agents use skills is [agents/](../agents/README.md).

## Its pages

- [How skills work](how-skills-work.md): a skill's files, ids and names, loading one, the tools it lends while it's loaded, and the nodes for skills.
- [Skills for JIG's own features](features.md): the Widgets, JIG Docs, Layouts, Themes, Sites and Building Workflows skills.
- [Skills for documents, charts and data](documents-and-data.md): the Charts, Documents, Spreadsheets and Database skills.

## Open questions

- None for now.
