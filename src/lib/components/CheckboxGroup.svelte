<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import Icon from './Icon.svelte';

    interface CheckboxOption {
        value:     string;
        label:     string;
        disabled?: boolean;
    }

    interface Props {
        items:      CheckboxOption[];
        value?:     string[];
        variant?:   'default' | 'list';
        direction?: 'horizontal' | 'vertical';
        disabled?:  boolean;
        /** Above the group, or compact and horizontal, beside it on the left. */
        label?:     string;
        /** Dense (`--control-compact-*`): smaller boxes and text, and a horizontal group in one
            row with its label. */
        compact?:   boolean;
        /** Accessible name when there's no visible label. */
        aria_label?: string;
        onchange?:  (value: string[]) => void;
    }

    let {
        items,
        value     = $bindable([]),
        variant   = 'default',
        direction = 'vertical',
        disabled  = false,
        label,
        compact   = false,
        aria_label,
        onchange,
    }: Props = $props();

    const _uid = `cg-${Math.floor(Math.random() * 1e8)}`;

    function toggle(item_value: string) {
        const next = value.includes(item_value)
            ? value.filter(v => v !== item_value)
            : [...value, item_value];
        value = next;
        onchange?.(next);
    }

</script>

<div class="cg-root cg-root-{direction}" class:is-compact={compact} class:has-label={!!label}>
{#if label && compact}<CompactLabel text={label} id="{_uid}-label" />
{:else if label}<div class="cg-label" id="{_uid}-label">{label}</div>{/if}
<div
    class="checkbox-group checkbox-group-{direction}"
    role="group"
    aria-labelledby={label ? `${_uid}-label` : undefined}
    aria-label={label ? undefined : aria_label}
>
    {#each items as item}
        {@const is_checked  = value.includes(item.value)}
        {@const is_disabled = disabled || !!item.disabled}
        <label
            class="checkbox-item checkbox-item-{variant}"
            class:is-checked={is_checked}
            class:is-disabled={is_disabled}
        >
            <input
                type="checkbox"
                class="checkbox-input"
                value={item.value}
                checked={is_checked}
                disabled={is_disabled}
                onchange={() => toggle(item.value)}
            />
            <span
                class="checkbox-box"
                class:is-checked={is_checked}
                class:is-disabled={is_disabled}
            >
                {#if is_checked}
                    <Icon icon="lucide:check" size={compact ? '0.625rem' : '0.75rem'} colour="var(--colour-checkbox-item)" />
                {/if}
            </span>
            <span class="checkbox-label">{item.label}</span>
        </label>
    {/each}
</div>
</div>

<style>

    .cg-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
        min-width:      0;
    }

    .cg-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    /* Compact: the label in the compact colour, beside a horizontal group (on the left, the
       group on the right) and above a vertical one. */
    .cg-root.is-compact { gap: var(--space-3xs); font-size: var(--control-compact-font-size); }
    .cg-root.is-compact.cg-root-horizontal { flex-direction: row; align-items: center; gap: var(--space-xs); }

    .is-compact .checkbox-group { gap: 0 var(--space-xs); }
    .is-compact.cg-root-horizontal.has-label .checkbox-group { justify-content: flex-end; }
    .is-compact .checkbox-item  { min-height: var(--control-compact-height); gap: var(--space-2xs); }
    .is-compact .checkbox-box   { width: 0.75rem; height: 0.75rem; }
    .is-compact .checkbox-label { font-size: inherit; line-height: var(--font-leading-none); }

    .checkbox-group {
        display: flex;
        gap:     var(--space-2xs);
        width:   100%;
    }

    .checkbox-group-vertical   { flex-direction: column; }
    .checkbox-group-horizontal { flex-direction: row; flex-wrap: wrap; }

    .checkbox-item {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        cursor:      pointer;
        user-select: none;
        transition:  background var(--duration-fast) var(--ease-out);
    }

    /* List variant — row highlight */
    .checkbox-item-list {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: calc(var(--radius-md) * var(--checkbox-roundness));
        width:         100%;
    }

    .checkbox-item-list:hover:not(.is-disabled) {
        background: var(--colour-state-hover);
    }

    .checkbox-item-list.is-checked {
        background: var(--colour-state-highlight);
    }

    .checkbox-item-list.is-checked:hover:not(.is-disabled) {
        background: color-mix(in srgb, var(--colour-state-highlight) 80%, var(--colour-state-hover));
    }

    .checkbox-item.is-disabled {
        cursor:  not-allowed;
        opacity: 0.5;
    }

    /* Visually hidden but keyboard-focusable */
    .checkbox-input {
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

    .checkbox-box {
        flex-shrink:     0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1rem;
        height:          1rem;
        border-radius:   calc(var(--radius-sm) * var(--checkbox-roundness));
        border:          var(--border-width-md) solid var(--colour-checkbox-outline);
        background:      var(--colour-checkbox-inner);
        transition:      background      var(--duration-fast) var(--ease-out),
                         border-color    var(--duration-fast) var(--ease-out),
                         box-shadow      var(--duration-fast) var(--ease-out);
    }

    .checkbox-item:hover:not(.is-disabled) .checkbox-box {
        border-color: var(--colour-border-strong);
    }

    .checkbox-box.is-checked {
        background:   var(--colour-checkbox-inner-selected);
        border-color: var(--colour-checkbox-inner-selected);
    }

    .checkbox-input:focus-visible ~ .checkbox-box {
        box-shadow: var(--shadow-focus-ring);
    }

    .checkbox-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-regular);
        color:       var(--colour-checkbox-text);
        line-height: var(--font-leading-snug);
    }

</style>
