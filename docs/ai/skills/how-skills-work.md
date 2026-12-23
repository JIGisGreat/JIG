# How skills work

> Status: Implemented (`agents/skills.py`, `nodes/agents/skills.py`).

This page covers what a skill is made of, how an agent loads one, the tools a skill lends while it's loaded, and the nodes for skills.

Skills follow the **Agent Skills** format: a folder with a `SKILL.md` (front matter with a name and a description, then instructions) and any files it refers to. Skills are an asset kind ([library/assets.md](../../library/assets.md#kinds)), key `skill:<id>`, stored in `data/skills/<id>/`, so skills from elsewhere can be copied in as they are.

- **Ids.** A skill made in JIG gets a new id, and its `SKILL.md`'s front matter holds it too, so it goes with the folder: renamed by hand, it's still the same skill, and agents that name it still find it. Names are unique, as Blender's: a new skill, a rename or an import whose name another skill has gets `.001` (`.002`…), and Duplicate gives the copy the next one. A skill copied in without an id is known by its folder's name, and gets that as its id in its front matter when next saved.

- The Agent node puts each skill's name and description in the system prompt, and gives the model a `load_skill` tool that returns a skill's instructions, so many skills cost little context.
- A skill's front matter also holds its catalogue, tags, author, licence and copyright (Update Skill and the Resource Manager change them), and its `tools`, a Tools value of nodes, workflows, categories, catalogues and agents, lent when it's loaded ([below](#skills-as-helpers)).

## Skills as helpers

A skill is a temporary helper: loading it lends the agent its tools for the turn (review Q8). A skill's tools are a Tools value like an agent's ([choosing tools](../tools/choosing-tools.md)): nodes, workflows, categories, catalogues and agents, each with its approval and set inputs. In its `SKILL.md` a plain workflow is its link key, a plain node `node:<type>`, and any other entry is written whole as JSON, which YAML reads as a mapping too.

- **From the round after `load_skill`**, the Agent node offers the skill's tools beside the agent's, with what `load_skill` returns naming them, and the turn's steps say so ("Loaded Architect, with 2 tools"). A tool the agent has already stays its own; one that can't be used is left out, and said in the log.
- **Approved as the agent's own are:** Default is the agent's Tool Approval. Always Allow isn't offered for a lent tool, since it would make the tool the agent's.
- **The next turn starts with the agent's own tools again,** until the skill is loaded again, so a skill's tools cost context only while it's in use. Agent Size counts the agent's tools, not those a skill lends.
- Skills are made and edited in the Skills editor ([editors/skills.md](../../editors/skills.md)), the Resource Manager (New › Skill) or with Create Skill and Update Skill; their `SKILL.md` can also be edited in the Text Editor ([editors/text-editor/README.md](../../editors/text-editor/README.md)).

## Nodes

| Node | Does |
|---|---|
| Skills, Skills from Catalogue, Join Skills | The same for skills |
| List Skills, Get Skill, Create Skill, Update Skill, Delete Skill | Skills as data; Get Skill adds its instructions, other files, the agents that use it and its size, and Update Skill can change the instructions and the tools it lends |
