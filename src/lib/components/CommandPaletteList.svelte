<!-- The command palette's results (CommandPalette.svelte): a listbox the field points into, its
     options in runs under their headings, each heading's run a labelled group, then how many
     more there are of a run and the owner's lines. The field keeps the focus and names the
     active option (`aria-activedescendant`), whose id is `{id}-{index}`. Its lines are the
     palette's status too, which assistive technology reads, so they're hidden from it here. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import type { CommandItem } from './CommandPalette.svelte';

    export interface Run { group: string | undefined; start: number; items: CommandItem[] }

    interface Props {
        /** The listbox's, the options' and the headings' ids start with it. */
        id:       string;
        runs:     Run[];
        /** How many of the runs' items are the palette's own, before the owner's. */
        own:      number;
        /** Under the palette's own: how many more there are. */
        more:     string;
        /** Under each of the owner's groups, by its heading. */
        notes:    Record<string, string>;
        /** Under everything. */
        note:     string;
        /** The owner is still looking: what's said while there's nothing to list. */
        pending:  boolean;
        query:    string;
        active:   number;
        onactive: (index: number) => void;
        onpick:   (item: CommandItem) => void;
    }

    let { id, runs, own, more, notes, note, pending, query, active, onactive, onpick }: Props = $props();

    let list_el: HTMLDivElement | undefined = $state();

    $effect(() => {
        void active;
        list_el?.querySelector('.cp-active')?.scrollIntoView({ block: 'nearest' });
    });

</script>

{#snippet options(run_: Run)}
    {#each run_.items as item, j (item.id)}
        {@const idx = run_.start + j}
        <button
            class="cp-item"
            class:cp-active={idx === active}
            class:cp-disabled={item.disabled}
            id="{id}-{idx}"
            role="option"
            aria-selected={idx === active}
            aria-disabled={item.disabled}
            type="button"
            tabindex="-1"
            onpointermove={(e) => (e.movementX || e.movementY) && onactive(idx)}
            onclick={() => onpick(item)}
        >
            {#if item.icon}
                <span class="cp-item-icon">
                    <Icon icon={item.icon} size="1rem" colour="currentColor" />
                </span>
            {/if}
            <span class="cp-item-body" translate={item.mine ? 'no' : undefined}>
                <span class="cp-item-label">{item.label}</span>
                {#if item.subtitle}
                    <span class="cp-item-sub">{item.subtitle}</span>
                {/if}
            </span>
            {#if item.shortcut}
                <kbd class="cp-shortcut">{item.shortcut}</kbd>
            {/if}
        </button>
    {/each}
    {@const end = run_.start + run_.items.length}
    {#if end === own && more}
        <p class="cp-more" aria-hidden="true">{more}</p>
    {:else if run_.start >= own && run_.group && notes[run_.group]}
        <p class="cp-more" aria-hidden="true">{notes[run_.group]}</p>
    {/if}
{/snippet}

<div class="cp-results" id="{id}-list" role="listbox" aria-label={t('Results')} bind:this={list_el}>
    {#if runs.length === 0 && pending}
        <p class="cp-empty" aria-hidden="true">{t('Searching…')}</p>
    {:else if runs.length === 0}
        <p class="cp-empty" aria-hidden="true">{#each t.parts('No results for "{query}"', { query }) as part}{#if typeof part === 'string'}{part}{:else}<em>{query}</em>{/if}{/each}</p>
    {/if}
    {#each runs as run_ (run_.start)}
        {#if run_.group}
            <div role="group" aria-labelledby="{id}-g{run_.start}">
                <div class="cp-group" id="{id}-g{run_.start}" role="presentation">{run_.group}</div>
                {@render options(run_)}
            </div>
        {:else}
            {@render options(run_)}
        {/if}
    {/each}
    {#if note}
        <p class="cp-more cp-note" aria-hidden="true">{note}</p>
    {/if}
</div>

<style>

    .cp-results { overflow-y: auto; padding: var(--space-xs); flex: 1; scrollbar-width: thin; }

    .cp-empty { text-align: center; padding: var(--space-xl); font-size: var(--font-size-sm); color: var(--colour-text-secondary); margin: 0; }

    .cp-more { margin: 0; padding: var(--space-xs) var(--space-sm); font-size: var(--font-size-xs); color: var(--colour-text-secondary); }

    .cp-note { font-style: italic; }

    .cp-group { font-size: var(--font-size-xs); font-weight: var(--font-weight-semibold); color: var(--colour-text-secondary); text-transform: uppercase; letter-spacing: 0.05em; padding: var(--space-xs) var(--space-sm) var(--space-2xs); margin: 0; }

    .cp-item {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        gap:             var(--space-sm);
        width:           100%;
        padding:         var(--space-xs) var(--space-sm);
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        background:      var(--colour-menu-item-inner);
        cursor:          pointer;
        color:           var(--colour-menu-item-text);
        transition:      background var(--duration-fast) var(--ease-out);
    }

    .cp-active { background: var(--colour-menu-item-inner-selected); color: var(--colour-menu-item-text-selected); }

    .cp-disabled { opacity: 0.45; pointer-events: none; }

    .cp-item-icon { display: flex; align-items: center; color: var(--colour-text-secondary); flex-shrink: 0; }

    .cp-item-body { flex: 1; display: flex; flex-direction: column; min-width: 0; }

    .cp-item-label { font-size: var(--font-size-sm); font-weight: var(--font-weight-normal); }
    .cp-item-sub { font-size: var(--font-size-xs); color: var(--colour-text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    .cp-shortcut {
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-secondary);
        background:    var(--colour-bg-base);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        padding:       1px var(--space-2xs);
        font-family:   inherit;
        letter-spacing: normal;
        text-transform: none;
        flex-shrink:   0;
        white-space:   nowrap;
    }

</style>
