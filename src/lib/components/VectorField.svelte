<!-- A vector's numbers, one NumberField each in a joined column under the label, as Blender draws
     a vector input. As many fields as `value` has numbers, named X, Y, Z and W. -->
<script lang="ts">

    import NumberField from './NumberField.svelte';

    interface Props {
        value:     number[];
        label?:    string;
        /** Each number's name, in order. */
        names?:    string[];
        step?:     number;
        disabled?: boolean;
        /** Dense rows for node editors and panels. */
        compact?:  boolean;
        onchange?: (value: number[]) => void;
    }

    let {
        value,
        label,
        names    = ['X', 'Y', 'Z', 'W'],
        step,
        disabled = false,
        compact  = false,
        onchange,
    }: Props = $props();

    function set(i: number, n: number) {
        const next = [...value];
        next[i] = n;
        onchange?.(next);
    }

</script>

<div class="vf" class:is-compact={compact} role="group" aria-label={label}>
    {#if label}<div class="vf-label">{label}</div>{/if}
    <div class="vf-fields">
        {#each value as n, i (i)}
            <NumberField
                {compact}
                {step}
                {disabled}
                value={n}
                label={names[i]}
                aria_label={label ? `${label} ${names[i]}` : names[i]}
                onchange={(v) => set(i, v)}
            />
        {/each}
    </div>
</div>

<style>

    .vf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
        min-width:      0;
    }

    .vf-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .vf-fields {
        display:        flex;
        flex-direction: column;
        gap:            1px;
    }

    /* Compact: the label is a row of its own, the fields joined into one block as Blender's. */
    .vf.is-compact { gap: 0; }

    .vf.is-compact .vf-label {
        display:     flex;
        align-items: center;
        height:      var(--control-compact-height);
        overflow:    hidden;
        font-size:   var(--control-compact-font-size);
        font-weight: inherit;
        color:       inherit;
        white-space: nowrap;
        text-overflow: ellipsis;
    }

    .vf.is-compact .vf-fields :global(.nf) { border-radius: 0; }
    .vf.is-compact .vf-fields > :global(:first-child) {
        border-start-start-radius:  var(--control-compact-radius);
        border-start-end-radius: var(--control-compact-radius);
    }
    .vf.is-compact .vf-fields > :global(:last-child) {
        border-end-start-radius:  var(--control-compact-radius);
        border-end-end-radius: var(--control-compact-radius);
    }

</style>
