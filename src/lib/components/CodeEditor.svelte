<!-- A code and text editor (CodeMirror 6): line numbers, highlighting by language, search and
     replace (Ctrl+F), and the usual editing keys. Themed from the design tokens. `value` is
     bindable; `language` is a file extension or name (`md`, `json`, `py`, `notes.yaml`). Markdown
     is GitHub's (tables, strikethrough, task lists), a fence's code highlighted in its language;
     `live` draws it as Live Preview (`markdown-live.ts`), its pictures shown from `resolve`, as
     `Markdown`'s. `extensions` are more of CodeMirror's, from what shows it (a Fountain script's
     highlighting, `editors/text/fountain-source.ts`). -->
<script lang="ts" module>

    import type { Extension } from '@codemirror/state';
    import type { LanguageDescription, LanguageSupport } from '@codemirror/language';

    type Loader = () => Promise<LanguageSupport>;

    const LANGUAGES: Record<string, Loader> = {
        md:       gfm,
        markdown: gfm,
        json:     async () => (await import('@codemirror/lang-json')).json(),
        py:       async () => (await import('@codemirror/lang-python')).python(),
        pyi:      async () => (await import('@codemirror/lang-python')).python(),
        js:       async () => (await import('@codemirror/lang-javascript')).javascript(),
        mjs:      async () => (await import('@codemirror/lang-javascript')).javascript(),
        cjs:      async () => (await import('@codemirror/lang-javascript')).javascript(),
        jsx:      async () => (await import('@codemirror/lang-javascript')).javascript({ jsx: true }),
        ts:       async () => (await import('@codemirror/lang-javascript')).javascript({ typescript: true }),
        mts:      async () => (await import('@codemirror/lang-javascript')).javascript({ typescript: true }),
        cts:      async () => (await import('@codemirror/lang-javascript')).javascript({ typescript: true }),
        tsx:      async () => (await import('@codemirror/lang-javascript')).javascript({ typescript: true, jsx: true }),
        svelte:   async () => (await import('@codemirror/lang-html')).html(),
        html:     async () => (await import('@codemirror/lang-html')).html(),
        htm:      async () => (await import('@codemirror/lang-html')).html(),
        css:      async () => (await import('@codemirror/lang-css')).css(),
        yaml:     async () => (await import('@codemirror/lang-yaml')).yaml(),
        yml:      async () => (await import('@codemirror/lang-yaml')).yaml(),
        sh:       async () => legacy((await import('@codemirror/legacy-modes/mode/shell')).shell),
        bash:     async () => legacy((await import('@codemirror/legacy-modes/mode/shell')).shell),
        toml:     async () => legacy((await import('@codemirror/legacy-modes/mode/toml')).toml),
        sql:      async () => legacy((await import('@codemirror/legacy-modes/mode/sql')).standardSQL),
        // SurrealQL reads close enough to SQL for its keywords, strings and comments.
        surql:    async () => legacy((await import('@codemirror/legacy-modes/mode/sql')).standardSQL)
    };

    async function gfm(): Promise<LanguageSupport> {
        const { markdown, markdownLanguage } = await import('@codemirror/lang-markdown');
        const { LanguageDescription } = await import('@codemirror/language');
        return markdown({ base: markdownLanguage, codeLanguages: (info) => fenceLanguage(info, LanguageDescription) });
    }

    /** A fence's language by the names people write after the backticks, as well as extensions;
        a `chart` fence is JSON. */
    const ALIASES: Record<string, string> = {
        python: 'py', javascript: 'js', typescript: 'ts', shell: 'sh', zsh: 'sh', console: 'sh',
        jsonc: 'json', chart: 'json', surrealql: 'surql'
    };
    const fences = new Map<string, LanguageDescription>();

    function fenceLanguage(info: string, Description: typeof LanguageDescription): LanguageDescription | null {
        const word = info.trim().split(/\s/)[0].toLowerCase();
        const key = ALIASES[word] ?? word;
        if (!(key in LANGUAGES)) return null;
        let found = fences.get(key);
        if (!found) fences.set(key, (found = Description.of({ name: key, load: LANGUAGES[key] })));
        return found;
    }

    /** Whether a language key is Markdown's. */
    export const isMarkdown = (key: string | null): boolean => key === 'md' || key === 'markdown';

    async function legacy(mode: import('@codemirror/language').StreamParser<unknown>): Promise<LanguageSupport> {
        const { LanguageSupport, StreamLanguage } = await import('@codemirror/language');
        return new LanguageSupport(StreamLanguage.define(mode));
    }

    /** The language key for a file name or extension, or null for plain text. */
    export function languageOf(name: string | null | undefined): string | null {
        if (!name) return null;
        const lower = name.toLowerCase();
        const ext = lower.includes('.') ? lower.slice(lower.lastIndexOf('.') + 1) : lower;
        return ext in LANGUAGES ? ext : null;
    }

</script>

<script lang="ts">

    import { onMount } from 'svelte';
    import { Compartment, EditorState } from '@codemirror/state';
    import {
        EditorView, drawSelection, dropCursor, highlightActiveLine, highlightActiveLineGutter,
        highlightSpecialChars, keymap, lineNumbers, rectangularSelection
    } from '@codemirror/view';
    import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
    import { highlightSelectionMatches, search, searchKeymap } from '@codemirror/search';
    import {
        bracketMatching, foldGutter, foldKeymap, HighlightStyle, indentOnInput, syntaxHighlighting
    } from '@codemirror/language';
    import { tags } from '@lezer/highlight';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value?:        string;
        /** A file extension or name: `md`, `json`, `notes.py`. Unknown ones are plain text. */
        language?:     string | null;
        readonly?:     boolean;
        line_numbers?: boolean;
        /** Wrap long lines instead of scrolling sideways. */
        wrap?:         boolean;
        /** Markdown drawn as Live Preview: formatting shown in place, its marks where the cursor
            is. Other languages ignore it. */
        live?:         boolean;
        /** Where Live Preview shows a picture from, as `Markdown`'s `resolve`. */
        resolve?:      (href: string) => { src: string; where: string } | null;
        /** More of CodeMirror's extensions, changed as the prop is. */
        extensions?:   Extension;
        /** The compact font size (panels, node widgets). */
        compact?:      boolean;
        aria_label?:   string;
        placeholder?:  string;
        /** Ctrl+S (Cmd+S) while the editor has focus. */
        onsave?:       () => void;
        onchange?:     (value: string) => void;
    }

    let {
        value        = $bindable(''),
        language     = null,
        readonly     = false,
        line_numbers = true,
        wrap         = false,
        live         = false,
        resolve,
        extensions   = [],
        compact      = false,
        aria_label,
        placeholder  = '',
        onsave,
        onchange,
    }: Props = $props();

    let host: HTMLDivElement;
    let view: EditorView | undefined;

    const lang_slot     = new Compartment();
    const readonly_slot = new Compartment();
    const wrap_slot     = new Compartment();
    const gutter_slot   = new Compartment();
    const eol_slot      = new Compartment();
    const live_slot     = new Compartment();
    const extra_slot    = new Compartment();

    /** A text's line break, kept as it is: CodeMirror would join lines with \n, so a Windows file
        saved again would lose its \r\n. Only a text whose every break is \r\n is split at \r\n;
        one that mixes them is split at \n, each \r kept in its line, so it saves byte for byte. */
    const line_break = (text: string) => EditorState.lineSeparator.of(text.includes('\r\n') && !/(^|[^\r])\n/.test(text) ? '\r\n' : '\n');

    // Colours from the design tokens, so the editor follows the theme.
    const highlight = HighlightStyle.define([
        { tag: [tags.keyword, tags.operatorKeyword, tags.modifier], color: 'var(--colour-accent)' },
        { tag: [tags.string, tags.special(tags.string), tags.regexp], color: 'var(--colour-feedback-success)' },
        { tag: [tags.number, tags.bool, tags.null, tags.atom], color: 'var(--colour-feedback-warning)' },
        { tag: [tags.comment, tags.meta], color: 'var(--colour-text-tertiary)', fontStyle: 'italic' },
        { tag: [tags.propertyName, tags.attributeName], color: 'var(--colour-feedback-info)' },
        { tag: [tags.function(tags.variableName), tags.function(tags.propertyName)], color: 'var(--colour-primary)' },
        { tag: [tags.typeName, tags.className, tags.tagName], color: 'var(--colour-primary)' },
        { tag: tags.heading, color: 'var(--colour-primary)', fontWeight: 'bold' },
        { tag: tags.emphasis, fontStyle: 'italic' },
        { tag: tags.strong, fontWeight: 'bold' },
        { tag: tags.strikethrough, textDecoration: 'line-through' },
        { tag: [tags.link, tags.url], color: 'var(--colour-feedback-info)', textDecoration: 'underline' },
        { tag: [tags.monospace], color: 'var(--colour-feedback-warning)' },
        { tag: tags.invalid, color: 'var(--colour-feedback-error)' }
    ]);

    const theme = EditorView.theme({
        '&':                         { height: '100%', color: 'var(--colour-text-primary)', backgroundColor: 'transparent' },
        '.cm-scroller':              { fontFamily: 'var(--font-family-mono)', lineHeight: '1.55' },
        '.cm-content':               { caretColor: 'var(--colour-text-primary)' },
        '.cm-cursor':                { borderLeftColor: 'var(--colour-text-primary)' },
        '.cm-gutters':               { backgroundColor: 'transparent', color: 'var(--colour-text-tertiary)', border: 'none' },
        '.cm-activeLine':            { backgroundColor: 'color-mix(in srgb, var(--colour-text-primary) 4%, transparent)' },
        '.cm-activeLineGutter':      { backgroundColor: 'transparent', color: 'var(--colour-text-secondary)' },
        '&.cm-focused':              { outline: 'none' },
        '.cm-selectionBackground, &.cm-focused .cm-selectionBackground, ::selection':
                                     { backgroundColor: 'color-mix(in srgb, var(--colour-primary) 30%, transparent) !important' },
        '.cm-selectionMatch':        { backgroundColor: 'color-mix(in srgb, var(--colour-primary) 15%, transparent)' },
        '.cm-matchingBracket':       { backgroundColor: 'color-mix(in srgb, var(--colour-accent) 25%, transparent)', outline: 'none' },
        '.cm-searchMatch':           { backgroundColor: 'color-mix(in srgb, var(--colour-feedback-warning) 30%, transparent)' },
        '.cm-searchMatch-selected':  { backgroundColor: 'color-mix(in srgb, var(--colour-feedback-warning) 55%, transparent)' },
        '.cm-panels':                { backgroundColor: 'var(--colour-bg-surface)', color: 'var(--colour-text-primary)' },
        '.cm-panels-bottom':         { borderTop: 'var(--border-width-sm) solid var(--colour-border-default)' },
        '.cm-panel input, .cm-panel button, .cm-panel label': { fontSize: 'var(--control-compact-font-size, 0.75rem)', fontFamily: 'var(--font-family-body)' },
        '.cm-textfield':             { backgroundColor: 'var(--colour-bg-base)', color: 'var(--colour-text-primary)', border: 'var(--border-width-sm) solid var(--colour-border-default)', borderRadius: 'var(--radius-sm)' },
        '.cm-button':                { backgroundImage: 'none', backgroundColor: 'var(--colour-bg-surface-raised)', color: 'var(--colour-text-primary)', border: 'var(--border-width-sm) solid var(--colour-border-default)', borderRadius: 'var(--radius-sm)' },
        '.cm-foldPlaceholder':       { backgroundColor: 'var(--colour-bg-surface-raised)', border: 'none', color: 'var(--colour-text-secondary)' },
        '.cm-tooltip':               { backgroundColor: 'var(--colour-bg-surface-raised)', border: 'var(--border-width-sm) solid var(--colour-border-default)' }
    });

    async function language_ext(): Promise<Extension> {
        const key = languageOf(language);
        return key ? LANGUAGES[key]() : [];
    }

    async function live_ext(): Promise<Extension> {
        return live && isMarkdown(languageOf(language)) ? (await import('./markdown-live.ts')).livePreview(resolve) : [];
    }

    onMount(() => {
        view = new EditorView({
            parent: host,
            state: EditorState.create({
                doc: value,
                extensions: [
                    eol_slot.of(line_break(value)),
                    gutter_slot.of(line_numbers ? [lineNumbers(), highlightActiveLineGutter(), foldGutter()] : []),
                    highlightSpecialChars(),
                    history(),
                    drawSelection(),
                    dropCursor(),
                    EditorState.allowMultipleSelections.of(true),
                    indentOnInput(),
                    syntaxHighlighting(highlight),
                    bracketMatching(),
                    // VS Code's: Alt+click adds a cursor and Shift+Alt+drag selects a column,
                    // leaving Ctrl+click to a link (Live Preview).
                    EditorView.clickAddsSelectionRange.of((e) => e.altKey && !e.shiftKey),
                    rectangularSelection({ eventFilter: (e) => e.altKey && e.shiftKey }),
                    highlightActiveLine(),
                    highlightSelectionMatches(),
                    search({ top: false }),
                    keymap.of([
                        { key: 'Mod-s', run: () => { onsave?.(); return true; }, preventDefault: true },
                        ...defaultKeymap, ...searchKeymap, ...historyKeymap, ...foldKeymap, indentWithTab
                    ]),
                    theme,
                    lang_slot.of([]),
                    live_slot.of([]),
                    extra_slot.of(extensions),
                    readonly_slot.of(EditorState.readOnly.of(readonly)),
                    wrap_slot.of(wrap ? EditorView.lineWrapping : []),
                    EditorView.contentAttributes.of({ 'aria-label': aria_label ?? t('Code editor'), ...(placeholder ? { 'aria-placeholder': placeholder } : {}) }),
                    EditorView.updateListener.of((u) => {
                        if (!u.docChanged) return;
                        const next = u.state.sliceDoc();
                        if (next === value) return;
                        value = next;
                        onchange?.(next);
                    })
                ]
            })
        });
        return () => view?.destroy();
    });

    // A value set from outside (opening another file, reloading) replaces the text.
    $effect(() => {
        const next = value;
        if (view && next !== view.state.sliceDoc()) {
            view.dispatch({ effects: eol_slot.reconfigure(line_break(next)) });
            view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: next } });
        }
    });

    $effect(() => {
        const more = extensions;
        view?.dispatch({ effects: extra_slot.reconfigure(more) });
    });

    $effect(() => {
        const ro = readonly;
        view?.dispatch({ effects: readonly_slot.reconfigure(EditorState.readOnly.of(ro)) });
    });

    $effect(() => {
        const w = wrap;
        view?.dispatch({ effects: wrap_slot.reconfigure(w ? EditorView.lineWrapping : []) });
    });

    $effect(() => {
        const ln = line_numbers;
        view?.dispatch({ effects: gutter_slot.reconfigure(ln ? [lineNumbers(), highlightActiveLineGutter(), foldGutter()] : []) });
    });

    $effect(() => {
        void language;
        let cancelled = false;
        void live;
        void resolve;
        void Promise.all([language_ext(), live_ext()]).then(([ext, lp]) => {
            if (!cancelled) view?.dispatch({ effects: [lang_slot.reconfigure(ext), live_slot.reconfigure(lp)] });
        });
        return () => { cancelled = true; };
    });

    /** Put the cursor in the editor. */
    export function focus() {
        view?.focus();
    }

</script>

<div class="code-editor nodrag nowheel" class:code-editor--compact={compact} bind:this={host}></div>

<style>

    .code-editor {
        position:  absolute;
        inset:     0;
        font-size: var(--font-size-sm);
        overflow:  hidden;
    }

    .code-editor--compact { font-size: var(--control-compact-font-size, var(--font-size-xs)); }

    /* Keys typed here belong to the editor, not to shortcuts around it. */
    .code-editor :global(.cm-editor) { height: 100%; }

    /* The base layer gives bare spans the body font and the text's colour, and CodeMirror draws
       its highlighting and marks in spans: they take their line's, unless a class says otherwise
       (`:where` leaves the selector a span's weight, under any class). */
    :global(:where(.code-editor .cm-content) span) {
        font-family: inherit;
        color:       inherit;
    }

</style>
