<!-- The Spreadsheet editor (docs/editors/spreadsheet.md), after LibreOffice Calc: a spreadsheet file
     viewed and edited, each change through the engine (`sheet-edits.ts`), the Edit and Sheet menus
     and the right-click's items in `sheet-menus.ts`. The header picks the file (Open through the file dialog, the ones opened this
     session in its browser), with Save As a Copy and Reload; the formula bar is the selected
     cell's name and contents (`FormulaBar.svelte`); the body the sheet's cells (`SheetGrid.svelte`),
     its sheets as tabs below; the sidebar (N) the workbook (`SpreadsheetSidebar.svelte`). The
     state is a `SheetView` per area. Spreadsheets dropped from a File Browser open here. -->
<script lang="ts">

    import { flushSync, untrack } from 'svelte';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { onDataChange, report } from '#lib/app/engine.svelte.ts';
    import { setView, viewFor } from '#lib/app/interface.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { openedFiles } from '#lib/app/browser-entries.ts';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Tabs from '#lib/components/Tabs.svelte';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { baseName, copyFile, failed, FILE_DRAG_TYPE, parent, canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
    import FormulaBar from './FormulaBar.svelte';
    import SheetGrid from './SheetGrid.svelte';
    import SpreadsheetSidebar from './SpreadsheetSidebar.svelte';
    import { copy, cut, paste } from './sheet-clipboard.ts';
    import { changes, clear, deleteLines, insertLines, newSpreadsheet, shifts } from './sheet-edits.ts';
    import { editCell, editItems, lineItems, sheetItems } from './sheet-menus.ts';
    import { SheetView } from './sheet-view.svelte.ts';
    import { isSpreadsheet, opened, showIn, SPREADSHEET_TYPES } from './sheets.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const view = new SheetView(area);
    const space = view.space;
    const meta = $derived(view.meta);
    const name = $derived(space.path ? baseName(space.path) : undefined);
    const show_formulas = $derived(!!viewFor(area).formulas);

    // Another file or sheet: read it from the start.
    $effect(() => {
        void space.path;
        void space.sheet;
        untrack(() => view.reload());
    });

    $effect(() => onDataChange((c) => view.changed(c)));

    // Its file, watched for changes made outside JIG, which `changed` follows.
    $effect(() => watchShown(space.path ? [space.path] : []));

    const EXTENSIONS = SPREADSHEET_TYPES.map((x) => `.${x}`);

    function ask_open() {
        chooseFile({
            title: t('Open Spreadsheet'),
            action: t('Open'),
            action_icon: 'lucide:folder-open',
            mode: 'open',
            extensions: EXTENSIONS,
            start: (space.path && parent(space.path)) || undefined,
            onpick: (path) => showIn(area, path)
        });
    }

    /** New Spreadsheet: an empty workbook where the file dialog says, shown once it's made. */
    function ask_new() {
        chooseFile({
            title: t('New Spreadsheet'),
            action: t('Create'),
            action_icon: 'lucide:plus',
            mode: 'save',
            name: 'spreadsheet.xlsx',
            extensions: ['.xlsx', '.ods'],
            extension: '.xlsx',
            start: (space.path && parent(space.path)) || undefined,
            onpick: async (path) => {
                const made = await newSpreadsheet(path);
                if (made) showIn(area, made);
            }
        });
    }

    /** Save As a Copy: the file copied where the dialog says; this one stays shown. */
    function ask_copy() {
        const path = space.path;
        if (!path) return;
        chooseFile({
            title: t('Save a Copy of “{name}”', { name: baseName(path) }),
            action: t('Save'),
            action_icon: 'lucide:save-all',
            mode: 'save',
            extensions: [`.${path.split('.').pop()?.toLowerCase() ?? ''}`],
            name: baseName(path),
            start: parent(path) || undefined,
            onpick: async (to) => {
                try {
                    await copyFile(path, parent(to) ?? '', baseName(to));
                    report('info', rpt('Saved a copy as {name}.', { name: baseName(to) }), {}, 3000);
                } catch (e) {
                    failed(e, (error) => rpt("Couldn't save a copy: {error}", { error }));
                }
            }
        });
    }

    function close() {
        space.path = null;
        space.sheet = '';
        space.cell = [0, 0];
    }

    function show_sheet(sheet: string) {
        if (sheet === meta?.sheet) return;
        space.sheet = sheet;
        space.cell = [0, 0];
    }

    const file_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New…'), icon: 'lucide:file-plus', description: tip('An empty spreadsheet, saved where you choose'), onclick: ask_new },
        { id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: ask_open },
        { id: 'reload', label: t('Reload'), icon: 'lucide:refresh-cw', keys: t('Alt+R', null, 'key'), disabled: !space.path, description: tip('Read the file again'), onclick: () => view.reload(true) },
        { id: 'copy', label: t('Save a Copy…'), icon: 'lucide:save-all', separator: true, disabled: !space.path, onclick: ask_copy },
        ...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', disabled: !space.path, onclick: () => space.path && void showInFileBrowser(space.path, false) }] : []),
        { id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !space.path, onclick: close }
    ];

    const view_items = (): MenuButtonItem[] => [
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        {
            id: 'formulas',
            label: t('Formulas'),
            keys: t('Ctrl+`', null, 'key'),
            checked: show_formulas,
            description: tip('Show each formula as written in place of its value'),
            onclick: () => setView(area, 'formulas', !show_formulas)
        },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    const sheet_items = (): MenuButtonItem[] => [
        ...lineItems(view, 'row'),
        ...lineItems(view, 'column').map((item, i) => (i ? item : { ...item, separator: true })),
        ...sheetItems(view).map((item, i) => (i ? item : { ...item, separator: true })),
        ...(meta?.sheets ?? []).map((s, i) => ({
            section: i === 0 ? t('Sheets') : undefined,
            id: `sheet-${i}`,
            label: s.name,
            icon: s.hidden ? 'lucide:eye-off' : 'lucide:sheet',
            checked: s.name === meta?.sheet,
            disabled: s.chart,
            onclick: () => show_sheet(s.name)
        }))
    ];

    /** A sheet's tab right-clicked: that sheet shown, and what can be done to it. */
    function tab_menu(e: MouseEvent) {
        e.preventDefault();
        const tab = (e.target as HTMLElement).closest('[role="tab"]');
        const name = tab?.textContent?.trim();
        if (name && meta?.sheets.some((s) => s.name === name)) show_sheet(name);
        openContextMenu(e.clientX, e.clientY, sheetItems(view));
    }

    // The header's browser: the spreadsheets opened this session.
    const browse_menu = () => openedFiles(opened.paths, {
        icon: 'lucide:file-spreadsheet',
        shown: space.path,
        show: (p) => showIn(area, p),
        context: (p) => (canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', onclick: () => void showInFileBrowser(p, false) }] : []),
        empty: t('No spreadsheets opened'),
        create: [{ id: 'new', label: t('New Spreadsheet'), icon: 'lucide:file-plus', description: tip('An empty spreadsheet, saved where you choose'), onclick: ask_new }]
    });

    // ── Keys ─────────────────────────────────────────────────────────────────

    function in_field(target: EventTarget | null): boolean {
        const el = target as HTMLElement | null;
        return !!el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
    }

    const ARROWS: Record<string, [number, number]> = { arrowup: [-1, 0], arrowdown: [1, 0], arrowleft: [0, -1], arrowright: [0, 1] };

    /** A key that begins a composition rather than giving a character. */
    const composing = (e: KeyboardEvent) => e.key === 'Dead' || e.key === 'Process' || e.isComposing || e.keyCode === 229;

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || e.defaultPrevented || in_field(e.target)) return;
        const key = e.key.toLowerCase();
        const mod = e.ctrlKey || e.metaKey;
        const shift = e.shiftKey;
        const editable = changes(space.path);
        let done = true;
        if (e.altKey && !mod && key === 'o') ask_open();
        else if (e.altKey && !mod && key === 'r') view.reload(true);
        else if (e.altKey) done = false;
        else if (mod && e.key === '`') setView(area, 'formulas', !show_formulas);
        else if (!space.path) done = false;
        else if (ARROWS[key]) {
            const [dr, dc] = ARROWS[key];
            if (mod) view.edge(dr, dc, shift);
            else view.move(dr, dc, shift);
        } else if (key === 'tab') view.move(0, shift ? -1 : 1);
        else if (key === 'enter') view.move(shift ? -1 : 1, 0);
        else if (key === 'pagedown' && !mod) view.move(view.page, 0, shift);
        else if (key === 'pageup' && !mod) view.move(-view.page, 0, shift);
        else if (key === 'home') view.go(mod ? 0 : space.cell[0], 0, shift);
        else if (key === 'end' && mod) view.end(shift);
        else if (mod && key === 'a') view.selectAll();
        else if (mod && key === 'c') void copy(view);
        else if (mod && key === 'x' && editable) void cut(view);
        else if (mod && key === 'v') done = false; // the browser's paste event, below
        else if (mod && (e.key === '+' || e.key === '=') && shifts(space.path)) void insertLines(view, view.selection.lines === 'column' ? 'column' : 'row', false);
        else if (mod && e.key === '-' && shifts(space.path)) void deleteLines(view, view.selection.lines === 'column' ? 'column' : 'row');
        else if (mod) done = false;
        else if ((key === 'delete' || key === 'backspace') && editable) void clear(view);
        else if (key === 'f2' && editable) editCell(view);
        // A file JIG can't change keeps N for the sidebar; one it can takes every letter typed.
        else if (key === 'n' && !shift && !editable) space.sidebar = !space.sidebar;
        else if (editable && [...e.key].length === 1) {
            const [r, c] = space.cell;
            view.editing = { r, c, text: e.key, replacing: true };
        } else if (editable && composing(e)) {
            // A dead key, an input method or an emoji picker starts no character of its own: the
            // field is opened and focused now, empty, and the browser delivers what's composed
            // to it (QA-43).
            const [r, c] = space.cell;
            view.editing = { r, c, text: '', replacing: true };
            flushSync();
            done = false;
        } else done = false;
        if (done) e.preventDefault();
    }

    /** Ctrl+V: what's on the clipboard pasted, as the browser hands it over. */
    function pasted(e: ClipboardEvent) {
        if (layout.hovered !== area.id || in_field(e.target) || !changes(space.path)) return;
        const text = e.clipboardData?.getData('text/plain');
        if (!text) return;
        e.preventDefault();
        void paste(view, text);
    }

    // ── Dropping files from a File Browser ───────────────────────────────────

    let dropping = $state(false);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        dropping = true;
    }

    /** The first spreadsheet dropped is shown; the rest are said not to be. */
    function drop(e: DragEvent) {
        dropping = false;
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        const paths = JSON.parse(e.dataTransfer.getData(FILE_DRAG_TYPE) || '[]') as string[];
        const sheet = paths.find((p) => isSpreadsheet({ kind: 'file', extension: p.split('.').pop() ?? '' }));
        if (sheet) showIn(area, sheet);
        else report('info', rpt('Only spreadsheets open here: XLSX, XLSM, XLSB, XLS or ODS.'), {}, 3000);
    }

</script>

<svelte:window onkeydown={keydown} onpaste={pasted} />

<AreaHeader {area} menus={() => [{ id: 'spreadsheet', label: t('Spreadsheet'), items: file_items }, { id: 'edit', label: t('Edit'), items: () => editItems(view) }, { id: 'sheet', label: t('Sheet'), items: sheet_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:sheet"
            noun={t('spreadsheet')}
            heading={t('Spreadsheets')}
            browser={browse_menu}
            {name}
            tooltip={space.path ?? undefined}
            onnew={ask_new}
            new_title={tip('New spreadsheet')}
            onopen={ask_open}
            open_title={tip('Open a spreadsheet')}
            onclose={space.path ? close : undefined}
        />
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="se" class:is-dropping={dropping} role="presentation" ondragover={dragover} ondragleave={() => (dropping = false)} ondrop={drop}>
    <div class="se-main">
        {#if !space.path}
            <div class="se-empty">
                <EmptyState icon="lucide:sheet" title={t('No spreadsheet open')} description={tip('Open an XLSX, XLSM, XLSB, XLS or ODS file, or drop one here from a File Browser.')}>
                    {#snippet actions()}
                        <Button size="sm" icon="lucide:plus" onclick={ask_new}>{t('New…')}</Button>
                        <Button size="sm" variant="outline" icon="lucide:folder-open" onclick={ask_open}>{t('Open…')}</Button>
                    {/snippet}
                </EmptyState>
            </div>
        {:else if view.error && !meta}
            <div class="se-empty">
                <EmptyState icon="lucide:triangle-alert" title={t('Couldn’t show this spreadsheet')} description={view.error}>
                    {#snippet actions()}
                        <Button size="sm" icon="lucide:refresh-cw" onclick={() => view.reload()}>{t('Try Again')}</Button>
                    {/snippet}
                </EmptyState>
            </div>
        {:else}
            <FormulaBar {view} />
            <SheetGrid {view} formulas={show_formulas} />
            {#if meta}
                <div class="se-tabs" role="presentation" oncontextmenu={tab_menu}>
                    <Tabs
                        value={meta.sheet}
                        items={meta.sheets.filter((s) => !s.hidden).map((s) => ({ value: s.name, label: s.name, disabled: s.chart }))}
                        onchange={show_sheet}
                    />
                </div>
            {/if}
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'spreadsheet', label: t('Spreadsheet'), icon: 'lucide:sheet' }]} onclose={() => (space.sidebar = false)} width="16rem">
            <SpreadsheetSidebar {view} onsheet={show_sheet} />
        </EditorSidebar>
    {/if}
</div>

<style>

    .se {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .se.is-dropping {
        outline:        var(--border-width-md) dashed var(--colour-accent);
        outline-offset: calc(-1 * var(--border-width-md));
    }

    .se-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .se-empty {
        display:         flex;
        flex:            1;
        align-items:     center;
        justify-content: center;
    }

    .se-tabs {
        flex:            none;
        overflow-x:      auto;
        padding:         var(--space-xs) var(--space-sm);
        border-block-start: var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
