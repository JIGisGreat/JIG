<!-- A type's models as cards in Preferences › AI › Models (ModelsSection): as many columns as
     fit, one in a narrow window. A type of 150 or more (a folder of LoRAs) is drawn a page at a
     time as it's scrolled (`Paging`), always as far as the card whose details are shown; while
     searching, the cards not drawn are still searched. -->
<script lang="ts">

    import { Paging } from '#lib/components/paging.svelte.ts';
    import ModelCard from './ModelCard.svelte';
    import type { ModelEntry } from './model-groups.ts';

    interface Props {
        label:     string;
        entries:   ModelEntry[];
        /** The model whose details are shown, by its name in the store. */
        selected?: string | null;
        /** While Preferences is searched. */
        searching: boolean;
        onopen:    (key: string) => void;
    }

    let { label, entries, selected = null, searching, onopen }: Props = $props();

    const paging = new Paging();
    const drawn = $derived(paging.slice(entries, selected ? entries.findIndex((e) => e.key === selected) : -1));
    const rest = $derived(searching && drawn.length < entries.length
        ? entries.slice(drawn.length).map((e) => [e.key, ...e.about, e.kind].join(' ')).join('\n')
        : '');

</script>

<div class="mg-grid" role="list" aria-label={label}>
    {#each drawn as entry (entry.key)}
        <ModelCard {entry} selected={selected === entry.key} onopen={() => onopen(entry.key)} />
    {/each}
    {#if drawn.length < entries.length}<div class="mg-more" {@attach paging.more}></div>{/if}
</div>
{#if rest}<div hidden>{rest}</div>{/if}

<style>

    /* As many columns as fit at 15rem or more; one in a narrow window. */
    .mg-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(min(100%, 15rem), 1fr));
        gap:                   var(--space-sm);
        padding-block-end:     var(--space-sm);
    }

    .mg-more {
        grid-column: 1 / -1;
        height:      1px;
    }

</style>
