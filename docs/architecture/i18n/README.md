# Translation

> Status: Implemented: `t()`, the language and the locale (`src/lib/i18n/`); the template, the pseudo-language and the check (`scripts/i18n.mjs`, `engine/jig/i18n.py`); the text of the design system (`src/lib/components/`), the window with setup and sign-in (`src/lib/app/`, `src/routes/`), the node editor with the engine's text drawn translated (`src/lib/graph/`), and every editor's (`src/lib/editors/chat/`, `agents/`, `prompts/`, `preferences/`, `assets/`, `info/`, `files/`, `text/`, `terminal/` and the rest), with the check over all of `src/`; the pseudo-language sweep in the browser suite; operations', runs' and every module's errors, and what else the engine says of itself, as messages the editor translates (`engine/jig/messages.py`); the layout mirrored for languages written right to left; and French (Canada), machine-translated and marked so (`src/lib/i18n/catalogues/fr-CA.json`).

JIG speaks Canadian English ([CLAUDE.md](../../../CLAUDE.md#canadian-english)). Translation lets it speak other languages too, without the code changing when one is added: a language is a file of translations, and nothing else.

- **Copy Blender.** Blender keeps its English text in the code, wrapped in a call, and looks it up in a catalogue per language as it draws (gettext). JIG does the same, with JSON catalogues the browser loads.
- **The editor translates; the engine doesn't.** What the engine sends to be drawn (node names, sockets, options, descriptions, the Add menu) is translated by the editor from the same catalogues, as Blender translates node names when it draws them. The engine stays English.
- **French (Canada) is the first language.** v0.1 built the means and wrapped every string, and a pseudo-language tests it ([The pseudo-language](language.md#the-pseudo-language)). French's catalogue was made by machine translation, every key of the template, with a glossary of its terms and style; Preferences says so while it's shown ([The language](language.md#the-language)), and it's topped up as the template grows ([French (Canada)](keys.md#french-canada)).
- **No dependency.** `t()` is about a hundred lines over the browser's `Intl`.

## Its pages

- [Keys and catalogues](keys.md): the English text as the key, contexts, values, plurals and whole sentences; the four calls; the catalogues and the template; and the check `npm run check` makes.
- [The language and testing](language.md): choosing the language and what it affects, dates and numbers, languages written right to left, and the pseudo-language and the sweep that test it all.
- [The engine's messages](engine.md): how the engine's errors, reasons and suggestions reach the editor as message ids with values, and what isn't translated.
- [Departures](#departures-from-blender), below: where translation departs from Blender.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Catalogue format | gettext `.po`, compiled to `.mo` | JSON per language, keyed the same way | The editor runs in a browser; JSON needs no compiler or library |
| Testing | Translators and screenshots | A pseudo-language made from the template | Finds unwrapped text and cut-off layouts before any language exists |
| Dates and numbers | The system's | The language's locale, the browser's when Automatic | A web page has no system format but the browser's |
| The engine's messages | Translated (`RPT_`) | Its errors and what it says of itself translated, from message ids with values; its logs English | The editor translates what the engine sends ([The engine's messages](engine.md#the-engines-messages)); a log is read where it's written |
| Right to left | Text shaped right to left; the layout isn't mirrored | The layout inside each area mirrors; the areas and the node canvas don't | A web page in such a language is mirrored, and its readers expect it; a saved layout and a graph stay the same in any language |
