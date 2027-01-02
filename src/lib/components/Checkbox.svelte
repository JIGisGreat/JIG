<script lang="ts">

    import Icon from './Icon.svelte';

    interface Props {
        checked?:    boolean;
        label?:      string;
        /** For a box without a visible label. */
        aria_label?: string;
        disabled?:   boolean;
        /** A round box, as to-do lists draw them. */
        round?:      boolean;
        /** Dense UIs: a smaller box and the compact font size. */
        compact?:    boolean;
        tooltip?:    string;
        /** -1 where what it's in is the Tab stop and Space toggles it (a list's row). */
        tabindex?:   number;
        onchange?:   (checked: boolean) => void;
    }

    let {
        checked    = $bindable(false),
        label,
        aria_label,
        disabled   = false,
        round      = false,
        compact    = false,
        tooltip,
        tabindex,
        onchange,
    }: Props = $props();

</script>

<!--

# Checkbox

One check box, with an optional label. CheckboxGroup is for a set of options.

-->

<label class="checkbox" class:is-round-box={round} class:is-checked={checked} class:is-disabled={disabled} class:is-compact={compact} data-tooltip={tooltip}>
    <input
        type="checkbox"
        class="checkbox-input"
        {checked}
        {disabled}
        {tabindex}
        aria-label={label ? undefined : aria_label}
        onchange={(e) => {
            checked = (e.currentTarget as HTMLInputElement).checked;
            onchange?.(checked);
        }}
    />
    <div class="checkbox-box" class:is-round={round}>
        {#if checked}
            <Icon icon="lucide:check" size={compact ? '0.6rem' : '0.75rem'} colour="var(--colour-checkbox-item)" />
        {/if}
    </div>
    {#if label}
        <div class="checkbox-label">{label}</div>
    {/if}
</label>

<style>

    .checkbox {
        position:    relative;
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-xs);
        margin:      0;
        /* The base layer pads bare labels. */
        padding:     0;
        cursor:      pointer;
        user-select: none;
    }

    .checkbox.is-disabled {
        cursor:  not-allowed;
        opacity: 0.5;
    }

    /* Visually hidden but keyboard-focusable */
    .checkbox-input {
        position:     absolute;
        width:        1px;
        height:       1px;
        padding:      0;
        margin:       -1px;
        overflow:     hidden;
        clip:         rect(0, 0, 0, 0);
        white-space:  nowrap;
        border-width: 0;
    }

    .checkbox-box {
        flex-shrink:     0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        box-sizing:      border-box;
        width:           1rem;
        height:          1rem;
        border-radius:   calc(var(--radius-sm) * var(--checkbox-roundness));
        border:          var(--border-width-md) solid var(--colour-checkbox-outline);
        background:      var(--colour-checkbox-inner);
        transition:      background   var(--duration-fast) var(--ease-out),
                         border-color var(--duration-fast) var(--ease-out),
                         box-shadow   var(--duration-fast) var(--ease-out);
    }

    .is-compact .checkbox-box {
        width:  0.875rem;
        height: 0.875rem;
    }

    /* A to-do's box is the row's one control: drawn strong enough to read on a selected row's
       highlight and on a card, from the theme's checkbox outline (a theme's own, or the default's)
       made stronger, so a theme that sets it is followed. */
    .checkbox-box.is-round {
        border-radius: var(--radius-circle);
        border-color:  color-mix(in srgb, var(--colour-checkbox-outline), var(--colour-text-primary) 35%);
    }

    .checkbox.is-round-box:hover:not(.is-disabled, .is-checked) .checkbox-box { border-color: var(--colour-text-secondary); }

    .checkbox:hover:not(.is-disabled) .checkbox-box {
        border-color: var(--colour-border-strong);
    }

    .is-checked .checkbox-box {
        background:   var(--colour-checkbox-inner-selected);
        border-color: var(--colour-checkbox-inner-selected);
    }

    .checkbox-input:focus-visible ~ .checkbox-box {
        box-shadow: var(--shadow-focus-ring);
    }

    .checkbox-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-checkbox-text);
        line-height: var(--font-leading-snug);
    }

    .is-compact .checkbox-label { font-size: var(--control-compact-font-size); }

</style>
