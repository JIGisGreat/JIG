<!-- Blender's File Browser (docs/editors/file-browser/README.md), for the files workflows work
     with: the engine's filesystem, not the browser's. Places on the left (T), the folder's files in
     the middle, the selected file's details and preview on the right (N). Double-click a folder to
     enter it, a text file to open it in a Text Editor. Drag files onto a folder to move them, onto
     a node editor to add a Load File node; drop files from your computer to upload them. The Tree
     display is the list with the folders opening in place (the arrow, or Right and Left). With
     `dialog` it's Blender's file dialog (file-dialog.svelte.ts): a file name bar at the bottom, and
     the request's options in the sidebar. Its state is a Browser (browser.svelte.ts). -->
<script lang="ts">
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { tick, untrack } from 'svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PopupMenu from '#lib/components/PopupMenu.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import ThumbnailSize from '#lib/app/ThumbnailSize.svelte';
    import { onDataChange } from '#lib/app/engine.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { filtersInHeader, setView } from '#lib/app/interface.svelte.ts';
    import { boxSelect } from '#lib/app/select-many.ts';
    import { Browser, type FileSpace } from './browser.svelte.ts';
    import type { FileDialogRequest } from './file-dialog.svelte.ts';
    import { keydown, menuItems, pickItem, viewItems } from './file-menus.ts';
    import { countLabel, dragover, drop, newFolder } from './file-ops.ts';
    import { toggleVoiceNote, voiceNote } from '#lib/app/voice-note.svelte.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import FileGrid from './FileGrid.svelte';
    import FileList from './FileList.svelte';
    import FileSidebar from './FileSidebar.svelte';
    import DeleteDialog from './DeleteDialog.svelte';
    import PassphraseDialog from './PassphraseDialog.svelte';
    import PathField from './PathField.svelte';
    import PlacesPanel from './PlacesPanel.svelte';
    import TrashList from './TrashList.svelte';
    import { parent, sniffText } from './files.svelte.ts';
    import { working } from './trash.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        /** Shown as a file dialog for this request. */
        dialog?: FileDialogRequest;
        /** The dialog is done, picked or cancelled. */
        ondone?: () => void;
    }

    let { area, dialog, ondone }: Props = $props();

    // The area never changes: Area.svelte remakes its editor per area, and FileDialog per request.
    // svelte-ignore state_referenced_locally
    const b = new Browser(area, () => ({ dialog, ondone }));
    const { space } = b;
    const phone = $derived(onPhone());
    // Showing JIG's trash (docs/editors/file-browser/trash.md#in-the-file-browser).
    const in_trash = $derived(!!space.trash && !dialog && !onWall());

    $effect(() => {
        void space.path;
        void b.hidden;
        void b.load();
    });

    // A dialog that filters by what a file reads as (the Text Editor's Open) asks the engine about
    // the files whose extension is unknown, listed with no type.
    $effect(() => {
        if (b.dialog?.accept) void sniffText(b.entries);
    });

    // Changes made anywhere (this tab, a workflow, another tab) that touch this folder, or one
    // open in the tree.
    $effect(() =>
        onDataChange((c) => {
            if (c.what === '*' || (c.what === 'files' && b.folder && c.paths?.includes(b.folder.path))) void b.relist();
            else if (c.what === 'files') for (const p of c.paths ?? []) if (b.inside.has(p)) void b.listInside(p);
        })
    );

    // What it shows, watched for changes made outside JIG, which are announced as above: the
    // folder asked for, as it's listed, so little happens between the two unheard.
    $effect(() => watchShown(space.path ? [space.path, ...b.inside.keys()] : []));

    // Switching to the tree lists what's open in it.
    $effect(() => {
        if (b.tree) untrack(() => b.listTree());
    });

    // Picking a folder: going into one leaves nothing chosen, so the action picks it.
    $effect(() => {
        void space.path;
        if (dialog?.mode === 'folder') b.file_name = '';
    });

    // As Blender's, a format picked in a save's sidebar gives the typed name its extension.
    let extension = untrack(() => dialog?.extension);
    $effect(() => {
        const to = dialog?.extension;
        if (dialog?.mode !== 'save' || !to || to === extension) return;
        untrack(() => {
            const name = b.file_name.trim();
            const had = [extension, ...(dialog.extensions ?? [])].find((x) => x && name.toLowerCase().endsWith(x));
            b.file_name = (had ? name.slice(0, -had.length) : name) + to;
            extension = to;
        });
    });

    // The name field takes the keys as soon as it appears, with the name before the extension
    // selected, as file managers do.
    $effect(() => {
        const path = b.renaming;
        if (!path) return;
        void tick().then(() => {
            const input = document.querySelector<HTMLInputElement>(`[data-area="${area.id}"] [data-path="${CSS.escape(path)}"] input`);
            if (!input) return;
            input.focus();
            const dot = input.value.lastIndexOf('.');
            input.setSelectionRange(0, dot > 0 ? dot : input.value.length);
        });
    });

    const box = boxSelect('data-path', () => space.selected, (keys) => {
        space.selected = keys;
    });

    function name_key(e: KeyboardEvent) {
        // Esc isn't kept from the dialog round it, which closes on one nothing else used.
        if (e.key !== 'Escape') e.stopPropagation();
        if (e.key === 'Enter') {
            e.preventDefault();
            void b.confirm();
        }
    }

    const DISPLAYS = $derived([
        { value: 'list', label: t('List'), icon: 'lucide:list' }, { value: 'tree', label: t('Tree'), icon: 'lucide:list-tree' },
        { value: 'grid', label: t('Thumbnails'), icon: 'lucide:layout-grid' }
    ]);

    const SHOW: { value: FileSpace['show']; label: string }[] = $derived([
        { value: 'all', label: t('Everything') }, { value: 'files', label: t('Files') }, { value: 'folders', label: t('Folders') }
    ]);

</script>

<svelte:window onkeydown={(e) => keydown(b, e)} />

<AreaHeader {area} fixed={!!dialog} menus={() => [{ id: 'view', label: t('View'), items: () => viewItems(b) }]}>
    {#snippet left()}
        <div class="fb-nav">
            {#if !onWall()}
                <Button size="xs" compact variant="ghost" icon="lucide:folder-plus" aria_label={t('New Folder')} tooltip={tip('New Folder ({key})', { key: t('I', null, 'key') })} disabled={!b.folder} onclick={() => void newFolder(b)} />
            {/if}
            <Button size="xs" compact variant="ghost" icon="lucide:arrow-left" aria_label={t('Back')} tooltip={tip('Back ({key})', { key: t('Alt+Left', null, 'key') })} disabled={!space.back.length} onclick={() => b.back()} />
            <Button size="xs" compact variant="ghost" icon="lucide:arrow-right" aria_label={t('Forward')} tooltip={tip('Forward ({key})', { key: t('Alt+Right', null, 'key') })} disabled={!space.forward.length} onclick={() => b.forward()} />
            <Button size="xs" compact variant="ghost" icon="lucide:arrow-up" aria_label={t('Parent folder')} tooltip={tip('Parent folder ({key})', { key: t('Backspace', null, 'key') })} disabled={!space.path || !parent(space.path)} onclick={() => b.up()} />
            <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Refresh')} tooltip={tip('Refresh ({key})', { key: t('R', null, 'key') })} onclick={() => void b.load()} />
        </div>
    {/snippet}
    {#snippet centre()}
        {#if in_trash}
            <div class="fb-trash">{t('Trash')}</div>
        {:else}
            <PathField {b} />
        {/if}
        <SearchInput compact aria_label={t('Search this folder')} bind:value={space.query} />
        <FilterButton inline={filtersInHeader(area)} active={space.show !== 'all'} label={SHOW.find((s) => s.value === space.show)?.label} onreset={() => (space.show = 'all')}>
            {#if dialog?.mode !== 'folder'}
                <SegmentedControl compact options={SHOW} value={space.show} onchange={(v) => (space.show = v as FileSpace['show'])} />
            {/if}
            <Switch compact label={t('Hidden Files')} checked={b.hidden} onchange={(c) => setView(area, 'hidden', c)} />
        </FilterButton>
    {/snippet}
    {#snippet right()}
        {#if b.view.display === 'grid'}
            <ThumbnailSize {area} />
        {/if}
        <SegmentedControl compact icon_only options={DISPLAYS} value={b.view.display as string} onchange={(v) => setView(area, 'display', v)} />
        <!-- A wall display's File Browser only browses
             (docs/editors/dashboard/wall-display.md#editors-on-a-wall). -->
        {#if !dialog && !onWall()}
            <Button size="xs" compact variant={voiceNote.phase === 'recording' && voiceNote.folder === b.folder?.path ? 'solid' : 'ghost'} icon="lucide:mic"
                aria_label={voiceNote.phase === 'recording' ? t('Stop and save the voice note') : t('Record a voice note')}
                tooltip={voiceNote.phase === 'recording' ? tip('Stop and save the voice note') : tip('Record a voice note here, its words saved beside it')}
                disabled={!b.folder || voiceNote.phase === 'starting' || voiceNote.phase === 'saving'} onclick={() => void toggleVoiceNote(b.folder?.path)} />
        {/if}
        <HeaderToggles
            toolbar={{ shown: b.places, onclick: () => (b.places = !b.places), label: t('Places'), tooltip: tip('Places ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: b.sidebar, onclick: () => (b.sidebar = !b.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="fb" class:fb--phone={phone}>
    {#if b.places}
        <EditorToolbar {area} width="12rem" label={t('Places')} onclose={() => (b.places = false)}>
            <PlacesPanel current={space.path} trash={in_trash} ontrash={dialog || onWall() ? undefined : () => { space.trash = true; if (phone) b.places = false; }} onpick={(path) => { b.go(path); if (phone) b.places = false; }} />
        </EditorToolbar>
    {/if}

    <div
        class="fb-main nowheel"
        class:fb-main--drop={b.drop_target === space.path}
        role="presentation"
        {@attach box}
        onclick={(e) => { if (e.target === e.currentTarget) space.selected = []; }}
        oncontextmenu={(e) => { if (e.target === e.currentTarget) b.openMenu(e, null); }}
        ondragover={(e) => dragover(b, e, space.path)}
        ondragleave={(e) => { if (e.target === e.currentTarget) b.drop_target = null; }}
        ondrop={(e) => drop(b, e, space.path)}
    >
        {#if in_trash}
            <TrashList {b} />
        {:else if b.error}
            <div class="fb-empty">
                <Icon icon="lucide:folder-x" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{b.error}</div>
                {#if space.back.length}<Button size="sm" variant="outline" onclick={() => b.back()}>{t('Back')}</Button>{/if}
            </div>
        {:else if !b.shown.length && !b.loading}
            <div class="fb-empty" role="presentation">
                <Icon icon="lucide:folder" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{space.query.trim() ? t('Nothing matches.') : !b.entries.length ? t('This folder is empty.') : dialog?.mode === 'folder' ? t('No folders in here.') : dialog?.accept || dialog?.extensions ? t('No files here that this can use.') : t('Nothing to show with this filter.')}</div>
                {#if b.at_files && !b.entries.length}
                    <div class="fb-hint">{t("This is Home, JIG's files folder: relative paths in file nodes start here. Drop files from your computer to add them.")}</div>
                {/if}
            </div>
        {:else if b.view.display !== 'grid'}
            <FileList {b} />
        {:else}
            <FileGrid {b} />
        {/if}
        {#if b.reading || working.of === b}
            <!-- A slow deletion, or a big folder's rest (docs/editors/file-browser/browsing.md#big-folders). -->
            <div class="fb-reading" role="status">{working.of === b ? working.say : t('Listed {n} of {total}…', { n: b.entries.length.toLocaleString(locale()), total: b.total.toLocaleString(locale()) })}</div>
        {/if}
    </div>

    {#if in_trash}
        <!-- The trash's items have no sidebar of their own. -->
    {:else if b.sidebar && dialog?.options}
        <div class="fb-options win-chrome">{@render dialog.options()}</div>
    {:else if b.sidebar && !dialog}
        <EditorSidebar {area} tabs={[{ value: 'file', label: t('File'), icon: 'lucide:file' }]} onclose={() => (b.sidebar = false)} width="16rem">
            <FileSidebar entry={b.active} folder={b.folder} count={b.selected_entries.length} onopen={(entry) => b.open(entry)} />
        </EditorSidebar>
    {:else if b.sidebar}
        <div class="fb-options win-chrome"><FileSidebar entry={b.active} folder={b.folder} count={b.selected_entries.length} onopen={(entry) => b.open(entry)} /></div>
    {/if}
</div>

{#if dialog}
    <div class="fb-bar">
        <div class="fb-bar-name" data-tooltip={b.replaces ? tip('A file with this name is here: saving replaces it.') : undefined}>
            <TextField
                compact
                caret={dialog.mode === 'save'}
                aria_label={t('File name')}
                placeholder={dialog.mode === 'save' ? t('File name') : dialog.mode === 'folder' ? t('This folder, or choose one') : dialog.folders ? t('Choose a file, or none for this folder') : t('Choose a file')}
                bind:value={b.file_name}
                error={b.replaces ? t('Replaces the file that’s here') : undefined}
                onkeydown={name_key}
            />
        </div>
        <Button size="sm" compact variant="ghost" onclick={() => b.cancel()}>{t('Cancel')}</Button>
        <Button size="sm" compact icon={dialog.action_icon} disabled={!b.can_pick} onclick={() => void b.confirm()}>{dialog.action}</Button>
    </div>
{/if}

{#if b.menu}
    <PopupMenu
        compact
        title={b.menu.entry ? (space.selected.length > 1 ? countLabel(space.selected.length) : b.menu.entry.name) : (b.folder?.name ?? t('Folder'))}
        x={b.menu.x}
        y={b.menu.y}
        items={menuItems(b, b.menu.entry)}
        onpick={(item) => pickItem(b, item)}
        onclose={() => (b.menu = null)}
    />
{/if}

{#if b.confirm_delete}
    <DeleteDialog {b} />
{/if}

{#if b.confirm_replace}
    {@const r = b.confirm_replace}
    <ConfirmDialog
        open
        title={r.title}
        description={r.description}
        variant="danger"
        confirm_label={t('Replace')}
        onconfirm={() => { const run = r.run; b.confirm_replace = null; void run(); }}
        oncancel={() => (b.confirm_replace = null)}
        onclose={() => (b.confirm_replace = null)}
    />
{/if}

{#if b.secret}
    <PassphraseDialog {b} mode={b.secret.mode} path={b.secret.path} />
{/if}

<style>
    .fb-trash { padding-inline: var(--space-xs); font-weight: var(--font-weight-semibold); }

    .fb-reading {
        position:      sticky;
        bottom:        0;
        padding:       var(--space-2xs) var(--space-sm);
        background:    var(--colour-bg-surface);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
        border:        1px solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        width:         fit-content;
        margin-inline: auto;
    }

    .fb {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .fb-nav {
        display: flex;
        gap:     0;
    }

    .fb-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-2xs);
    }

    .fb-main--drop { box-shadow: inset 0 0 0 var(--border-width-md) var(--colour-primary); }

    .fb-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-2xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .fb-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    /* As a file dialog */

    /* On a phone the dialog's sidebar is the whole row while it's open, the list behind it
       (docs/editors/file-browser/file-dialog.md#on-a-phone). */
    .fb--phone > .fb-options {
        flex:  1;
        width: auto;
        border-inline-start: none;
    }

    .fb--phone:has(> .fb-options) > .fb-main { display: none; }

    .fb-options {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          16rem;
        flex-shrink:    0;
        padding:        var(--space-sm);
        overflow-y:     auto;
        border-inline-start:    var(--border-width-sm) solid var(--colour-border-default);
        font-size:      var(--font-size-xs);
    }

    .fb-bar {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-xs);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .fb-bar-name {
        flex:      1;
        min-width: 0;
    }

</style>
