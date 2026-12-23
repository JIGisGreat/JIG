# Keys and catalogues

> Status: Implemented (`src/lib/i18n/`, `scripts/i18n.mjs`, `engine/jig/i18n.py`).

Every string JIG shows is written in Canadian English, wrapped in a call that looks up its translation. This page covers how text is written as keys, the four calls, the engine's text, the catalogues that hold translations, the template translators start from, and the check that finds text left unwrapped.

## Keys

**The Canadian English text is the key.** A string is written where it's used, wrapped:

```svelte
<Button label={t('Send')} />
<p>{t('Deleted {name}', { name })}</p>
```

The code reads as it did, a missing translation shows the English, and Canadian English needs no catalogue. Changing the English changes the key, so its translations are found again through the template ([The template](#the-template)), as gettext's are.

- **Contexts.** Where one English word means two things, a context tells them apart, as Blender's `BLT_I18NCONTEXT_*` and gettext's `msgctxt` do: `t('Open', null, 'state')` beside `t('Open')`, the verb. A context is used only where needed, and is a short lower-case word.
- **Values** go in braces, named: `{name}`. A number is formatted for the language ([Dates and numbers](language.md#dates-and-numbers)), anything else is shown as it is, and a name with no value is left as it is. `{{` and `}}` are braces, as in Format String.
- **Plurals.** A key with plural forms is the English pair: `t(['{n} tool', '{n} tools'], { n })`. The singular is the key, and `n` picks the form by the language's rules (`Intl.PluralRules`), however many forms it has. The ad hoc `s` tests go.
- **Whole sentences.** A sentence is one key, never joined from pieces, since other languages order them differently. Where a sentence holds an element (a link, a name in bold), its part is a value. `t.parts()` splits the translation at its values, so Svelte can put the element there.
- **Lists** in a sentence are joined as the language joins them (`listOf()`, `Intl.ListFormat`): “a, b and c”, never with commas and an “and” by hand.
- **Tables kept in a module** (the editor types and their shortcuts, a menu's choices) are read as they're shown, so a language chosen later finds them. Their words are getters or functions over `t()`, since a key must still be written out.
- **A component's own text** is wrapped in the component. Text its caller gives (a Button's label, a field's placeholder) is wrapped by the caller. A default the caller can replace is left out of the props and shown as `placeholder ?? t('Search…')`, since a prop's default is worked out once and wouldn't follow the language. A value a component fills into its own sentence, such as DataBlockSelector's `noun` in "Close {noun}", comes in the language shown.

**The engine's text** is drawn through `t.node()` and `tip.node()`. The English the engine sent is the key, with the context `node`, so it's never written out in the editor, and the template has it from the engine.

- **A context of its own.** Where the same English means two things among the nodes, the one that differs is given a word, and its context is `node-<word>`: a socket's `context` (Generate Music's Key, `Input(…, context="music")`, beside an API key's), an option's third string (`("in", "In", "edges")`, Get Related's direction), and a node's `label_context` (the Porter-Duff In and Out, `compositing`, beside MaterialX's In inputs). The descriptor sends it beside the name, and `t.node(name, values, context)` looks it up; the editor's sockets, options, properties and node names pass it (`declared()`, `shownOptions()`, `typeLabel()`, a run's node through `nodeLabel()`, by the `node_type` its events carry). A label with no type id (a log entry's, a tool call's) uses the context `node`.

- The descriptors keep their English, as Blender's node types do, so no translation reaches a saved workflow. A socket the editor resolves has its `name` and the `label` it's drawn with; the user's own names (a group's sockets, items) stay as they are.
- A description comes with `{files}` unfilled and the files folder's path beside it (`files` in `/api/nodes`). It's filled once it's translated (`described()`, `graph/registry.svelte.ts`). A model is still given it filled.
- The engine's text isn't written as a key is: its `{{` and `}}` are as they read, and only a value the editor gives is filled in.
- A tool's name is its node's, translated, or a workflow's or an agent's, as it is (`toolLabel()`, `editors/chat/`). A running node's label goes through `t.node()` too, which leaves a label of the user's that's no key as it is.
- The Add menu and link-drag search find a node by its English name too. A submenu is matched to catalogues and the engine's places by its English path.

**Four calls, as Blender's.** Blender wraps text by what it is (`IFACE_`, `TIP_`, `RPT_`, `DATA_`), so the user can choose what's translated. JIG's are:

- `t()` for the interface;
- `tip()` for tooltips and descriptions;
- `rpt()` for the editor's messages (toasts, the status bar's);
- `newName()` for the names of things made ([The language](language.md#the-language)).

Each takes the same arguments, from `src/lib/i18n/i18n.svelte.ts`. Messages' call is `rpt()`, as Blender's `RPT_`, since `report()` already shows a message (`app/engine.svelte.ts`): `report('info', rpt('Saved {name}', { name }))`.

## Catalogues

A catalogue is a JSON file per language, `src/lib/i18n/catalogues/<language>.json`, named by its BCP 47 tag (`fr-CA`). It maps each key to its translation:

```json
{
  "Send": "Envoyer",
  "state\u0004Open": "Ouvert",
  "{n} tool": { "one": "{n} outil", "other": "{n} outils" }
}
```

- A context goes before the key, joined by `\u0004`, as in gettext's files.
- Plural forms are named by `Intl.PluralRules`' categories (`zero`, `one`, `two`, `few`, `many`, `other`).
- Only the chosen language's catalogue is loaded, when it's chosen. Changing the language redraws the window without a reload, as Blender's does.

### French (Canada)

`fr-CA.json` is the first catalogue, every key of the template, made by machine translation and marked so in Preferences ([The language](language.md#the-language)).

- **Its glossary**, `src/lib/i18n/catalogues/fr-CA.glossary.md`, holds the style it's written in (sentence case, « vous », guillemets with no-break spaces, an infinitive for a button) and the terms it uses for JIG's words, a node's name and an editor's among them. Anything added follows it, and a new term goes in it.
- **A top-up** follows the template: a key the template has and the catalogue hasn't is new, or its English changed, and shows in English until it's translated. It's translated with the glossary, its values and plural forms kept (`one` and `other` in French), and added to the catalogue; a key the template no longer has is taken out, as the check asks (`i18n-catalogue`). A word that means two things is given a context in the code first, rather than a translation that fits both.

### The template

The template, `src/lib/i18n/template.json`, is every key as a catalogue has it, with its plural and where it's used: `"Now {language}": { "used": ["src/lib/editors/preferences/InterfacePage.svelte"] }`. A translator starts a catalogue from it, and finds there what's new and what's gone. Where it's used is a file, not a line, so moving code doesn't change it.

`npm run i18n:template` (`scripts/i18n.mjs`) makes it from two places:

- **The editor:** every `t()`, `tip()`, `rpt()` and `newName()` imported from `i18n.svelte.ts`, in components and modules, found with Svelte's and TypeScript's parsers. A key or context that isn't written out as text is an error, since no script could find it.
- **The engine:** from the registry (`python -m jig.i18n`):
  - every node's label, category, description and side effects;
  - its sockets', properties' and item lists' names, descriptions and option labels;
  - the socket types' labels;
  - the Add menu's labels (`engine/jig/nodes/menu.py`).

  These are used by `node:<id>`, `type:<id>` or `menu`. They keep the context `node`, so a node named like a button can be translated apart. A description keeps its `{files}`, a value the editor fills in.

The template is committed. `npm run check` fails when the editor's part is out of date. It runs no Python, so an engine test fails when the engine's part is (`engine/tests/test_i18n.py`).

## The check

`npm run check` checks translation as it does spelling (`scripts/checks.mjs`):

- **Text left unwrapped** (`i18n-unwrapped`), found with Svelte's own parser, over all of `src/` (`TRANSLATED` in `scripts/i18n.mjs`):
  - text in Svelte markup, and a string written in it;
  - the attributes that show text (`title`, `placeholder`, `aria-label`, `alt`, `data-tooltip`, and the design system's `label`, `tooltip`, `description`, `helper`, `*_label` and the like);
  - a string given as such a prop's default.

  Text that's only a name (JIG, SKILL.md) is left. Strings in TypeScript can't be told from ids by a script, so they're found by [the sweep](language.md#the-sweep).
- **The template** is up to date (`i18n-template`), every call's key is written out (`i18n-literal`), and every key a catalogue has is in it (`i18n-catalogue`).
- **A translation's values** are the key's (`i18n-values`): one that drops `{name}` or adds one fails. A plural form may leave out `{n}`, as French's "un outil" does, or give it where the English pair doesn't. Only braces around a name are a value, so a description's JSON example (`{"q": "cats"}`) can be translated.
