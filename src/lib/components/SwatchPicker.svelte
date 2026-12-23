<!-- Picks one of a set of named colours (a palette, a preset): a row of swatches, the chosen one
     ringed. Any CSS colour works as a swatch's colour. -->
<script lang="ts">

    export interface Swatch {
        value:  string;
        label:  string;
        colour: string;
    }

    interface Props {
        options:     Swatch[];
        value?:      string;
        label?:      string;
        aria_label?: string;
        /** Smaller swatches for dense panels. */
        compact?:    boolean;
        onchange?:   (value: string) => void;
    }

    let {
        options,
        value      = $bindable(''),
        label,
        aria_label,
        compact    = false,
        onchange,
    }: Props = $props();

    function pick(v: string) {
        value = v;
        onchange?.(v);
    }

</script>

<div class="sw" class:is-compact={compact}>
    {#if label}<div class="sw-label">{label}</div>{/if}
    <div class="sw-row" role="radiogroup" aria-label={aria_label ?? label}>
        {#each options as o (o.value)}
            <button
                type="button"
                class="sw-swatch"
                class:is-active={o.value === value}
                role="radio"
                aria-checked={o.value === value}
                aria-label={o.label}
                data-tooltip={o.label}
                style="--sw-colour: {o.colour}"
                onclick={() => pick(o.value)}
            ></button>
        {/each}
    </div>
</div>

<style>

    .sw {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .sw-label {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .sw-row {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-xs);
    }

    .sw-swatch {
        width:         1.75rem;
        height:        1.75rem;
        padding:       0;
        border:        var(--border-width-sm) solid color-mix(in srgb, var(--colour-text-primary) 15%, transparent);
        border-radius: var(--radius-circle);
        background:    var(--sw-colour);
        cursor:        pointer;
        transition:    transform var(--duration-fast) var(--ease-out);
    }

    .sw-swatch:hover         { transform: scale(1.1); }
    .sw-swatch:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .sw-swatch.is-active {
        box-shadow: 0 0 0 2px var(--colour-bg-surface), 0 0 0 4px var(--sw-colour);
    }

    .is-compact .sw-row    { gap: var(--space-2xs); }
    .is-compact .sw-swatch { width: 1.25rem; height: 1.25rem; }
    .is-compact .sw-label  { font-size: var(--font-size-xs); }

</style>
