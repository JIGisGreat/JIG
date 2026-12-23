<script lang="ts">

    interface Props {
        value?:      number;
        colour?:     string;
        label?:      string;
        show_value?: boolean;
        /** Work whose amount isn't known: a moving stripe instead of a fill. */
        indeterminate?: boolean;
        /** Height of the bar. */
        thickness?:  string;
        /** Accessible name when there's no visible label. */
        aria_label?: string;
    }

    let {
        value      = 0,
        colour     = 'var(--colour-progress-item)',
        label,
        show_value = false,
        indeterminate = false,
        thickness  = 'var(--space-xs)',
        aria_label,
    }: Props = $props();

    const clamped = $derived(Math.min(100, Math.max(0, value)));

</script>

<div class="progress-wrap">
    {#if label || show_value}
        <div class="progress-header">
            {#if label}<span class="progress-label">{label}</span>{/if}
            {#if show_value}<span class="progress-value">{clamped}%</span>{/if}
        </div>
    {/if}
    <div
        class="progress-track"
        role="progressbar"
        aria-label={label ?? aria_label}
        aria-valuenow={indeterminate ? undefined : clamped}
        aria-valuemin={0}
        aria-valuemax={100}
        style="--progress-thickness: {thickness}"
    >
        <div
            class="progress-fill"
            class:is-indeterminate={indeterminate}
            style="--progress-width: {indeterminate ? 30 : clamped}%; --progress-colour: {colour};"
        ></div>
    </div>
</div>

<style>

    .progress-wrap {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .progress-header {
        display:         flex;
        justify-content: space-between;
        align-items:     baseline;
    }

    .progress-label,
    .progress-value {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-progress-text);
    }

    .progress-track {
        width:         100%;
        height:        var(--progress-thickness);
        background:    var(--colour-progress-inner);
        /* Round at a roundness of 1: half its height. */
        border-radius: calc(var(--progress-thickness) / 2 * var(--progress-roundness));
        overflow:      hidden;
    }

    .progress-fill {
        width:            var(--progress-width);
        height:           100%;
        background-color: var(--progress-colour);
        border-radius:    calc(var(--progress-thickness) / 2 * var(--progress-roundness));
        transition:       width var(--duration-normal) var(--ease-out);
    }

    .progress-fill.is-indeterminate {
        animation:  progress-slide 1.2s ease-in-out infinite;
        transition: none;
    }

    @keyframes progress-slide {
        from { transform: translateX(-100%); }
        to   { transform: translateX(340%); }
    }

    :global(:root[data-motion='reduce']) .progress-fill.is-indeterminate { animation: none; width: 100%; opacity: 0.5; }

</style>
