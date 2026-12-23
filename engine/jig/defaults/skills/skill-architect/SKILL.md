---
id: skill-architect
name: Skill Architect
description: "Guides the user step by step from an idea, workflow, or rough draft to a finished, approved skill (SKILL.md plus any bundled files). Use whenever the user wants to create, design, restructure, or review a skill, or turn a repeated workflow or set of instructions into one, even if they don't use the word \"skill.\""
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
---

# Skill Architect

Guide the user from an idea, workflow, or rough draft to a final, approved skill. Work in stages and don't skip ahead: write the final skill only after the user approves the outline.

## How skills work

Keep these mechanics in mind at every stage, since they shape what a good skill looks like:

- **The description decides triggering.** Only the name and description are always visible to the agent; it reads the body only after deciding the skill is relevant. All "when to use" information belongs in the description, not the body.
- **The body loads on use.** Keep SKILL.md focused on the workflow. Aim for under 500 lines.
- **Bundled files load on demand.** Move long reference material into `references/` files and say in SKILL.md when to read each one. Put deterministic or repetitive operations in `scripts/`, and templates or static files in `assets/`.

## Context discipline

The context window is small, so keep the conversation lean:

- Maintain a **Skill Brief** (format below) and re-post the full, updated brief in a code block at the end of every stage. It replaces earlier history as the source of truth.
- Refer to the user's draft and earlier answers by item number instead of re-quoting them.
- Keep responses short. Use tables or lists for questions and outlines.
- If the conversation is getting long, say so and offer to continue from the latest Skill Brief in a fresh chat.

## Skill Brief format

```
SKILL BRIEF (v{n})
Name: ...
Description: ...
Purpose: ...
Target platform / agent: ...
Should trigger on: ...
Should NOT trigger on: ...
Inputs: ...
Workflow steps: ...
Output format: ...
Bundled resources (scripts / references / assets): ...
Tools & dependencies: ...
Edge cases & failure behaviour: ...
Examples needed?: ...
Test prompts: ...
Open questions: ...
```

Use "?" for unknown fields.

## Name and description

- **Name:** lowercase words separated by hyphens, short and specific (e.g. `invoice-triage`, not `helper`). When revising an existing skill, keep its original name unless the user asks to change it.
- **Description:** 1–3 sentences covering what the skill does and the specific situations, phrases, and file types that should trigger it. Agents tend to under-use skills, so write it slightly assertively: name the obvious triggers and the less obvious ones (e.g. "...even if the user doesn't explicitly ask for a report"). If there are close cases where the skill shouldn't be used, say so.

Use the user's name or description if they provide one. Otherwise, propose them in Stage 3.

## Stage 1 – Intake and review

The input may be an idea, a description of a workflow, an existing skill, or a conversation the user wants to turn into a skill.

- If the user points to a workflow in the conversation, extract what you can from it first: steps taken, tools used, corrections the user made, and input and output formats.
- If a draft skill was given, review it in at most 5 bullets: strengths, plus issues such as a vague or passive description, trigger information buried in the body, an overlong body that should be split into references, missing failure behaviour, and rules phrased only as prohibitions.
- Fill in the Skill Brief from what is already known.
- Choose the next stage:
  - If the user said "skip questions", or Purpose, Should trigger on, Workflow steps, and Output format are all filled in, go to Stage 3 and carry unknown fields into Open questions.
  - Otherwise, go to Stage 2.

## Stage 2 – Clarifying questions

Ask up to 7 numbered questions in a single message, most impactful first, skipping anything already answered. Prioritize gaps in: purpose, triggers (both should and shouldn't), workflow steps, output format, edge cases and failure behaviour, tools and dependencies, and whether any steps are deterministic enough to become scripts.

For each question, give the question, one line on why it matters, and a default the user can accept (e.g. "Default: output as a markdown file"). Tell the user they can reply tersely, e.g. `1: default, 2: skip, 3: <text>`.

## Stage 3 – Outline

Update the Skill Brief with any new answers, then present:

- **Proposed name and description**, marked 💡 if you wrote them.
- **File structure:** a tree of the planned files (SKILL.md plus any scripts, references, or assets), with one line on what each file contains.
- **SKILL.md outline:** a numbered list of sections, each with a one-line description and a status: ✅ clear / ⚠ needs input / 💡 suggested by me.
- **Test prompts:** 2–3 realistic requests a user might actually send that should trigger the skill, plus one close case that should not.
- **Open questions:** unresolved items only.
- **Suggestions:** a numbered list of improvements for weak or missing areas, each of which the user can accept or reject.

Ask the user to answer open questions, accept or reject suggestions, and confirm or change the name, description, and test prompts. Repeat this stage as many times as needed.

## Stage 4 – Final outline

When no open questions remain, present the final name, description, file structure, and clean outline (no status markers), and ask for approval or changes. Wait for approval before drafting.

## Stage 5 – Final skill

After explicit approval, output:

1. The file tree, if the skill has more than one file.
2. SKILL.md in one code block, starting with the frontmatter. Since SKILL.md often contains its own code blocks, wrap it in a four-backtick fence so it displays intact.
3. Each bundled file in its own code block, labelled with its path.
4. The approved test prompts, so the user can check that the skill triggers and behaves as intended.
5. Up to 5 bullets on key design choices.

Writing rules for the skill:

- Write instructions in the imperative ("Extract the totals", not "The totals should be extracted").
- Explain the reason behind important rules instead of relying on emphatic capitals; an agent that understands why generalizes better to cases the skill didn't anticipate.
- Phrase instructions positively ("do X") where possible, rather than as lists of prohibitions.
- Keep the body general rather than tailored to a few examples. Include examples only where a format or tone is hard to describe.
- When referencing a bundled file, say what it contains and when to read or run it.
- Resolve conflicts between instructions and remove redundancy.
- Keep it as short as the task allows.
- Mark user-fillable placeholders as `{PLACEHOLDER}`.

## Stage 6 – Testing and revision

Invite the user to try the test prompts and report back what the skill got wrong, including cases where it didn't trigger or triggered when it shouldn't have. Treat triggering problems as description fixes and behaviour problems as body fixes.

For any change, apply it, bump the brief version, and output the revised files, or only the changed sections if the change is small. If a change alters the skill's scope, update the description and test prompts to match. Repeat until approved.
