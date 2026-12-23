<!-- The Chats editor (docs/editors/chat/chats-list.md): the Chats list (`ChatList.svelte`, also a
     Chat editor's toolbar), with its search and agent filter in the header. Clicking a chat shows
     it in this workspace's Chat editors. -->
<script lang="ts">

    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import EditorBody, { sidebarItem, toggleSidebar } from '#lib/app/EditorBody.svelte';
    import SidebarToggle from '#lib/app/SidebarToggle.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import Select from '#lib/components/Select.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { filtersInHeader, filtersItem } from '#lib/app/interface.svelte.ts';
    import ChatList from './ChatList.svelte';
    import { agents } from './agents.svelte.ts';
    import { chatList, chatsSpace, loadFolders } from './chats.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = chatsSpace(area);

    let list: ChatList | undefined = $state();

    const chat_menu = (): MenuButtonItem[] => list?.menu() ?? [];

    const view_menu = (): MenuButtonItem[] => [
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => { chatList.changes++; void loadFolders(); } },
        { ...filtersItem(area), separator: true },
        { ...sidebarItem(area, t('N', null, 'key')), separator: true },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    const filters = $derived([{ value: 'all', label: t('All Agents') }, ...agents.list.map((a) => ({ value: a.key, label: a.name }))]);

    // The list's own keys are its; N is the editor's.
    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.key.toLowerCase() !== 'n') return;
        const el = e.target as HTMLElement | null;
        if (el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName))) return;
        toggleSidebar(area);
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'chat', label: t('Chat'), items: chat_menu },
    { id: 'view', label: t('View'), items: view_menu }
]}>
    {#snippet centre()}
        <div class="cl-tools">
            <!-- The engine searches, once typing settles. -->
            <SearchInput compact aria_label={t('Search chats')} settle={200} bind:value={space.search} />
            <FilterButton inline={filtersInHeader(area)} active={space.filter !== 'all'} label={filters.find((f) => f.value === space.filter)?.label} onreset={() => (space.filter = 'all')}>
                <Select compact label={t('Agent')} value={space.filter} options={filters} onchange={(o) => { if (o) space.filter = o.value; }} />
                <ProjectFilter checked={!!space.all_projects} onchange={(c) => (space.all_projects = c)} />
            </FilterButton>
        </div>
    {/snippet}
    {#snippet right()}
        <SidebarToggle {area} hint={t('N', null, 'key')} />
    {/snippet}
</AreaHeader>

<EditorBody {area}>
    <ChatList bind:this={list} {area} />
</EditorBody>

<style>

    .cl-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

</style>
