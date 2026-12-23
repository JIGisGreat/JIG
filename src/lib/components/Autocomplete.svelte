<!-- A text field that suggests options as it's typed in: the closest matches, or every option
     from its `toggle`, under their groups' headings. The text can be any value; an option's label
     typed exactly picks it. -->
<script lang="ts">

    import { AutocompleteState } from './autocomplete.svelte.ts';
    import AutocompleteList from './AutocompleteList.svelte';
    import CompactLabel     from './CompactLabel.svelte';
    import FormField        from './FormField.svelte';
    import Icon             from './Icon.svelte';
    import PickerPanel      from './PickerPanel.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface AutocompleteOption {
        value:   string;
        label?:  string;
        /** A heading over the options that share it, as they come in order. */
        group?:  string;
        /** Secondary text on the right, such as a size. */
        detail?: string;
        /** Words in the list that can't be picked, such as why a group has nothing. */
        note?:   boolean;
        /** Picked, runs this instead of setting the value, as a menu item does: the way to
            what the list can't give (Swap for Image Model Info in a model field). */
        action?: () => void;
    }

    interface Props {
        options:          AutocompleteOption[];
        value?:           string;
        placeholder?:     string;
        label?:           string;
        error?:           string;
        helper?:          string;
        disabled?:        boolean;
        max_suggestions?: number;
        /** Dense single row with the label inside the field (node editors, panels). */
        compact?:         boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:      string;
        /** A button that lists every option, not only those matching the text. */
        toggle?:          boolean;
        /** A click in the field lists every option too, as the toggle does: a field mostly
            picked from its list (a model). */
        click_opens?:     boolean;
        /** Options are being fetched. */
        loading?:         boolean;
        /** Shown in the panel instead of options, such as a fetch error. */
        message?:         string;
        empty_label?:     string;
        onchange?:        (value: string) => void;
        onselect?:        (option: AutocompleteOption) => void;
        /** The panel opened from the toggle or the arrow keys: a chance to refresh options. */
        onopen?:          () => void;
        onkeydown?:       (e: KeyboardEvent) => void;
    }

    let {
        options,
        value           = $bindable(''),
        placeholder,
        label,
        error,
        helper,
        disabled        = false,
        max_suggestions = 8,
        compact         = false,
        aria_label,
        toggle          = false,
        click_opens     = false,
        loading         = false,
        message,
        empty_label,
        onchange,
        onselect,
        onopen,
        onkeydown,
    }: Props = $props();

    const _uid     = `ac-${Math.random().toString(36).slice(2, 7)}`;
    const list_id  = `${_uid}-list`;

    // What's listed, the panel and the keys (`autocomplete.svelte.ts`).
    const ac = new AutocompleteState({
        get options() { return options; },
        get value() { return value; },
        set value(v) { value = v; },
        get max_suggestions() { return max_suggestions; },
        get compact() { return compact; },
        get toggle() { return toggle; },
        get loading() { return loading; },
        get message() { return message; },
        get onchange() { return onchange; },
        get onselect() { return onselect; },
        get onopen() { return onopen; },
    });

</script>

<svelte:window onpointerdowncapture={(e) => ac.outside(e)} onresize={() => ac.close()} />

<FormField {label} {helper} {error} {disabled} {compact} id={_uid}>
    <div class="ac-field" class:is-compact={compact} class:ac-disabled={disabled} class:ac-error={!!error} class:has-toggle={toggle} bind:this={ac.field_el}>
        {#if label && compact}
            <CompactLabel text={label} for={_uid} max="50%" />
        {/if}
        <input
            id={_uid}
            class="ac-input"
            class:is-labelled={compact && label}
            bind:this={ac.input_el}
            value={ac.text}
            data-tooltip={ac.typed === null && ac.text !== value ? value : undefined}
            {placeholder}
            {disabled}
            autocomplete="off"
            role="combobox"
            aria-label={aria_label}
            aria-expanded={ac.visible}
            aria-autocomplete="list"
            aria-controls={list_id}
            aria-activedescendant={ac.active >= 0 ? `${list_id}-${ac.active}` : undefined}
            oninput={(e) => ac.input(e)}
            onkeydown={(e) => { onkeydown?.(e); ac.keydown(e); }}
            onblur={(e) => ac.blur(e)}
            onfocus={() => ac.focus()}
            onclick={() => click_opens && !ac.visible && ac.openAll()}
        />
        {#if toggle}
            <button
                class="ac-toggle"
                type="button"
                tabindex="-1"
                aria-label={label ? t('Show all {label} options', { label }) : t('Show all options')}
                onmousedown={(e) => e.preventDefault()}
                onclick={() => ac.toggleAll()}
            >
                <Icon icon="lucide:chevron-down" size={compact ? '0.75rem' : '0.875rem'} colour="currentColor" />
            </button>
        {:else if value}
            <button
                class="ac-clear"
                type="button"
                tabindex="-1"
                aria-label={t('Clear')}
                onclick={() => ac.clear()}
            >
                <Icon icon="lucide:x" size={compact ? '0.75rem' : '0.875rem'} colour="currentColor" />
            </button>
        {/if}
    </div>

    {#if ac.visible}
        <PickerPanel
            bind:el={ac.panel_el}
            style={ac.panel_style}
            {compact}
            fade={false}
            id={list_id}
            role="listbox"
            aria-label={label ?? aria_label}
            onmousedown={(e) => e.preventDefault()}
        >
            <AutocompleteList options={ac.filtered} active={ac.active} {value} id={list_id} {loading} {message} empty_label={empty_label ?? t('No matches')}
                {compact} onpick={(o) => ac.select(o)} />
        </PickerPanel>
    {/if}
</FormField>

<style>

    .ac-disabled {
        opacity:        0.45;
        pointer-events: none;
    }

    .ac-field {
        position: relative;
        display:  flex;
        align-items: center;
    }

    .ac-input {
        width:            100%;
        height:           2.5rem;
        box-sizing:       border-box;
        padding:          0 var(--space-sm);
        padding-inline-end:    2.25rem;
        border:           var(--border-width-sm) solid var(--colour-field-outline);
        border-radius:    calc(var(--radius-lg) * var(--field-roundness));
        background:       var(--colour-field-inner);
        color:            var(--colour-field-text);
        font-size:        var(--font-size-sm);
        outline:          none;
        transition:       border-color var(--duration-fast) var(--ease-out),
                          box-shadow   var(--duration-fast) var(--ease-out);
    }

    .ac-input:hover { border-color: var(--colour-border-strong); }

    .ac-input:focus {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .ac-error .ac-input {
        border-color: var(--colour-feedback-error);
    }

    .ac-clear,
    .ac-toggle {
        all:             unset;
        position:        absolute;
        inset-inline-end:           var(--space-xs);
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1.25rem;
        height:          1.25rem;
        border-radius:   var(--radius-circle);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out);
    }

    .ac-toggle { border-radius: var(--radius-sm); }

    .ac-clear:hover,
    .ac-toggle:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    /* Compact: one dense row, the label inside on the left and the value on the right. */
    .ac-field.is-compact {
        gap:           var(--space-xs);
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        background:    var(--control-compact-bg);
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
        font-size:     var(--control-compact-font-size);
        box-sizing:    border-box;
        cursor:        text;
    }

    .ac-field.is-compact.has-toggle  { padding-inline-end: 0; }
    .ac-field.is-compact:hover       { background: var(--control-compact-bg-hover); }
    .ac-field.is-compact:focus-within { box-shadow: var(--shadow-focus-ring); }
    .ac-field.is-compact.ac-error    { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }

    .is-compact .ac-input,
    .is-compact .ac-input:focus {
        flex:          1;
        min-width:     0;
        height:        100%;
        padding:       0;
        font-size:     inherit;
        background:    none;
        border:        none;
        box-shadow:    none;
        text-overflow: ellipsis;
    }

    .is-compact .ac-input.is-labelled { text-align: end; }

    /* In the row after the value, not over its end. */
    .is-compact .ac-clear {
        position:    static;
        flex-shrink: 0;
    }

    .is-compact .ac-toggle {
        position:      static;
        width:         1.25rem;
        height:        100%;
        border-radius: 0;
    }

</style>
