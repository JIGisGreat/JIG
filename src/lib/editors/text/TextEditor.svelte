<!-- Blender's Text Editor (docs/editors/text-editor/README.md): edits text files. The header picks
     the open text (New, Open, Save, Save As, Close), Open and Save As through the file dialog; the
     body is a CodeEditor, highlighted by the file's kind, a Markdown text or a Fountain script
     in Source, Live Preview or Reading (`modes.ts`, View, the header, Ctrl+E); the toolbar (T)
     its outline (`text-outline.svelte.ts`), the sidebar (N) the file's details. Texts are shared by every area showing them and keep unsaved
     changes until saved or closed. Text files dropped from a File Browser open here. The body is
     `TextBody.svelte`, the sidebar `TextSidebar.svelte`. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import Outline from '#lib/components/Outline.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import DictateButton from '#lib/app/DictateButton.svelte';
    import { onSave } from '#lib/app/saving.svelte.ts';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { setView, viewFor } from '#lib/app/interface.svelte.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { baseName, encodingLabel, encodings, FILE_DRAG_TYPE, fileInfo, isText, loadEncodings, parent } from '../files/files.svelte.ts';
    import TextBody from './TextBody.svelte';
    import { textBrowser } from './text-browser.ts';
    import TextSidebar from './TextSidebar.svelte';
    import SaveAsDocument from './SaveAsDocument.svelte';
    import { canSaveAsDocument, writingFor, type Writing } from './as-document.ts';
    import { documentNamed } from './document-front.ts';
    import { isFountain, modeChoices, modesOf, setMode, shownMode, toggleReading, type MarkdownMode } from './modes.ts';
    import { outlined, TextOutline } from './text-outline.svelte.ts';
    import { checkDisk, closeText, findText, newText, openText, startShowing, texts, textSpace, type Text } from './texts.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = textSpace(area);

    const text = $derived(findText(space.text));

    // Once, on setup: the file shown before a reload, or the open text in a new area.
    startShowing(space);

    // Changes JIG wasn't told about (another program, the Terminal) are looked for when the
    // pointer comes in, as Blender does.
    $effect(() => {
        if (layout.hovered === area.id && text) void checkDisk(text);
    });

    // Its file, watched for changes made outside JIG, which `texts.svelte.ts` follows.
    $effect(() => watchShown(text?.path ? [text.path] : []));

    function show(txt: Text | null) {
        space.text = txt?.key ?? null;
        space.path = txt?.path ?? null;
    }

    // The outline (T): read while the toolbar shows it
    // (docs/editors/text-editor/editing.md#outline).
    const outline = new TextOutline();
    $effect(() => outline.follow(space.outline && text ? text.content : null, text?.name, text?.key ?? null, !!viewFor(area).scene_numbers));
    const outline_empty = $derived(!text ? t('No text open.') : outlined(text.name) === 'fountain' ? t('No scenes in this script.') : outlined(text.name) ? t('No headings in this text.') : t('An outline is shown for Markdown and Fountain texts.'));
    const toggle_outline = () => (space.outline = !space.outline);

    // ── Commands ─────────────────────────────────────────────────────────────

    let closing = $state<Text | null>(null);

    async function save(txt: Text | undefined = text) {
        if (!txt) return;
        if (!txt.path) {
            ask_save_as();
            return;
        }
        if (await txt.save()) space.path = txt.path;
    }

    // Ctrl+S is the window's (saving.svelte.ts).
    $effect(() => onSave(area.id, () => !closing && void save()));

    /** Open, in the file dialog showing only text files, in the shown text's folder. */
    function ask_open() {
        chooseFile({
            title: t('Open Text'),
            action: t('Open'),
            action_icon: 'lucide:folder-open',
            mode: 'open',
            accept: isText,
            start: (text?.path && parent(text.path)) || undefined,
            onpick: (path) => void open(path)
        });
    }

    function ask_save_as() {
        const txt = text;
        if (!txt) return;
        chooseFile({
            title: t('Save “{name}” As', { name: txt.name }),
            action: t('Save'),
            action_icon: 'lucide:save',
            mode: 'save',
            accept: isText,
            name: txt.path ? baseName(txt.path) : `${txt.name}.md`,
            start: (txt.path && parent(txt.path)) || undefined,
            onpick: async (path) => {
                if (await txt.save(path)) space.path = txt.path;
            }
        });
    }

    // ── Save as Document (docs/editors/text-editor/files.md#save-as-document) ──────

    let writing = $state<Writing | null>(null);
    const named = $derived(text ? documentNamed(text.content, text.path) : null);


    async function open(path: string) {
        const txt = await openText(path);
        if (txt) show(txt);
    }

    // ── Dropping files from a File Browser ───────────────────────────────────

    let dropping = $state(false);

    // Caught before the CodeEditor, which would type the paths in (the drag carries them as text).
    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = 'copy';
        dropping = true;
    }

    /** Opens each text file dropped, showing the first, as a double-click in the browser would. */
    async function drop(e: DragEvent) {
        dropping = false;
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.stopPropagation();
        const paths = JSON.parse(e.dataTransfer.getData(FILE_DRAG_TYPE) || '[]') as string[];
        const infos = await Promise.all(paths.map((p) => fileInfo(p).catch(() => null)));
        const skipped = infos.flatMap((info, i) => (info && isText(info) ? [] : [baseName(paths[i])]));
        let first: Text | null = null;
        for (const info of infos) {
            if (!info || !isText(info)) continue;
            const txt = await openText(info.path);
            first ??= txt;
        }
        if (first) show(first);
        if (skipped.length) report('info', rpt("JIG can't open {names} as text.", { names: listOf(skipped) }), {}, 3000);
    }

    function close(txt: Text | undefined = text) {
        if (!txt) return;
        if (txt.dirty) closing = txt;
        else really_close(txt);
    }

    function really_close(txt: Text) {
        closing = null;
        closeText(txt);
    }

    // ── Encodings (docs/editors/text-editor/files.md#encodings) ────────────────────

    void loadEncodings();

    /** Save in another encoding; a text never saved asks where first, as Save does. */
    async function save_with(id: string) {
        const txt = text;
        if (!txt || !(await txt.saveWith(id))) return;
        if (!txt.path) ask_save_as();
        else space.path = txt.path;
    }

    const reopen_item = (): MenuButtonItem => ({
        id: 'reopen_with',
        label: t('Reopen with Encoding'),
        icon: 'lucide:file-search',
        disabled: !text?.path,
        description: tip('Read the file again as another encoding, dropping unsaved changes'),
        children: [
            { id: 'auto', label: t('Detect'), description: tip('UTF-8 or UTF-16 by a byte-order mark, then UTF-8, then Western (Windows-1252)'), checked: !text?.asked, onclick: () => void text?.reopenWith('auto') },
            ...encodings.list.map((e, i) => ({ id: e.id, label: t.engine(e.label), separator: i === 0, checked: text?.asked === e.id, onclick: () => void text?.reopenWith(e.id) }))
        ]
    });
    const save_with_item = (): MenuButtonItem => ({
        id: 'save_with',
        label: t('Save with Encoding'),
        icon: 'lucide:file-down',
        disabled: !text,
        children: encodings.list.map((e) => ({ id: e.id, label: t.engine(e.label), checked: text?.encoding === e.id, onclick: () => void save_with(e.id) }))
    });
    /** The header's: the short name, Windows-1252 rather than Western (Windows-1252). */
    const encoding_name = $derived(text ? (/\(([^)]+)\)$/.exec(encodingLabel(text.encoding))?.[1] ?? encodingLabel(text.encoding)) : '');

    const text_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New'), icon: 'lucide:file-plus', keys: t('Alt+N', null, 'key'), onclick: () => show(newText()) },
        { id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: ask_open },
        { id: 'reload', label: t('Reload'), icon: 'lucide:refresh-cw', disabled: !text?.path, description: tip('Read the file again, dropping unsaved changes'), onclick: () => void text?.reload() },
        reopen_item(),
        { id: 'save', label: t('Save'), icon: 'lucide:save', keys: t('Ctrl+S', null, 'key'), separator: true, disabled: !text, onclick: () => void save() },
        { id: 'save_as', label: t('Save As…'), icon: 'lucide:save-all', keys: t('Shift+Ctrl+Alt+S', null, 'key'), disabled: !text, onclick: ask_save_as },
        save_with_item(),
        { id: 'document', label: t('Save as Document…'), icon: 'lucide:file-output', disabled: !canSaveAsDocument(text, named), description: tip('Write this Markdown as a Word or LibreOffice document, or back into the one it was made from, in that document’s styles'), onclick: () => text && void writingFor(text, named).then((w) => (writing = w)) },
        { id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !text, onclick: () => close() }
    ];

    let body: HTMLDivElement | undefined = $state();

    const view = $derived(viewFor(area));
    /** The modes the text has: Markdown's and a Fountain script's three. */
    const modes = $derived(modesOf(text?.name));
    const mode = $derived(shownMode(area, text?.name));

    const view_items = (): MenuButtonItem[] => [
        { id: 'outline', label: t('Outline'), keys: t('T', null, 'key'), checked: !!space.outline, onclick: toggle_outline },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'pin', label: t('Keep This Text Here'), icon: 'lucide:pin', checked: !!space.pinned, disabled: !text && !space.pinned, description: tip('Opening a file elsewhere leaves this area as it is'), onclick: () => (space.pinned = !space.pinned) },
        { id: 'lines', label: t('Line Numbers'), checked: !!view.line_numbers, onclick: () => setView(area, 'line_numbers', !view.line_numbers) },
        { id: 'wrap', label: t('Word Wrap'), checked: !!view.wrap, onclick: () => setView(area, 'wrap', !view.wrap) },
        ...modeChoices().map((m, i) => ({
            id: m.value,
            label: m.label,
            icon: m.icon,
            keys: m.value === 'reading' ? t('Ctrl+E', null, 'key') : undefined,
            separator: i === 0,
            checked: mode === m.value,
            disabled: !modes.includes(m.value),
            description: modes.includes(m.value) ? m.description : tip('For Markdown and Fountain texts'),
            onclick: () => setMode(area, space, m.value)
        })),
        { id: 'scene_numbers', label: t('Number Scenes'), separator: true, checked: !!view.scene_numbers, disabled: !isFountain(text?.name), description: isFountain(text?.name) ? tip('Each scene’s number in both margins in Reading, and before it in the outline; a number written on a heading (#1A#) is kept') : tip('For Fountain scripts'), onclick: () => setView(area, 'scene_numbers', !view.scene_numbers) },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    // The text browser: Blender's ID selector for texts, as a mega menu.
    const browse_menu = () => textBrowser(space.text, show, (txt) => void save(txt), close);

    // ── Keys ─────────────────────────────────────────────────────────────────

    function in_editor(target: EventTarget | null): boolean {
        const el = target as HTMLElement | null;
        return !!el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
    }

    function keydown(e: KeyboardEvent) {
        // The CodeEditor handles its own keys and marks them handled.
        if (layout.hovered !== area.id || closing || e.defaultPrevented) return;
        const key = e.key.toLowerCase();
        const mod = e.ctrlKey || e.metaKey;
        // Saving works while typing, as in Blender.
        if (mod && e.shiftKey && e.altKey && key === 's') {
            e.preventDefault();
            ask_save_as();
            return;
        }
        // Ctrl+S is the window's (saving.svelte.ts); Alt+S is Blender's Text Editor's.
        if (e.altKey && !mod && key === 's') {
            e.preventDefault();
            void save();
            return;
        }
        if (e.altKey && !mod && key === 'n') {
            e.preventDefault();
            show(newText());
            return;
        }
        // Obsidian's: between editing and Reading.
        if (mod && !e.altKey && !e.shiftKey && key === 'e' && modes.includes('reading')) {
            e.preventDefault();
            toggleReading(area, space);
            return;
        }
        if (e.altKey && !mod && key === 'o') {
            e.preventDefault();
            ask_open();
            return;
        }
        if (in_editor(e.target) || mod || e.altKey || e.shiftKey) return;
        if (key === 'n') space.sidebar = !space.sidebar;
        else if (key === 't') toggle_outline();
        else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'text', label: t('Text'), items: text_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:file-text"
            noun={t('text')}
            heading={t('Texts')}
            browser={browse_menu}
            name={text?.name}
            tooltip={text ? (text.path ?? tip('Not saved yet')) : undefined}
            dirty={text?.dirty}
            onsave={() => void save()}
            onnew={() => show(newText())}
            onopen={ask_open}
            open_title={tip('Open a file')}
            onclose={() => close()}
            pin={{ pinned: !!space.pinned, disabled: !text && !space.pinned, onclick: () => (space.pinned = !space.pinned), label: t('Keep this text here'), tooltip: space.pinned ? tip('Kept here: opening a file elsewhere leaves this area') : tip('Keep this text here, whatever file is opened elsewhere') }}
        />
    {/snippet}
    {#snippet right()}
        {#if modes.length}
            <SegmentedControl
                compact icon_only
                options={modeChoices().filter((m) => modes.includes(m.value)).map((m) => ({ value: m.value, label: m.label, icon: m.icon }))}
                value={mode}
                onchange={(v) => setMode(area, space, v as MarkdownMode)}
            />
        {/if}
        {#if text}
            <!-- Dictation into the text (docs/editors/window/status-bar.md#dictation), which
                 Reading can't take. -->
            <DictateButton field={() => body?.querySelector('.cm-content')} disabled={mode === 'reading'} />
            <MenuButton size="xs" compact label={encoding_name} tooltip={tip('Encoding: {name}', { name: encodingLabel(text.encoding) })} heading={t('Encoding')} items={() => [reopen_item(), save_with_item()]} />
        {/if}
        <HeaderToggles
            toolbar={{ shown: !!space.outline, onclick: toggle_outline, label: t('Outline'), tooltip: tip('Outline ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="te" bind:this={body} class:is-dropping={dropping} role="presentation" ondragovercapture={dragover} ondragleave={() => (dropping = false)} ondropcapture={(e) => void drop(e)}>
    {#if space.outline}
        <EditorToolbar {area} width="15rem" label={t('Outline')} onclose={toggle_outline}>
            <Outline entries={outline.entries} at={outline.at} ongo={(i) => outline.go(i)} empty={outline_empty} aria_label={t('Outline')} />
        </EditorToolbar>
    {/if}

    <TextBody {area} {text} {outline} onsave={() => void save()} onnew={() => show(newText())} onopen={ask_open} />

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'text', label: t('Text'), icon: 'lucide:file-text' }]} onclose={() => (space.sidebar = false)} width="16rem">
            {#if text}
                <TextSidebar {text} />
            {:else}
                <div class="esb-empty">{t('No text open.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

{#if writing}
    <SaveAsDocument {writing} onclose={() => (writing = null)} />
{/if}

{#if closing}
    {@const txt = closing}
    <ConfirmDialog
        open
        title={t('Close “{name}” without saving?', { name: txt.name })}
        description={tip('Its unsaved changes are lost.')}
        variant="danger"
        confirm_label={t('Close')}
        onconfirm={() => really_close(txt)}
        oncancel={() => (closing = null)}
        onclose={() => (closing = null)}
    />
{/if}

<style>

    .te {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .te.is-dropping {
        outline:        var(--border-width-md) dashed var(--colour-accent);
        outline-offset: calc(-1 * var(--border-width-md));
    }

</style>
