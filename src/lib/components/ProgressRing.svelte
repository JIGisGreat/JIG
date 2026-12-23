<script lang="ts">

    interface Props {
        value?:       number;
        max?:         number;
        size?:        number;
        thickness?:   number;
        colour?:      string;
        show_label?:  boolean;
        label?:       string;
    }

    let {
        value     = 0,
        max       = 100,
        size      = 64,
        thickness = 6,
        colour    = 'var(--colour-progress-item)',
        show_label = true,
        label,
    }: Props = $props();

    const radius      = $derived((size - thickness) / 2);
    const circumference = $derived(2 * Math.PI * radius);
    const pct         = $derived(Math.min(1, Math.max(0, value / max)));
    const dash_offset = $derived(circumference * (1 - pct));
    const pct_label   = $derived(label ?? `${Math.round(pct * 100)}%`);

</script>

<div
    class="pr-root"
    role="progressbar"
    aria-valuenow={value}
    aria-valuemin={0}
    aria-valuemax={max}
    aria-label={pct_label}
    style="width: {size}px; height: {size}px;"
>
    <svg width={size} height={size} viewBox="0 0 {size} {size}" aria-hidden="true">
        <circle
            class="pr-track"
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke-width={thickness}
        />
        <circle
            class="pr-fill"
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={colour}
            stroke-width={thickness}
            stroke-linecap="round"
            stroke-dasharray={circumference}
            stroke-dashoffset={dash_offset}
            transform="rotate(-90 {size / 2} {size / 2})"
            style="transition: stroke-dashoffset var(--duration-normal) var(--ease-out);"
        />
    </svg>
    {#if show_label}
        <span class="pr-label">{pct_label}</span>
    {/if}
</div>

<style>

    .pr-root {
        position:        relative;
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
    }

    .pr-root svg {
        position: absolute;
        inset:    0;
    }

    .pr-track {
        stroke: var(--colour-progress-inner);
    }

    .pr-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-2xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-progress-text);
        line-height: 1;
        z-index:     1;
    }

</style>
