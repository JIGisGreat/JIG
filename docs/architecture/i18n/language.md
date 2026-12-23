# The language and testing

> Status: Implemented (`src/lib/i18n/`, `e2e/pseudo-sweep.spec.ts`).

The user chooses the language JIG speaks, and what it affects. This page covers that choice, how dates and numbers follow the language, how the editor mirrors for a language written right to left, and the pseudo-language and the browser suite's sweep that test translation before any language exists.

## The language

Preferences › Interface › **Translation**, as Blender's:

- **Language:** Automatic (the browser's, then English (Canada) where there's no catalogue), English (Canada), and each catalogue, by its own name (Français (Canada)).
  - Automatic takes the browser's languages in its order, each matched exactly, or else by language (fr-FR finds fr-CA). So a browser that wants English first stays in English.
  - Under it, the field says which language it found.
  - While the text is in a catalogue made by machine translation and not yet read through by a person, chosen or Automatic's, a note under Language says so, and that corrections are welcome. Which catalogues those are is a list, `MACHINE_TRANSLATED` (`src/lib/i18n/machine-translated.ts`): French (Canada) is, and a catalogue leaves the list once a person has read it through. JIG has no channel of its own for sending corrections yet, so the note names none.
- **Affect**, four toggles, all on:
  - **Tooltips** (`tip()`);
  - **Interface** (`t()`);
  - **Messages** (`rpt()`, Blender's Reports);
  - **New Data** (`newName()`): the names given to things as they're made, a new chat or workflow, say. A name once given is the user's, and isn't translated again.

  They're greyed while the text is English (Canada), chosen or Automatic's.

They're saved with the window's layout, under `interface` (`language`, `translate`). They're kept in the browser too, so setup and sign-in, drawn before the layout loads, are in the right language, as the Resolution Scale is ([editors/preferences/interface.md](../../editors/preferences/interface.md)).

The page's `lang` is the text's language, for screen readers and the browser's hyphenation. Its `dir` is the way that language is written ([Right to left](#right-to-left)).

## Dates and numbers

Dates, times and numbers are formatted with `Intl` through **one locale**, `locale()`, the language's: never a fixed `en-US`, and never the browser's when another language is chosen.

- **Calendars** take their month and weekday names from it, and the first day of the week where the browser can tell it (`Intl.Locale`'s week information; Monday where it can't, as in Firefox).
- **Sizes** go through `bytes()` (`src/lib/utils/bytes.ts`), whose units are `Intl`'s (1.2 GB, 1,2 Go), as every editor's sizes do.
- **Token counts** are `Intl`'s compact numbers (12K, 12 k).
- **A time of day** is written one way everywhere, the locale's short time (`timeOfDay` in `when.ts`, over `time-of-day.ts`): 9:00 a.m. in English (Canada), 09:00 in British English, never a padded hour with AM or PM. Automations, tasks, mail, chats, the calendar, the tray and Info all go through it.
- **Times in words** (`when.ts`: “Today 9:00 a.m.”, “in 5 min”, “2 days ago”) are wrapped keys, so English reads as it did. Durations' units are `Intl`'s, narrow in English (0.42s, 2min 5s, a node's 5ms) and short in a language that spaces them (French's “0,42 s”, “2 min 5 s”, “5 ms”).
- **A country's name** is the browser's (`Intl.DisplayNames`), in the language shown.
- **Lists sorted by name** keep the browser's order.

**Which locale.** With the language Automatic, the locale is the browser's language the text was matched from. So a browser in `de-DE` then `fr-FR`, with a French catalogue, shows French text with France's dates rather than Germany's. When nothing matches, it's the browser's first language, so a browser in `en-US` shows English (Canada) text with its own dates. Choosing English (Canada) gives Canada's.

## Right to left

A language written right to left (Arabic, Hebrew, Persian, Urdu) mirrors the editor, as the web's right-to-left pages are. The page's `dir` is `rtl` when the text's language is in such a script, or its likely one (`directionOf` in `language.ts`; `ar` is Arabic's script). There's no such catalogue yet; one comes when it's asked for. Until then the [right-to-left pseudo-language](#the-pseudo-language) tests the layout.

- **Logical properties.** The editor's CSS names a side by the line's start and end (`margin-inline-start`, `inset-inline-end`, `text-align: start`, `border-start-end-radius`), so it mirrors with `dir`, as flex rows and grids do. `npm run check` finds a left or right (`logical-properties`, `scripts/checks.mjs`). One that means the screen's side, a centring `left: 50%` say, is marked `/* physical: why */`.
- **What floats.** A menu opens toward the line's end, leftward from the pointer, and its submenus to the left. A dropdown lines up with its trigger's right edge (`page_rtl`, `utils/popup_style.ts`).
- **Icons that point along the line** are mirrored: arrows, chevrons, a panel's side, undo and reply (`Icon`). A tree's closed arrow points left, and turns down as it opens.
- **What stays left to right** (`dir="ltr"`):
  - the window's areas, as a saved layout is the same in any language, though what's in each mirrors, with the toolbar at its right ([window/toolbar-and-sidebar.md](../../editors/window/toolbar-and-sidebar.md#overlap-and-sides));
  - the node editor's canvas, whose graph runs from inputs to outputs as Blender's does, its places saved;
  - a dashboard's grid, laid out by the user;
  - the Terminal;
  - media players, which run as tape does.

  A number field's drag adds to the right, and a colour square's hue runs left to right, in any language.
- **Text that isn't translated is isolated.** The user's and the engine's text, marked `translate="no"`, is isolated from the line around it (`styles/base/root.css`), and inline text (a span, a link) also takes its own direction from its letters (`unicode-bidi: plaintext`), so a Hebrew name in an English list, or an English one in a mirrored list, keeps its direction and doesn't take punctuation from the line around it. A block of it only isolates, since `plaintext` would put a number alone at the left of a mirrored page. Text fields and text areas take their direction from what's typed (`dir="auto"`) only once it holds a letter, so an empty field or a number stays where the page puts it, and a value shown as JSON stays left to right.

## The pseudo-language

The pseudo-language is a made-up language for testing, Windows' `qps-ploc`. Every translation is the English with its letters accented, lengthened by about a third, and bracketed, with the values left as they are. `{n} tools` reads `[{n} ţööļš ···]`.

- **Text left unwrapped** shows as plain English among the brackets.
- **Text that's cut or overflows** shows as a missing bracket, as longer languages (German, French) would.

It's made from the English as each key is looked up (`pseudo()` in `translate.ts`), with no catalogue of its own. It's in the Language menu as Pseudo-language only while developing and in the browser suite (Vite's `DEV`); a build takes a saved `qps-ploc` as Automatic. Its dates and numbers are English (Canada)'s.

Beside it is **Pseudo-language (right to left)**, Windows' `qps-plocm`: the same text with the page written right to left, for testing the [mirrored layout](#right-to-left).

## The sweep

The browser suite's sweep (`e2e/pseudo-sweep.spec.ts`, with `sweep.ts`) chooses the pseudo-language, makes a little of everything, and shows every editor type in turn. In each it visits: something in it picked, its sidebar and each tab, each menu of the top bar and its header with every submenu, the right-click menu of what's picked, and each dialog or menu that an item or button named with an ellipsis opens.

At each, it reads what the page shows: text, and the attributes read as text (`aria-label`, `title`, `placeholder`, `data-tooltip`, `alt`). It fails on any word outside the brackets that isn't:

- **A name**: what it made, what the defaults hold, and JIG's and the programs' (Svelte Flow, llama.cpp).
- **The engine's own text**, asked of the engine (tables, terminals, models, the built-in themes), or marked `translate="no"` ([What isn't translated](engine.md#what-isnt-translated)).
- **Formatting's**: a month, a weekday, a size's unit, a path, an address, a version.

What the user types, and a terminal's screen, aren't read. A new editor type joins its list. Text the sweep finds is wrapped, not added to what's allowed, unless it's one of these.
