<script lang="ts">

    import Badge from './Badge.svelte';
    import Icon from './Icon.svelte';

    type CountColour = 'neutral' | 'primary' | 'accent' | 'success' | 'info' | 'warning' | 'error';

    export interface SegmentOption {
        value:     string;
        label:     string;
        icon?:     string;
        disabled?: boolean;
        /** A count badge after the label (how many there are of it); none when 0 or unset. */
        count?:        number;
        count_colour?: CountColour;
    }

    interface Props {
        options:   SegmentOption[];
        value?:    string;
        name?:     string;
        label?:    string;
        /** Its name without a label shown, as a header's choices have. */
        aria_label?: string;
        disabled?: boolean;
        /** Dense one-row form for editor headers and side panels. */
        compact?:  boolean;
        /** Icons alone, each option's label its tooltip, as Blender's header shows a display
            mode's choices. */
        icon_only?: boolean;
        onchange?: (value: string) => void;
        /** Stacked down rather than across. */
        direction?: 'horizontal' | 'vertical';
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        options,
        value    = $bindable(''),
        name     = `sc-${Math.random().toString(36).slice(2, 7)}`,
        label,
        aria_label,
        disabled = false,
        compact  = false,
        icon_only = false,
        direction = 'horizontal',
        onchange,
    }: Props = $props();

</script>

<fieldset class="sc-root" class:is-compact={compact} class:is-vertical={direction === 'vertical'} aria-label={label ? undefined : aria_label}>
    {#if label}
        <legend class="sc-legend">{label}</legend>
    {/if}
    <div class="sc-group" style={surface}>
        {#each options as opt}
            <label
                class="sc-item"
                class:sc-selected={value === opt.value}
                class:sc-disabled={disabled || opt.disabled}
                data-tooltip={icon_only ? opt.label : undefined}
            >
                <input
                    class="sc-radio"
                    type="radio"
                    {name}
                    value={opt.value}
                    checked={value === opt.value}
                    disabled={disabled || opt.disabled}
                    aria-label={icon_only ? opt.label : undefined}
                    onchange={() => { value = opt.value; onchange?.(opt.value); }}
                />
                {#if opt.icon}
                    <Icon icon={opt.icon} size="0.875rem" colour="currentColor" />
                {/if}
                {#if !icon_only}{opt.label}{/if}
                {#if opt.count}
                    <Badge type="count" count={opt.count} colour={opt.count_colour ?? 'neutral'} compact />
                {/if}
            </label>
        {/each}
    </div>
</fieldset>

<style>

    .sc-root {
        border:  none;
        padding: 0;
        margin:  0;
    }

    .sc-legend {
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
        margin-bottom: var(--space-xs);
        display:       block;
    }

    /* Round as a pill at a roundness of 1: an item's radius half its height (a line and its
       padding), the group's that and its own padding. */
    .sc-root { --sc-round: calc((0.5lh + var(--space-2xs)) * var(--segmented-roundness)); }

    .sc-group {
        display:       inline-flex;
        background:    var(--colour-segmented-inner);
        border:        var(--border-width-sm) solid var(--colour-segmented-outline);
        border-radius: calc(var(--sc-round) + 2px);
        padding:       2px;
        gap:           2px;
        font-size:     var(--font-size-sm);
    }

    .is-vertical .sc-group { flex-direction: column; }

    .sc-item {
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-2xs);
        padding:         var(--space-2xs) var(--space-sm);
        border-radius:   var(--sc-round);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-normal);
        color:           var(--colour-segmented-text);
        cursor:          pointer;
        white-space:     nowrap;
        user-select:     none;
        transition:      background  var(--duration-fast) var(--ease-out),
                         color       var(--duration-fast) var(--ease-out),
                         box-shadow  var(--duration-fast) var(--ease-out);
    }

    .sc-item:not(.sc-disabled):hover {
        color: var(--colour-segmented-text-selected);
    }

    .sc-selected {
        background:  var(--colour-segmented-inner-selected);
        color:       var(--colour-segmented-text-selected);
        font-weight: var(--font-weight-semibold);
        box-shadow:  var(--shadow-md);
    }

    .sc-disabled {
        opacity:        0.45;
        cursor:         not-allowed;
        pointer-events: none;
    }

    /* Compact */

    .is-compact .sc-group {
        padding:       1px;
        gap:           1px;
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--segmented-roundness));
        background:    var(--control-compact-bg);
    }

    .is-compact .sc-item {
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        border-radius: calc(var(--control-compact-radius) * var(--segmented-roundness));
        font-size:     var(--control-compact-font-size);
        line-height:   1;
    }

    .is-compact .sc-item:not(.sc-disabled):not(.sc-selected):hover { background: var(--control-compact-bg-hover); }

    .is-compact .sc-selected {
        background:  var(--control-compact-fill);
        box-shadow:  none;
        font-weight: var(--font-weight-normal);
    }

    .sc-radio {
        position: absolute;
        opacity:  0;
        width:    0;
        height:   0;
    }

</style>
