<!-- The Prompts editor (docs/editors/prompts.md), laid out like the Skills editor: every prompt in a
     list (T), filed in folders (catalogues, `FolderTree.svelte`); the selected one's name,
     description, template (the rest of its file, in the CodeEditor, saved with Ctrl+S or once
     typing settles), its variables and a Try form that fills it in the body; its catalogue, tags,
     size and the workflows and agents that use it in the sidebar (N). The list is `PromptList.svelte`
     and the body `PromptBody.svelte`. -->
<script lang="ts">

    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { cataloguedBrowser } from '#lib/app/browser-entries.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { setView, viewFor } from '#lib/app/interface.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { collectionItems } from '#lib/app/collections.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { Picking } from '#lib/app/picking.svelte.ts';
    import { nextAfter } from '#lib/app/select-many.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import FolderTree from '#lib/editors/assets/FolderTree.svelte';
    import { deleteResources, listSeveral, resourcesOf } from '#lib/editors/assets/several.ts';
    import type { Resource } from '#lib/editors/assets/resources.svelte.ts';
    import { FOLDER_WORDS, folderRows, loadEveryKind, moveToFolder, selectedFolder, shownKeys, usedCatalogues } from '#lib/editors/assets/folders.ts';
    import { createPrompt, deletePrompt, library, refreshLibrary, updatePrompt, type PromptAsset } from '#lib/editors/assets/library.svelte.ts';
    import { findDraft } from '#lib/app/drafts.svelte.ts';
    import { onSave } from '#lib/app/saving.svelte.ts';
    import { exportPrompt } from '#lib/app/exports.svelte.ts';
    import { promptsSpace } from '#lib/editors/agents/show.ts';
    import { openInTextEditor } from '#lib/editors/files/files.svelte.ts';
    import PromptBody from './PromptBody.svelte';
    import PromptList from './PromptList.svelte';
    import PromptSidebar from './PromptSidebar.svelte';
    import {
        draftVariables, duplicatePrompt, getPrompt, promptDraft, promptFields,
        type PromptDetail, type PromptFields
    } from './prompts.svelte.ts';
    import { matches } from '#lib/utils/search.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = promptsSpace(area);

    void refreshLibrary();
    loadEveryKind();

    const ICON = 'lucide:message-square-quote';

    const prompts = $derived([...library.prompts].sort((a, b) => a.name.localeCompare(b.name)));

    const shown = $derived(prompts.filter((p) => matches(space.query, p.name, p.description, ...p.tags)));

    /** Where it's filed: its draft's folder while that has unsaved changes. A clean draft can be
        stale, as changes made elsewhere go to the engine (`updatePrompt`). */
    const folderOf = (p: PromptAsset) => {
        const d = findDraft<PromptFields>(p.key);
        return d?.dirty ? d.doc.catalogue : (p.catalogue ?? null);
    };

    let tree: FolderTree | undefined = $state();
    // Apart, so opening a folder doesn't look through every kind again.
    const filled = $derived(space.all_folders ? null : usedCatalogues());
    const rows = $derived(folderRows(shown.map((p) => ({ key: p.key, catalogue: folderOf(p) })), space, !!space.query.trim(), filled));
    /** The prompts shown, in order: what Up and Down move through. */
    const order = $derived(shownKeys(rows));
    const byKey = $derived(new Map(prompts.map((p) => [p.key, p])));

    const selected = $derived(prompts.find((p) => p.key === space.selected) ?? (space.selected ? undefined : prompts[0]));
    /** Every prompt selected (`picking.chosen`), the one shown among them: what the actions take. */
    const picking = new Picking(space, () => order, select, () => selected?.key);

    // ── The selected prompt, as it's edited ──────────────────────────────────
    // A draft, saved by hand (docs/editors/window/saving-and-undo.md#saving): switching prompts
    // keeps it.

    let detail = $state<PromptDetail | null>(null);

    // Read again when it's chosen or changes (here or anywhere): the draft takes the engine's
    // version while it has nothing unsaved.
    $effect(() => {
        const p = selected;
        void p?.updated;
        if (!p) {
            detail = null;
            return;
        }
        void getPrompt(p.key).then((d) => {
            if (selected?.key !== p.key || !d) return;
            detail = d;
            const was = findDraft<PromptFields>(d.key);
            if (was) was.adopt(promptFields(d, d.template));
            else promptDraft(d);
        });
    });

    const draft = $derived(selected ? findDraft<PromptFields>(selected.key) : undefined);
    const doc = $derived(draft?.doc);
    const variables = $derived(doc ? draftVariables(doc) : (selected?.variables ?? []));

    $effect(() => onSave(area.id, () => void draft?.save()));

    function select(key: string) {
        if (key === selected?.key) return;
        draft?.settle();
        space.selected = key;
    }

    function set(change: Partial<PromptFields>, step = t('Change Prompt')) {
        draft?.change(change, step);
    }

    // ── Actions ──────────────────────────────────────────────────────────────

    /** A new prompt, in the selected folder. */
    async function add() {
        const folder = selectedFolder(space);
        const made = await createPrompt();
        if (!made) return;
        if (folder) await updatePrompt(made, { catalogue: folder }, t('Move to Folder'));
        space.folder = null;
        space.selected = made.key;
    }

    async function duplicate() {
        if (!doc) return;
        const made = await duplicatePrompt($state.snapshot(doc) as PromptFields);
        if (made) space.selected = made.key;
    }

    /** Deleting several, as the menu and the undo step name it. */
    const deleting = (n: number) => t(['Delete {n} Prompt', 'Delete {n} Prompts'], { n });

    let confirm = $state<PromptAsset | null>(null);
    /** Several to delete, asked about together. */
    let confirm_many = $state<Resource[]>([]);

    async function reallyDeleteMany() {
        const rs = confirm_many;
        confirm_many = [];
        const next = nextAfter(order, rs.map((r) => r.key));
        await deleteResources(rs, deleting);
        picking.clear();
        space.selected = next;
    }

    /** What's done to every one selected, while several are. */
    const several = (): MenuButtonItem[] => listSeveral(picking.chosen, deleting, (rs) => (confirm_many = rs));

    async function reallyDelete() {
        const p = confirm;
        confirm = null;
        if (!p) return;
        const i = order.indexOf(p.key);
        const next = order[i + 1] ?? order[i - 1];
        await deletePrompt(p);
        space.selected = next && next !== p.key ? next : null;
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    function row_items(p: PromptAsset | undefined): MenuButtonItem[] {
        return [
            { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', disabled: !p, onclick: () => void (p && (select(p.key), duplicate())) },
            { id: 'file', label: t('Open in Text Editor'), icon: 'lucide:file-text', description: tip('Its Markdown file, front matter and all'), disabled: !p, onclick: () => p && void openInTextEditor(p.path) },
            { id: 'export', label: t('Export…'), icon: 'lucide:file-up', description: tip('Its Markdown file, named after it, as last saved'), disabled: !p, onclick: () => p && exportPrompt(p) },
            { ...moveToFolder(p?.key ?? '', p ? folderOf(p) : null), separator: true, disabled: !p },
            ...(p ? collectionItems([p.key], []) : []),
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: !p, onclick: () => p && (confirm = p) }
        ];
    }

    const prompt_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Prompt'), icon: 'lucide:plus', onclick: () => void add() },
        { id: 'folder', label: t('New Folder'), icon: 'lucide:folder-plus', description: tip('Inside the selected folder'), onclick: () => void tree?.addFolder() },
        { id: 'save', label: t('Save'), icon: 'lucide:save', keys: t('Ctrl+S', null, 'key'), separator: true, disabled: !draft?.dirty, onclick: () => void draft?.save() },
        { id: 'revert', label: t('Revert'), icon: 'lucide:undo-dot', description: tip('Drop its unsaved changes'), disabled: !draft?.dirty, onclick: () => draft?.revert() },
        ...(picking.chosen.length > 1 ? several() : row_items(selected)).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
    ];

    /** Every prompt, as the list would show it with its folders open: a second way to switch. */
    const browse_menu = () => cataloguedBrowser(prompts, {
        icon: () => ICON,
        label: (p) => findDraft<PromptFields>(p.key)?.doc.name ?? p.name,
        hint: (p) => (findDraft(p.key)?.dirty ? t('unsaved') : undefined),
        shown: selected?.key,
        show: (p) => select(p.key),
        context: row_items,
        create: [{ id: 'new', label: t('New Prompt'), icon: 'lucide:plus', description: tip('An empty prompt'), onclick: () => void add() }]
    });

    const view = $derived(viewFor(area));

    const view_items = (): MenuButtonItem[] => [
        { id: 'list', label: t('List'), keys: t('T', null, 'key'), checked: space.list, onclick: () => (space.list = !space.list) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'markdown', label: t('Render Markdown'), checked: !!view.markdown, separator: true, description: tip('Show the filled-in prompt in Try rendered'), onclick: () => setView(area, 'markdown', !view.markdown) },
        { id: 'all-folders', label: t('Show All Folders'), checked: space.all_folders, description: FOLDER_WORDS.prompts.others(), onclick: () => (space.all_folders = !space.all_folders) },
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => void refreshLibrary() },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function context(p: PromptAsset, e: MouseEvent) {
        e.preventDefault();
        if (picking.chosen.length > 1) return openContextMenu(e.clientX, e.clientY, several(), FOLDER_WORDS.prompts.count(picking.chosen.length));
        select(p.key);
        openContextMenu(e.clientX, e.clientY, row_items(p), p.name);
    }

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || confirm || confirm_many.length || e.ctrlKey || e.metaKey) return;
        const key = e.key.toLowerCase();
        if (e.altKey) {
            if (key !== 'a') return;
            space.folder = null;
            picking.selectAll(false);
        } else if (key === 'a' && !e.shiftKey) {
            space.folder = null;
            picking.selectAll(true);
        } else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else if (key === 't' && !e.shiftKey) space.list = !space.list;
        else if ((key === 'x' || key === 'delete') && space.folder) tree?.removeFolder(space.folder);
        else if (key === 'f2' && space.folder) tree?.rename(space.folder);
        else if ((key === 'x' || key === 'delete') && picking.chosen.length > 1) confirm_many = resourcesOf(picking.chosen);
        else if ((key === 'x' || key === 'delete') && selected) confirm = selected;
        else if ((key === 'arrowdown' || key === 'arrowup') && order.length) {
            const i = order.indexOf(selected?.key ?? '');
            space.folder = null;
            picking.clear();
            select(order[Math.min(order.length - 1, Math.max(0, i + (key === 'arrowdown' ? 1 : -1)))]);
        } else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'prompt', label: t('Prompt'), items: prompt_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon={ICON}
            noun={t('prompt')}
            heading={t('Prompts')}
            browser={browse_menu}
            onbrowse={() => void refreshLibrary()}
            name={doc?.name ?? selected?.name}
            onrename={(name) => set({ name }, t('Rename Prompt'))}
            dirty={draft?.dirty}
            onsave={() => void draft?.save()}
            save_disabled={!draft}
            onnew={() => void add()}
        />
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: space.list, onclick: () => (space.list = !space.list), label: t('List'), tooltip: tip('List ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="pr">
    {#if space.list}
        <EditorToolbar {area} width="17rem" label={t('Prompts')}>
            <PromptList {area} {rows} {byKey} selected={selected?.key} {picking} bind:tree icon={ICON} onadd={() => void add()} oncontextmenu={context} />
        </EditorToolbar>
    {/if}

    <div class="pr-main nowheel">
        {#if selected}
            {@const p = selected}
            {#key p.key}
                {#if doc && draft}
                    <PromptBody prompt={p} {draft} {variables} markdown={!!view.markdown} />
                {:else}
                    <div class="pr-empty"><div>{t('Loading…')}</div></div>
                {/if}
            {/key}
        {:else if library.loaded}
            <div class="pr-empty">
                <Icon icon={ICON} size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{prompts.length ? t('Choose a prompt in the list.') : t('No prompts yet.')}</div>
                <div class="pr-hint">{t('A prompt is text you reuse, with {variables} filled in where it’s used. Add one to a workflow from the Add menu: its variables become sockets.', { variables: '{variables}' })}</div>
                <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void add()}>{t('New Prompt')}</Button>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'prompt', label: t('Prompt'), icon: 'lucide:message-square-quote' }]} onclose={() => (space.sidebar = false)} width="19rem">
            {#if selected}
                <PromptSidebar prompt={selected} {detail} {draft} />
            {:else}
                <div class="esb-empty">{t('No prompt selected.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

{#if confirm_many.length}
    <ConfirmDialog
        open
        title={t(['Delete {n} prompt?', 'Delete {n} prompts?'], { n: confirm_many.length })}
        description={t('Their files go. Workflows that use them keep their sockets until they’re back or made local. This can’t be undone.')}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void reallyDeleteMany()}
        oncancel={() => (confirm_many = [])}
        onclose={() => (confirm_many = [])}
    />
{/if}

{#if confirm}
    <ConfirmDialog
        open
        title={t('Delete the prompt “{name}”?', { name: confirm.name })}
        description={t('Its file goes. Workflows that use it keep its sockets until it’s back or made local. This can’t be undone.')}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void reallyDelete()}
        oncancel={() => (confirm = null)}
        onclose={() => (confirm = null)}
    />
{/if}

<style>

    .pr {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .pr-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md);
    }

    .pr-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        max-width:       28rem;
        margin:          0 auto;
        text-align:      center;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

    .pr-hint { color: var(--colour-text-tertiary); }

</style>
