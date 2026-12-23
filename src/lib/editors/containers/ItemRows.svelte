<!-- The Containers editor's images, networks or volumes
     (docs/editors/containers/editor.md#images-networks-and-volumes): each kind's fields in columns,
     sorted by the headings, with Remove on the row; over the images, the pulls going, their
     progress shown as a model download's. Only the rows in view are drawn, the next page asked for
     near the end. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Button from '#lib/components/Button.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { removeImage, removeNetwork, removeVolume } from './container-actions.ts';
    import { columnsOf, dated } from './container-words.ts';
    import { keyOf, type Image, type Item, type Network, type Volume } from './containers.svelte.ts';
    import { rowContext } from './containers-menus.ts';
    import type { ContainersView } from './containers-view.svelte.ts';
    import PullLines from './PullLines.svelte';
    import SortRow from './SortRow.svelte';

    interface Props {
        cv: ContainersView;
    }

    let { cv }: Props = $props();

    const kind = $derived(cv.space.kind);
    const columns = $derived(columnsOf(kind));
    const template = $derived(columns.map((c) => c.width).join(' '));
    const list = $derived(cv.list);

    let box: HTMLDivElement | undefined = $state();

    function scrolled() {
        if (box && box.scrollTop + box.clientHeight > box.scrollHeight - 1200) void cv.loadMore();
    }
    $effect(() => {
        void list.rows;
        untrack(scrolled);
    });

    const used = (n: number) => (n ? t(['{n} container', '{n} containers'], { n }) : t('Unused'));
    const fixed = (n: Network) => ['bridge', 'host', 'none'].includes(n.name);
    const empty = $derived(
        cv.space.query.trim() || cv.show
            ? t('Nothing matches.')
            : ({ images: t('No images yet. Pull Image fetches one from its registry.'), networks: t('No networks.'), volumes: t('No volumes yet.') } as Record<string, string>)[kind]
    );

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="ir" role="listbox" tabindex="-1" aria-label={t('Items')} bind:this={box} onscroll={scrolled} style:--rows-cols={template}
    onclick={(e) => { if (e.target === e.currentTarget) cv.select(null); }}>
    {#if kind === 'images'}<PullLines />{/if}
    <SortRow {cv} {columns} />
    {#if list.loaded && !list.rows.length}
        <div class="ir-empty">{empty}</div>
    {/if}
    <VirtualList items={list.rows} key={keyOf} estimate={28}>
        {#snippet children(item: Item, i: number)}
            {@const key = keyOf(item)}
            {@const selected = cv.space.selected[kind] === key}
            {@const made = dated(item.created)}
            <!-- svelte-ignore a11y_click_events_have_key_events -->
            <div class="ir-row" class:is-selected={selected} class:is-alt={i % 2 === 1} role="option" aria-selected={selected} tabindex="-1" data-item={key}
                onclick={() => cv.select(key)} ondblclick={() => (cv.space.sidebar = true)} oncontextmenu={(e) => rowContext(cv, item, e)}>
                {#if kind === 'images'}
                    {@const i = item as Image}
                    <div class="ir-text" translate="no">{i.tags.length ? i.tags.join(', ') : t('(Untagged)')}</div>
                    <div class="ir-text ir-mono" translate="no">{i.short_id}</div>
                    <div class="ir-num">{bytes(i.size)}</div>
                    <div class="ir-text ir-muted" data-tooltip={made.full}>{made.text}</div>
                    <div class="ir-text ir-muted">{used(i.containers)}</div>
                    <div class="ir-actions">
                        {#if i.tags.length}<Button size="xs" variant="ghost" icon="lucide:download" tooltip={tip('Pull again: its newest, at the same tag')} onclick={() => cv.pull(i.tags[0])} />{/if}
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" tooltip={i.in_use ? tip('Remove: a stopped container uses it') : tip('Remove')} onclick={() => void removeImage(i.tags[0] ?? i.id, i.in_use)} />
                    </div>
                {:else if kind === 'networks'}
                    {@const n = item as Network}
                    <div class="ir-text" translate="no">{n.name}</div>
                    <div class="ir-text ir-muted" translate="no">{n.driver}</div>
                    <div class="ir-text ir-muted" translate="no">{n.scope}</div>
                    <div class="ir-text ir-muted">{n.internal ? t('Yes') : ''}</div>
                    <div class="ir-text ir-muted">{used(n.containers)}</div>
                    <div class="ir-text ir-muted" data-tooltip={made.full}>{made.text}</div>
                    <div class="ir-actions">
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" disabled={fixed(n)} tooltip={fixed(n) ? tip('Docker’s own network') : tip('Remove')} onclick={() => void removeNetwork(n.id)} />
                    </div>
                {:else}
                    {@const v = item as Volume}
                    <div class="ir-text" translate="no">{v.name}</div>
                    <div class="ir-text ir-muted" translate="no">{v.driver}</div>
                    <div class="ir-text ir-muted" translate="no">{v.project}</div>
                    <div class="ir-text ir-muted">{used(v.containers)}</div>
                    <div class="ir-text ir-muted" data-tooltip={made.full}>{made.text}</div>
                    <div class="ir-actions">
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" disabled={v.in_use} tooltip={v.in_use ? tip('A container uses it') : tip('Remove…')} onclick={() => void removeVolume(v.name, cv.ask)} />
                    </div>
                {/if}
            </div>
        {/snippet}
    </VirtualList>
</div>

<style>

    .ir {
        --rows-min: 36rem;
        flex:       1;
        min-height: 0;
        overflow:   auto;
        padding:    0 var(--space-xs) var(--space-xs);
        font-size:  var(--font-size-xs);
    }

    .ir :global(.vl) { min-width: var(--rows-min); }

    .ir-row {
        display:               grid;
        grid-template-columns: var(--rows-cols);
        align-items:           center;
        column-gap:            var(--space-sm);
        min-height:            1.75rem;
        padding:               0 var(--space-sm);
        border-radius:         calc(var(--radius-sm) * var(--list-item-roundness));
        background-color:      var(--colour-list-item-inner);
        color:                 var(--colour-list-item-text);
        cursor:                default;
        user-select:           none;
        outline:               none;
    }

    /* Striped and hovered as the containers' rows are (ContainerRows.svelte). */
    .ir-row.is-alt { background-color: color-mix(in srgb, var(--colour-state-hover) 50%, transparent); }
    .ir-row:hover { background-image: linear-gradient(var(--colour-state-hover), var(--colour-state-hover)); }
    .ir-row:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .ir-row.is-selected { background-color: var(--colour-list-item-inner-selected); background-image: none; color: var(--colour-list-item-text-selected); }

    .ir-text {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ir-muted { color: var(--colour-text-secondary); }
    .ir-mono { font-family: var(--font-family-mono); }

    .ir-num {
        text-align:           end;
        font-variant-numeric: tabular-nums;
    }

    .ir-actions {
        display:         flex;
        justify-content: flex-end;
    }

    .ir-empty {
        padding:    var(--space-xl);
        color:      var(--colour-text-tertiary);
        text-align: center;
    }

</style>
