<!-- The Agents editor (docs/editors/agents.md): every agent in a list (T) with its avatar, the start
     of its description, its model and a green dot while the model is loaded, filed in folders
     (catalogues, `FolderTree.svelte`); the selected one's settings in the body, over its chat
     background as its chats show it; what it costs to run in the sidebar (N). Right-click an agent for Chat with It, Duplicate, Move to Folder,
     Mark or Clear Asset, and Delete. -->
<script lang="ts">

    import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { cataloguedBrowser } from '#lib/app/browser-entries.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { showsPicture } from '#lib/app/appearance.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { collectionItems } from '#lib/app/collections.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { Picking } from '#lib/app/picking.svelte.ts';
    import { nextAfter } from '#lib/app/select-many.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { regionLook } from '#lib/app/interface.svelte.ts';
    import FolderTree from '#lib/editors/assets/FolderTree.svelte';
    import { FOLDER_WORDS, folderRows, loadEveryKind, moveToFolder, selectedFolder, shownKeys, usedCatalogues } from '#lib/editors/assets/folders.ts';
    import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import { assetItems, resourceTarget } from '#lib/editors/assets/asset-target.ts';
    import { agentResource, type Resource } from '#lib/editors/assets/resources.svelte.ts';
    import { deleteResources, listSeveral, resourcesOf } from '#lib/editors/assets/several.ts';
    import {
        agentBackground, agents, createAgent, deleteAgent, duplicateAgent, findAgent, loadAgents, updateAgent, type AgentInfo
    } from '#lib/editors/chat/agents.svelte.ts';
    import { showChatInWorkspace } from '#lib/editors/chat/chats.svelte.ts';
    import AgentBody from './AgentBody.svelte';
    import AgentRow from './AgentRow.svelte';
    import AgentSidebar from './AgentSidebar.svelte';
    import { followLoaded } from './models.svelte.ts';
    import { agentsSpace } from './show.ts';
    import { matches } from '#lib/utils/search.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = agentsSpace(area);

    void loadAgents();
    void refreshLibrary();
    loadEveryKind();
    $effect(followLoaded);

    const shown = $derived(agents.list.filter((a) => matches(space.query, a.name, a.description, String(a.values.agent_model ?? ''))));

    let tree: FolderTree | undefined = $state();
    // Apart, so opening a folder doesn't look through every kind again.
    const filled = $derived(space.all_folders ? null : usedCatalogues());
    const rows = $derived(folderRows(shown, space, !!space.query.trim(), filled));
    /** The agents shown, in order: what Up and Down move through. */
    const order = $derived(shownKeys(rows));

    // The one selected, or the first, so the body is never empty while there are agents.
    const selected = $derived(findAgent(space.selected) ?? (space.selected ? undefined : agents.list[0]));
    /** Every agent selected (`picking.chosen`), the one shown among them: what the actions take. */
    const picking = new Picking(space, () => order, undefined, () => selected?.key);

    // Behind it, the selected agent's chat background as its chats show it, so its Dim and Blur
    // are seen as they're set; the area's own while it has none (docs/editors/agents.md#body).
    showsPicture(() => area.id, () => agentBackground(selected));

    // ── Actions ──────────────────────────────────────────────────────────────

    /** A new agent, in the selected folder. */
    async function add() {
        const folder = selectedFolder(space);
        const made = await createAgent({ name: newName('New Agent'), ...(folder ? { catalogue: folder } : {}) });
        if (!made) return;
        space.folder = null;
        space.selected = made.key;
    }

    function chat(a: AgentInfo) {
        void showChatInWorkspace({ agent: a.key });
    }

    async function duplicate(a: AgentInfo) {
        const made = await duplicateAgent(a);
        if (made) space.selected = made.key;
    }

    function remove(a: AgentInfo | undefined) {
        if (!a) return;
        const i = order.indexOf(a.key);
        const next = order[i + 1] ?? order[i - 1];
        space.selected = next && next !== a.key ? next : null;
        void deleteAgent(a);
    }

    /** Deleting several, as the menu and the undo step name it. */
    const deleting = (n: number) => t(['Delete {n} Agent', 'Delete {n} Agents'], { n });

    /** Several at once, one undo step: undo brings them back, so it doesn't ask. */
    function removeMany(rs: Resource[]) {
        space.selected = nextAfter(order, rs.map((r) => r.key));
        picking.clear();
        void deleteResources(rs, deleting);
    }

    /** What's done to every one selected, while several are. */
    const several = (): MenuButtonItem[] => listSeveral(picking.chosen, deleting, removeMany);

    // ── Menus ────────────────────────────────────────────────────────────────

    function row_items(a: AgentInfo | undefined): MenuButtonItem[] {
        return [
            { id: 'chat', label: t('Chat with It'), icon: 'lucide:message-square', disabled: !a, onclick: () => a && void chat(a) },
            { id: 'pin', label: t('Pin in Chats'), icon: 'lucide:pin', checked: !!a?.pinned, disabled: !a, description: tip('At the top of the Chats list, to start a chat in a click'), onclick: () => a && void updateAgent(a, { pinned: !a.pinned }, a.pinned ? t('Unpin Agent') : t('Pin Agent')) },
            { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', separator: true, disabled: !a, onclick: () => a && void duplicate(a) },
            { ...moveToFolder(a?.key ?? '', a?.catalogue), disabled: !a },
            ...assetItems(a && resourceTarget(agentResource(a)), { separator: true }),
            ...(a ? collectionItems([a.key], []) : []),
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, disabled: !a, onclick: () => remove(a) }
        ];
    }

    const agent_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Agent'), icon: 'lucide:plus', onclick: () => void add() },
        { id: 'folder', label: t('New Folder'), icon: 'lucide:folder-plus', description: tip('Inside the selected folder'), onclick: () => void tree?.addFolder() },
        ...(picking.chosen.length > 1 ? several() : row_items(selected)).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
    ];

    /** Every agent: a second way to switch, beside the list. */
    const browse_menu = () => cataloguedBrowser(agents.list, {
        icon: () => 'lucide:bot',
        shown: selected?.key,
        show: (a) => { space.selected = a.key; },
        context: row_items,
        asset: (a) => a.asset,
        create: [{ id: 'new', label: t('New Agent'), icon: 'lucide:plus', description: tip('An agent on the default behaviour'), onclick: () => void add() }]
    });

    const view_items = (): MenuButtonItem[] => [
        { id: 'list', label: t('List'), keys: t('T', null, 'key'), checked: space.list, onclick: () => (space.list = !space.list) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'all-folders', label: t('Show All Folders'), checked: space.all_folders, separator: true, description: FOLDER_WORDS.agents.others(), onclick: () => (space.all_folders = !space.all_folders) },
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => void loadAgents() },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function context(a: AgentInfo, e: MouseEvent) {
        e.preventDefault();
        if (picking.chosen.length > 1) return openContextMenu(e.clientX, e.clientY, several(), FOLDER_WORDS.agents.count(picking.chosen.length));
        space.selected = a.key;
        openContextMenu(e.clientX, e.clientY, row_items(a), a.name);
    }

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.ctrlKey || e.metaKey) return;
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
        else if ((key === 'x' || key === 'delete') && picking.chosen.length > 1) removeMany(resourcesOf(picking.chosen));
        else if ((key === 'x' || key === 'delete') && selected) remove(selected);
        else if ((key === 'arrowdown' || key === 'arrowup') && order.length) {
            const i = order.indexOf(selected?.key ?? '');
            space.folder = null;
            picking.clear();
            space.selected = order[Math.min(order.length - 1, Math.max(0, i + (key === 'arrowdown' ? 1 : -1)))];
        } else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'agent', label: t('Agent'), items: agent_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:bot"
            noun={t('agent')}
            heading={t('Agents')}
            browser={browse_menu}
            onbrowse={() => void loadAgents()}
            name={selected?.name}
            onrename={(name) => selected && void updateAgent(selected, { name }, t('Rename Agent'))}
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

<div class="ag">
    {#if space.list}
        <EditorToolbar {area} width="17rem" label={t('Agents')}>
            <div class="ag-list nowheel">
                <div class="ag-search">
                    <SearchInput compact fill aria_label={t('Search agents')} bind:value={space.query} />
                    <Button size="xs" compact variant="ghost" icon="lucide:folder-plus" aria_label={t('New Folder')} tooltip={tip('New Folder (inside the selected one)')} onclick={() => void tree?.addFolder()} />
                    <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New agent')} onclick={() => void add()} />
                </div>
                <FolderTree bind:this={tree} {area} type="agents" {rows} selected={selected?.key} {picking} label={t('Agents')}
                    empty={agents.loaded ? (space.query ? t('No agents match.') : t('No agents yet.')) : t('Loading…')}
                    name={(key) => findAgent(key)?.name ?? key}
                    onopen={(key) => { const a = findAgent(key); if (a) void chat(a); }}
                    oncontextmenu={(key, e) => { const a = findAgent(key); if (a) context(a, e); }}>
                    {#snippet item(key)}
                        {@const a = findAgent(key)}
                        {#if a}<AgentRow agent={a} bare />{/if}
                    {/snippet}
                </FolderTree>
            </div>
        </EditorToolbar>
    {/if}

    <div class="ag-main nowheel" style={regionLook(area)}>
        {#if selected}
            {#key selected.key}
                <AgentBody agent={selected} />
            {/key}
        {:else if agents.loaded}
            <div class="ag-empty">
                <Icon icon="lucide:bot" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{agents.list.length ? t('Choose an agent in the list.') : t('No agents yet.')}</div>
                <div class="ag-hint">{t('An agent is a model with a system prompt, tools and skills, run by a behaviour. Chat with it in a Chat editor, or offer it to other agents as a tool.')}</div>
                <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void add()}>{t('New Agent')}</Button>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'agent', label: t('Agent'), icon: 'lucide:bot' }]} onclose={() => (space.sidebar = false)} width="19rem">
            {#if selected}
                <AgentSidebar agent={selected} onchat={() => void chat(selected)} />
            {:else}
                <div class="esb-empty">{t('No agent selected.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<style>

    .ag {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ag-list {
        display:        flex;
        flex-direction: column;
        min-height:     0;
    }

    .ag-search {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        padding:     var(--space-xs);
    }

    .ag-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md);
    }

    .ag-empty {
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

    .ag-hint { color: var(--colour-text-tertiary); }

</style>
