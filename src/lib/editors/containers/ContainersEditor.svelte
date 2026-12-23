<!-- The Containers editor (docs/editors/containers/editor.md): Docker's or Podman's containers,
     images, networks or volumes on the machine JIG runs on, after Portainer. The header has the
     search and the kind's filter; the body the kind's list, a page at a time, or why nothing can
     be reached; the toolbar (T) the kinds, which switch the list; the sidebar (N) the engine
     answering and the selected item. Its state is a
     ContainersView (`containers-view.svelte.ts`), its menus and keys `containers-menus.ts`.
     While it's open the engine follows Docker's events, and reads the stats of the running
     containers in view (`follow`). -->
<script lang="ts">

    import { onDestroy, untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import { filtersInHeader } from '#lib/app/interface.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import ContainerDialogs from './ContainerDialogs.svelte';
    import ContainerRows from './ContainerRows.svelte';
    import ContainersSidebar from './ContainersSidebar.svelte';
    import ContainersUnavailable from './ContainersUnavailable.svelte';
    import { kindLabel, showChoices } from './container-words.ts';
    import { containers, follow, loadPulls, loadStatus } from './containers.svelte.ts';
    import { addContainer, headerMenus, keydown } from './containers-menus.ts';
    import { ContainersView } from './containers-view.svelte.ts';
    import ItemRows from './ItemRows.svelte';
    import { loadTerminals } from '../terminal/terminals.svelte.ts';
    import KindsPanel from './KindsPanel.svelte';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const cv = new ContainersView(area);
    const { space } = cv;
    onDestroy(() => cv.destroy());

    void loadStatus();
    void loadPulls();
    // Whether the Terminal is on, for Console.
    void loadTerminals();

    // The engine follows Docker's events while this is open, and the stats of what it shows.
    const followed = follow();
    onDestroy(() => followed.stop());
    $effect(() => followed.show(cv.statsShown));

    // The kind's list, asked for again as what narrows or sorts it changes.
    const asked = $derived(JSON.stringify([space.kind, space.query, cv.show, cv.sort, cv.grouped, cv.available]));
    $effect(() => {
        void asked;
        untrack(() => cv.available && void cv.load());
    });
    // The selected item, inspected for the sidebar.
    const chosen = $derived(`${space.kind}:${space.selected[space.kind] ?? ''}:${cv.available}`);
    $effect(() => {
        void chosen;
        untrack(() => void cv.loadDetail());
    });

    let search_box: HTMLDivElement | undefined = $state();
    const focusSearch = () => search_box?.querySelector('input')?.focus();

    const choices = $derived(showChoices(space.kind).map((c) => ({ ...c, count: c.value ? cv.list.counts[c.value] : undefined })));
    const narrowedBy = $derived(choices.find((c) => c.value === cv.show)?.label ?? '');

    const primary = $derived(
        ({
            containers: { label: t('Add Container'), icon: 'lucide:plus', tooltip: tip('A container from an image that’s here ({key})', { key: t('C', null, 'key') }), go: () => addContainer(cv) },
            images: { label: t('Pull Image'), icon: 'lucide:download', tooltip: tip('An image from its registry'), go: () => (cv.dialog = 'pull') },
            networks: { label: t('New Network'), icon: 'lucide:plus', tooltip: tip('A network for containers to join'), go: () => (cv.dialog = 'network') },
            volumes: { label: t('New Volume'), icon: 'lucide:plus', tooltip: tip('A volume for containers to keep data in'), go: () => (cv.dialog = 'volume') }
        })[space.kind]
    );

</script>

<svelte:window onkeydown={(e) => keydown(cv, e, focusSearch)} />

<AreaHeader {area} menus={() => headerMenus(cv)}>
    {#snippet left()}
        {#if cv.available}
            <Button size="xs" compact variant="ghost" icon={primary.icon} tooltip={primary.tooltip} onclick={primary.go}>{primary.label}</Button>
        {/if}
    {/snippet}
    {#snippet centre()}
        {#if cv.available}
            <div class="ce-tools">
                <div class="ce-search" bind:this={search_box}>
                    <SearchInput compact settle={250} aria_label={t('Search {kind}', { kind: kindLabel(space.kind) })} bind:value={space.query} />
                </div>
                <FilterButton inline={filtersInHeader(area)} active={!!cv.show} label={narrowedBy} onreset={() => { space.shows = { ...space.shows, [space.kind]: '' }; }}>
                    <SegmentedControl compact aria_label={t('Show')} options={choices} value={cv.show} onchange={(v) => { space.shows = { ...space.shows, [space.kind]: v }; }} />
                </FilterButton>
            </div>
        {/if}
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: space.toolbar !== false, onclick: () => (space.toolbar = space.toolbar === false), tooltip: tip('Toolbar: the kinds ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="ce">
    {#if space.toolbar !== false}
        <EditorToolbar {area} width="11rem" label={t('Kinds')}>
            <KindsPanel {cv} />
        </EditorToolbar>
    {/if}
    <div class="ce-main" role="region" aria-label={kindLabel(space.kind)}>
        {#if !containers.status}
            <div class="ce-empty"></div>
        {:else if !containers.status.available}
            <ContainersUnavailable status={containers.status} onretry={() => void cv.refreshAll()} />
        {:else if space.kind === 'containers'}
            <ContainerRows {cv} />
        {:else}
            <ItemRows {cv} />
        {/if}
    </div>
    {#if space.sidebar}
        <ContainersSidebar {cv} />
    {/if}
</div>

<ContainerDialogs {cv} />

<style>

    .ce {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ce-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        overflow:       auto;
    }

    .ce-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .ce-search { min-width: 10rem; }

    .ce-empty { flex: 1; }

</style>
