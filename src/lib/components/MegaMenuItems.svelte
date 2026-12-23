<!-- What MegaMenu shows beside its tabs: the tab chosen, its groups in columns, or what a search
     found, one item a row with its path. A group that goes on in the next column has its heading
     there again, muted and marked "(cont.)". A heading the bottom of the view would cut from its
     first items is moved below it. Drawn as far down as MegaMenu says. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import type { PopupMenuItem } from './popup-menu.ts';
    import { orphaned, type MegaGroup } from './mega-menu.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** What a search found, or null while browsing. */
        results:     PopupMenuItem[] | null;
        columns:     MegaGroup[][];
        /** The columns laid out, drawn or not. */
        count:       number;
        /** Each column as wide as its items, within limits, rather than a share of the width. */
        fit?:        boolean;
        /** The item chosen: a result's id, or an item's place by key. */
        active:      string | null;
        empty_label: string;
        /** Descriptions as tooltips, when no panel shows them. */
        tooltips:    boolean;
        /** The height of the view the columns are scrolled in. */
        fold:        number;
        onactive:    (key: string) => void;
        onpick:      (item: PopupMenuItem) => void;
        /** Right-clicking an item: its own menu (`context`). */
        oncontext:   (item: PopupMenuItem, e: MouseEvent) => void;
    }

    let { results, columns, count, fit = false, active, empty_label, tooltips, fold, onactive, onpick, oncontext }: Props = $props();

    let columns_el: HTMLDivElement | undefined = $state();

    // Once the columns are drawn, a heading at the bottom of the view whose first items are out of
    // sight starts below it instead, as each column's first is measured.
    $effect(() => {
        void columns;
        if (!columns_el || !fold) return;
        const lines = [...columns_el.querySelectorAll<HTMLElement>('.mega-heading, .mega-subheading')];
        for (const h of lines) h.style.marginBlockStart = '';
        for (const column of columns_el.children) {
            const all = [...column.querySelectorAll<HTMLElement>('.mega-heading, .mega-subheading, .mega-item')];
            const heads = all.filter((e) => !e.classList.contains('mega-item'));
            const marks = heads.map((h) => {
                // Its first two items, not past the next heading as big as it.
                const items: HTMLElement[] = [];
                const big = h.classList.contains('mega-heading');
                for (const e of all.slice(all.indexOf(h) + 1)) {
                    if (e.classList.contains('mega-heading') || (!big && e.classList.contains('mega-subheading'))) break;
                    if (e.classList.contains('mega-item') && items.push(e) === 2) break;
                }
                const end = items[items.length - 1] ?? h;
                return { top: h.offsetTop, keep: end.offsetTop + end.offsetHeight };
            });
            const push = orphaned(marks, fold);
            if (push) heads[push.index].style.marginBlockStart = `${push.by}px`;
        }
    });

</script>

{#snippet entry(item: PopupMenuItem, is_active: boolean, choose: () => void, hint?: string)}
    <!-- Chosen by the pointer only as it moves, so an item that comes under a still pointer (the
         menu opens round it, and results change as they're typed) isn't what Enter picks. -->
    <button
        type="button"
        role="menuitem"
        class="mega-item"
        class:is-active={is_active}
        disabled={item.disabled}
        data-tooltip={tooltips ? item.description : undefined}
        onclick={() => onpick(item)}
        oncontextmenu={(e) => oncontext(item, e)}
        onpointermove={() => { if (!is_active) choose(); }}
    >
        {#if item.swatch}<div class="mega-swatch" style:background={item.swatch}></div>
        {:else if item.icon}<Icon icon={item.icon} size="1em" colour="currentColor" />{/if}
        <div class="mega-label">{item.label}</div>
        {#if item.checked}<Icon icon="lucide:check" size="1em" colour="var(--colour-menu-item-item)" />{/if}
        {#if hint}<div class="mega-hint">{hint}</div>{/if}
    </button>
{/snippet}

{#if results}
    <div class="mega-results" role="group" aria-label={t('Search results')}>
        {#each results as item (item.id)}
            {@render entry(item, item.id === active, () => onactive(item.id), item.hint ?? item.keys)}
        {:else}
            <div class="mega-empty">{empty_label}</div>
        {/each}
    </div>
{:else}
    <div class="mega-columns" class:is-fit={fit} style:--mega-count={count} bind:this={columns_el}>
        {#each columns as column, c (c)}
            <div class="mega-column">
                {#each column as group (group.key)}
                    <div class="mega-group" role="group" aria-label={group.title}>
                        {#if group.title}
                            <div class="mega-heading" class:is-continued={group.continued}>{group.continued ? t('{heading} (cont.)', { heading: group.title }) : group.title}</div>
                        {/if}
                        {#each group.entries as e (e.key)}
                            {#if e.kind === 'line'}<div class="mega-sep" role="separator"></div>
                            {:else if e.kind === 'title'}<div class="mega-subheading">{e.continued ? t('{heading} (cont.)', { heading: e.label }) : e.label}</div>
                            {:else}{@render entry(e.item, e.key === active, () => onactive(e.key), e.item.hint ?? e.item.keys)}{/if}
                        {/each}
                    </div>
                {/each}
            </div>
        {/each}
    </div>
{/if}

<style>

    .mega-columns {
        display:               grid;
        grid-template-columns: repeat(var(--mega-count, 1), minmax(0, 1fr));
        gap:                   var(--space-sm);
        align-items:           start;
    }

    .mega-columns.is-fit { grid-template-columns: repeat(var(--mega-count, 1), fit-content(16rem)); }

    .mega-columns.is-fit .mega-column { min-width: 10.5rem; }

    .mega-column, .mega-group, .mega-results {
        display:        flex;
        flex-direction: column;
        min-width:      0;
    }

    /* What a heading's place in its column is measured from. */
    .mega-column { position: relative; }

    .mega-group { margin-bottom: var(--space-sm); }

    .mega-heading {
        padding:        var(--space-2xs) var(--control-compact-padding);
        font-weight:    var(--font-weight-semibold);
        color:          var(--colour-text-primary);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
        margin-bottom:  var(--space-3xs);
        user-select:    none;
    }

    /* A heading repeated where its group goes on in the next column. */
    .mega-heading.is-continued { font-weight: var(--font-weight-normal); color: var(--colour-text-tertiary); }

    .mega-subheading {
        padding:        var(--space-2xs) var(--control-compact-padding) 0;
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-semibold);
        letter-spacing: 0.02em;
        color:          var(--colour-text-tertiary);
        user-select:    none;
    }

    .mega-item {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        width:         100%;
        padding:       var(--space-3xs) var(--control-compact-padding);
        border-radius: calc(var(--control-compact-radius) * var(--menu-item-roundness));
        background:    var(--colour-menu-item-inner);
        color:         var(--colour-menu-item-text);
        cursor:        pointer;
    }

    .mega-item:hover:not(:disabled),
    .mega-item.is-active,
    .mega-item:focus-visible {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    .mega-item:disabled { opacity: 0.4; cursor: not-allowed; }

    .mega-swatch {
        flex:          none;
        inline-size:   1em;
        block-size:    1em;
        border-radius: var(--radius-circle);
        border:        var(--border-width-sm) solid var(--colour-border-default);
    }

    .mega-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .mega-sep {
        flex:       none;
        height:     var(--border-width-sm);
        margin:     var(--space-3xs) var(--control-compact-padding);
        background: var(--colour-border-default);
    }

    .mega-hint {
        min-width:     0;
        max-width:     55%;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-tertiary);
    }

    .mega-empty { padding: var(--space-xs) var(--control-compact-padding); color: var(--colour-text-tertiary); }


</style>
