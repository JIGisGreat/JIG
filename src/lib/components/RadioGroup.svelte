<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';

    interface RadioOption {
        value:     string;
        label:     string;
        disabled?: boolean;
    }

    interface Props {
        items:      RadioOption[];
        value?:     string;
        name?:      string;
        direction?: 'horizontal' | 'vertical';
        disabled?:  boolean;
        /** Above the group, or compact and horizontal, beside it on the left. */
        label?:     string;
        /** Dense (`--control-compact-*`): smaller circles, rows and text, and a horizontal group
            in one row with its label. */
        compact?:   boolean;
        /** Accessible name when there's no visible label. */
        aria_label?: string;
        onchange?:  (value: string) => void;
    }

    let {
        items,
        value     = $bindable(''),
        name,
        direction = 'vertical',
        disabled  = false,
        label,
        compact   = false,
        aria_label,
        onchange,
    }: Props = $props();

    const _uid  = `rg-${Math.floor(Math.random() * 1e8)}`;
    const _name = $derived(name ?? _uid);

</script>

<div class="rg-root rg-root-{direction}" class:is-compact={compact} class:has-label={!!label}>
{#if label && compact}<CompactLabel text={label} id="{_uid}-label" />
{:else if label}<div class="rg-label" id="{_uid}-label">{label}</div>{/if}
<div
    class="radio-group radio-group-{direction}"
    role="radiogroup"
    aria-labelledby={label ? `${_uid}-label` : undefined}
    aria-label={label ? undefined : aria_label}
>
    {#each items as item}
        {@const is_checked  = value === item.value}
        {@const is_disabled = disabled || !!item.disabled}
        <label
            class="radio-item"
            class:is-checked={is_checked}
            class:is-disabled={is_disabled}
        >
            <input
                type="radio"
                class="radio-input"
                name={_name}
                value={item.value}
                checked={is_checked}
                disabled={is_disabled}
                onchange={() => {
                    value = item.value;
                    onchange?.(item.value);
                }}
            />
            <span class="radio-circle"></span>
            <span class="radio-label">{item.label}</span>
        </label>
    {/each}
</div>
</div>

<style>

    .rg-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
        min-width:      0;
    }

    .rg-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    /* Compact: the label in the compact colour, beside a horizontal group (on the left, the
       group on the right) and above a vertical one. */
    .rg-root.is-compact { gap: var(--space-3xs); font-size: var(--control-compact-font-size); }
    .rg-root.is-compact.rg-root-horizontal { flex-direction: row; align-items: center; gap: var(--space-xs); }

    .is-compact .radio-group { gap: 1px; }
    .is-compact.rg-root-horizontal.has-label .radio-group { justify-content: flex-end; }

    .is-compact .radio-item {
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        gap:           var(--space-2xs);
        border-radius: calc(var(--control-compact-radius) * var(--radio-roundness));
    }

    .is-compact .radio-circle { width: 0.75rem; height: 0.75rem; }
    .is-compact .radio-item.is-checked .radio-circle { border-width: 3px; }
    .is-compact .radio-label  { font-size: inherit; font-weight: var(--font-weight-regular); }

    .radio-group {
        display: flex;
        gap:     var(--space-2xs);
        width:   100%;
    }

    .radio-group-vertical   { flex-direction: column; }
    .radio-group-horizontal { flex-direction: row; flex-wrap: wrap; }

    .radio-item {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        2rem;
        padding:       0 var(--space-xs);
        border-radius: calc(var(--radius-md) * var(--radio-roundness));
        background:    var(--colour-radio-inner);
        cursor:        pointer;
        user-select:   none;
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .radio-item:hover:not(.is-disabled) {
        background: var(--colour-state-hover);
    }

    .radio-item.is-checked {
        background: var(--colour-radio-inner-selected);
    }

    .radio-item.is-checked:hover:not(.is-disabled) {
        background: color-mix(in srgb, var(--colour-radio-inner-selected) 80%, var(--colour-state-hover));
    }

    .radio-item.is-disabled {
        cursor:  not-allowed;
        opacity: 0.5;
    }

    /* Visually hidden but keyboard-focusable */
    .radio-input {
        position:    absolute;
        width:       1px;
        height:      1px;
        padding:     0;
        margin:      -1px;
        overflow:    hidden;
        clip:        rect(0, 0, 0, 0);
        white-space: nowrap;
        border-width: 0;
    }

    .radio-circle {
        flex-shrink:   0;
        width:         1rem;
        height:        1rem;
        border-radius: var(--radius-circle);
        border:        var(--border-width-md) solid var(--colour-radio-outline);
        background:    transparent;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       border-width  var(--duration-fast) var(--ease-out),
                       box-shadow    var(--duration-fast) var(--ease-out);
    }

    .radio-item:hover:not(.is-disabled) .radio-circle {
        border-color: var(--colour-border-strong);
    }

    .radio-item.is-checked .radio-circle {
        border-color: var(--colour-radio-item);
        border-width: 4px;
    }

    .radio-input:focus-visible ~ .radio-circle {
        box-shadow: var(--shadow-focus-ring);
    }

    .radio-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-radio-text);
        line-height: var(--font-leading-none);
        transition:  color var(--duration-fast) var(--ease-out);
    }

    .radio-item.is-checked .radio-label  { color: var(--colour-radio-text-selected); }
    .radio-item.is-disabled .radio-label { color: var(--colour-radio-text); }

</style>
