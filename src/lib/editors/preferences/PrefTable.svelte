<!-- A list on a Preferences page as a compact Table in a frame, so a row's name and what's beside
     it read together (docs/editors/preferences/layout.md#layout): Environment's variables,
     Defaults' kinds and the Keymap's sections. A long one (150 rows or more, Known Hosts') is drawn
     a page at a time as it's scrolled (`Paging`). While Preferences is searched it shows only its
     rows that match, or, when none does, all of them once its panel matches otherwise and none
     until then, so a table with nothing found isn't drawn only to be hidden (the Keymap's, E118);
     every row is still searched, as text. -->
<script lang="ts">

    import type { ComponentProps } from 'svelte';
    import Table from '#lib/components/Table.svelte';
    import { Paging } from '#lib/components/paging.svelte.ts';
    import { matches } from '#lib/utils/search.ts';
    import { usePanels, useSectionHit } from './PrefSection.svelte';

    let { rows, ...props }: Omit<ComponentProps<typeof Table>, 'compact'> = $props();

    const panels = usePanels();
    const section = useSectionHit();
    const query = $derived(panels?.search.query.trim() ?? '');
    const paging = new Paging();

    /** What a row says, as searched: its fields' text and numbers. */
    const text = (row: Record<string, unknown>) =>
        Object.values(row).filter((v) => typeof v === 'string' || typeof v === 'number').map(String);

    const found = $derived.by(() => {
        if (!query) return rows;
        const hits = rows.filter((r) => matches(query, ...text(r)));
        return hits.length || !section || section.shows ? (hits.length ? hits : rows) : [];
    });
    const drawn = $derived(paging.slice(found));
    // While searching, every row's text is there to be found (PrefSection reads the text), drawn
    // or not: a table draws a row's values otherwise than they're searched, so text that came and
    // went with the rows drawn made its panel match and not by turns, without end.
    const rest = $derived(query ? rows.map((r) => text(r).join(' ')).join('\n') : '');

</script>

<div class="pt" hidden={!!query && !drawn.length}>
    {#if !query || drawn.length}<Table compact rows={drawn} {...props} />{/if}
    {#if drawn.length < found.length}<div class="pt-more" {@attach paging.more}></div>{/if}
    {#if rest}<div hidden>{rest}</div>{/if}
</div>

<style>

    .pt {
        max-width:     52rem;
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-sm);
        overflow:      hidden;
    }

    .pt-more { height: 1px; }

</style>
