<!-- What the Containers editor's sidebar says of one item: a label and its value a line each, the
     value as Docker gave it (not translated, unless it's `ours`), those without one left out. -->
<script lang="ts">

    interface Props {
        facts: { label: string; value: string | number | null | undefined; mono?: boolean; tooltip?: string; ours?: boolean }[];
    }

    let { facts }: Props = $props();

    const shown = $derived(facts.filter((f) => f.value !== '' && f.value != null));

</script>

<div class="fa" role="list">
    {#each shown as f (f.label)}
        <div class="fa-row" role="listitem">
            <div class="fa-label">{f.label}</div>
            <div class="fa-value" class:is-mono={f.mono} translate={f.ours ? undefined : 'no'} data-tooltip={f.tooltip}>{f.value}</div>
        </div>
    {/each}
</div>

<style>

    .fa {
        display:               grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap:                   var(--space-2xs) var(--space-sm);
        font-size:             var(--font-size-xs);
    }

    .fa-row { display: contents; }

    .fa-label { color: var(--colour-text-tertiary); }

    .fa-value {
        min-width:     0;
        overflow-wrap: anywhere;
        white-space:   pre-line;
    }

    .fa-value.is-mono { font-family: var(--font-family-mono); }

</style>
