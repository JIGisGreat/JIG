<!-- A picker's trigger: a button showing the value (children) with a chevron, an icon before it,
     and, compact, the label inside it on the left. It's a combobox, as a `<select>` is, naming the
     panel it opens (`controls`); named by its label, or by its value when it has none. `icon_only` is just the icon, a plain button beside a field that
     holds the value as text (a node's date input). Select, DatePicker, RangePicker, Combobox and
     TimePicker open their panels from it. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import CompactLabel from './CompactLabel.svelte';
    import Icon from './Icon.svelte';

    interface Props {
        id?:          string;
        el?:          HTMLButtonElement;
        open:         boolean;
        error?:       boolean;
        disabled?:    boolean;
        compact?:     boolean;
        /** Compact, shown inside on the left in place of the icon. Its name otherwise, from the
            FormField's label. */
        label?:       string;
        icon?:        string;
        /** The chevron's icon; one other than the arrow doesn't turn while open. */
        chevron?:     string;
        icon_only?:   boolean;
        /** The value shown is the placeholder. */
        placeholder?: boolean;
        haspopup?:    'listbox' | 'dialog';
        /** The panel's id. */
        controls?:    string;
        required?:    boolean;
        describedby?: string;
        aria_label?:  string;
        onclick:      (e: MouseEvent) => void;
        onkeydown?:   (e: KeyboardEvent) => void;
        onkeyup?:     (e: KeyboardEvent) => void;
        /** The option the keys point at in the panel, by its id, while focus stays here. */
        activedescendant?: string;
        children?:    Snippet;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        id,
        el          = $bindable(),
        open,
        error       = false,
        disabled    = false,
        compact     = false,
        label,
        icon,
        chevron     = 'lucide:chevron-down',
        icon_only   = false,
        placeholder = false,
        haspopup    = 'listbox',
        controls,
        required,
        describedby,
        aria_label,
        onclick,
        onkeydown,
        onkeyup,
        activedescendant,
        children,
    }: Props = $props();

    const size     = $derived(compact || icon_only ? '0.75rem' : '1rem');
    const value_id = `pt-${Math.floor(Math.random() * 1e8)}-value`;

</script>

<button
    {id}
    bind:this={el}
    type="button"
    class="pt"
    style={surface}
    class:is-open={open}
    class:is-error={error}
    class:is-compact={compact}
    class:is-icon={icon_only}
    {disabled}
    role={icon_only ? undefined : 'combobox'}
    aria-haspopup={haspopup}
    aria-expanded={open}
    aria-controls={open ? controls : undefined}
    aria-activedescendant={activedescendant}
    aria-required={required}
    aria-describedby={describedby}
    aria-invalid={error || undefined}
    aria-label={aria_label}
    aria-labelledby={icon_only || aria_label || label ? undefined : value_id}
    {onclick}
    {onkeydown}
    {onkeyup}
>
    {#if icon_only}
        <Icon icon={icon ?? chevron} {size} colour="currentColor" />
    {:else}
        {#if compact && label}
            <CompactLabel text={label} max="50%" />
        {:else if icon}
            <span class="pt-icon" aria-hidden="true"><Icon {icon} {size} colour="currentColor" /></span>
        {/if}
        <!-- The value and its chevron stay together when a sidebar wraps the label above them. -->
        <span class="pt-end">
            <span
                id={value_id}
                class="pt-value"
                class:is-placeholder={placeholder}
                class:is-labelled={compact && label}
            >{@render children?.()}</span>
            <span class="pt-chevron" class:is-turned={open && chevron === 'lucide:chevron-down'}>
                <Icon icon={chevron} {size} colour="currentColor" />
            </span>
        </span>
    {/if}
</button>

<style>

    .pt {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        width:         100%;
        height:        2.5rem;
        padding:       0 var(--space-sm);
        /* A pulldown's colours and roundness (docs/library/themes.md#controls). */
        background:    var(--colour-pulldown-inner);
        border:        var(--border-width-sm) solid var(--colour-pulldown-outline);
        border-radius: calc(var(--radius-xl) * var(--pulldown-roundness));
        cursor:        pointer;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .pt:hover:not(:disabled) { border-color: var(--colour-border-strong); }

    .pt:focus-visible,
    .pt.is-open {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .pt.is-error { border-color: var(--colour-border-error); }

    .pt:disabled {
        opacity:        0.5;
        cursor:         not-allowed;
        pointer-events: none;
    }

    .pt-icon,
    .pt-chevron {
        display:     flex;
        flex-shrink: 0;
        align-items: center;
        color:       var(--colour-text-tertiary);
    }

    .pt-end {
        display:     flex;
        flex:        1;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .pt-chevron { transition: transform var(--duration-fast) var(--ease-out); }
    .pt-chevron.is-turned { transform: rotate(180deg); }

    .pt-value {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        font-size:     inherit;
        color:         var(--colour-pulldown-text);
        text-align:    start;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .pt-value.is-placeholder { color: var(--colour-text-tertiary); }

    /* ---- Compact ---- */

    .pt.is-compact {
        gap:           0 var(--space-2xs);
        height:        auto;
        min-height:    var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        /* In a sidebar (`--compact-wrap`), the label above the value when both won't fit a line. */
        flex-wrap:     var(--compact-wrap, nowrap);
        font-size:     var(--control-compact-font-size);
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--pulldown-roundness));
    }

    .pt.is-compact:hover:not(:disabled) { background: var(--control-compact-bg-hover); }
    .pt.is-compact.is-error { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }
    .pt.is-compact:disabled { pointer-events: auto; }

    .is-compact .pt-value { line-height: var(--font-leading-none); }
    .pt-value.is-labelled { text-align: end; }
    .pt.is-compact .pt-end { flex: 1 1 auto; gap: var(--space-2xs); }
    .pt.is-compact .pt-value.is-labelled { padding-block: var(--space-3xs); }

    /* ---- Only the icon ---- */

    .pt.is-icon {
        justify-content: center;
        width:           var(--control-compact-height);
        height:          var(--control-compact-height);
        padding:         0;
        background:      var(--colour-button-tool-inner);
        border:          none;
        border-radius:   calc(var(--control-compact-radius) * var(--button-tool-roundness));
        color:           var(--colour-button-tool-text);
    }

    .pt.is-icon:hover:not(:disabled) { background: var(--colour-state-hover); color: var(--colour-text-primary); }

</style>
