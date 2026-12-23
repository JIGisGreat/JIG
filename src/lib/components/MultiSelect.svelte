<!-- Several choices from a list: the chosen ones as chips in the trigger, each with a remove
     button, and a panel with a search field over the options, up to `max` of them. -->
<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import { ranked } from '#lib/utils/search.ts';
    import FormField    from './FormField.svelte';
    import Icon         from './Icon.svelte';
    import PickerPanel  from './PickerPanel.svelte';
    import PickerSearch from './PickerSearch.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface MultiSelectOption {
        value:     string;
        label:     string;
        disabled?: boolean;
    }

    interface Props {
        options:      MultiSelectOption[];
        value?:       string[];
        label?:       string;
        placeholder?: string;
        error?:       string;
        helper?:      string;
        disabled?:    boolean;
        max?:         number;
        /** One dense row (`--control-compact-*`): the label inside on the left, small chips after
            it, the helper or error as a tooltip. */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        onchange?:    (values: string[]) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        options,
        value       = $bindable([]),
        label,
        placeholder: given_placeholder,
        error,
        helper,
        disabled    = false,
        max,
        compact     = false,
        aria_label,
        onchange,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Select…'));

    let open        = $state(false);
    let trigger_el: HTMLElement | undefined = $state();
    let panel_style = $state('');
    let query       = $state('');

    const selected_options = $derived(options.filter(o => value.includes(o.value)));

    const filtered = $derived(
        ranked(options, query, o => [o.label])
    );

    const _uid   = `ms-${Math.floor(Math.random() * 1e8)}`;
    const msg_id = $derived(`${_uid}-msg`);

    function open_panel() {
        if (trigger_el) panel_style = popup_below(trigger_el.getBoundingClientRect(), 4, 240, true);
        open        = true;
        query       = '';
    }

    function close() {
        open  = false;
        query = '';
    }

    function toggle(opt_value: string) {
        const next = value.includes(opt_value)
            ? value.filter(v => v !== opt_value)
            : (max && value.length >= max ? value : [...value, opt_value]);
        value = next;
        onchange?.(next);
    }

    function remove(opt_value: string, e: MouseEvent) {
        e.stopPropagation();
        const next = value.filter(v => v !== opt_value);
        value = next;
        onchange?.(next);
    }

</script>

<FormField {label} {helper} {error} {disabled} {compact} id={_uid}>
    <div
        id={_uid}
        class="ms-trigger"
        style={surface}
        class:is-open={open}
        class:is-error={!!error}
        class:has-label={!!label}
        class:is-disabled={disabled}
        class:is-compact={compact}
        bind:this={trigger_el}
        role="combobox"
        aria-expanded={open}
        aria-controls={open ? `${_uid}-panel` : undefined}
        aria-haspopup="listbox"
        aria-label={label ?? aria_label}
        aria-disabled={disabled}
        aria-describedby={(error || helper) && !compact ? msg_id : undefined}
        tabindex={disabled ? -1 : 0}
        onclick={(e) => { e.stopPropagation(); if (!disabled) { open ? close() : open_panel(); } }}
        onkeydown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !disabled) {
                e.preventDefault();
                open ? close() : open_panel();
            }
        }}
    >
        {#if compact && label}<CompactLabel text={label} max="50%" />{/if}
        <div class="ms-chips">
            {#each selected_options as opt (opt.value)}
                <span class="ms-chip">
                    <span class="ms-chip-label">{opt.label}</span>
                    {#if !disabled}
                        <button
                            class="ms-chip-remove"
                            type="button"
                            aria-label={t('Remove {name}', { name: opt.label })}
                            onclick={(e) => remove(opt.value, e)}
                        >
                            <Icon icon="lucide:x" size="0.75rem" colour="currentColor" />
                        </button>
                    {/if}
                </span>
            {/each}
            {#if selected_options.length === 0}
                <span class="ms-placeholder">{placeholder}</span>
            {/if}
        </div>
        <span class="ms-arrow" aria-hidden="true">
            <Icon icon="lucide:chevron-down" size={compact ? '0.75rem' : '1rem'} colour="var(--colour-text-secondary)" />
        </span>
    </div>

    {#if open}
        <PickerPanel id="{_uid}-panel" anchor={trigger_el} style="{panel_style};max-height:16rem" {compact} onclose={close}>
            <PickerSearch bind:value={query} />

            <div class="ms-options" role="listbox" aria-multiselectable="true" aria-label={label}>
                {#each filtered as opt (opt.value)}
                    {@const is_selected = value.includes(opt.value)}
                    {@const is_maxed    = !is_selected && !!max && value.length >= max}
                    <button
                        class="ms-option"
                        class:is-selected={is_selected}
                        disabled={opt.disabled || is_maxed}
                        role="option"
                        aria-selected={is_selected}
                        type="button"
                        onclick={(e) => { e.stopPropagation(); toggle(opt.value); }}
                    >
                        <span class="ms-check" aria-hidden="true">
                            {#if is_selected}
                                <Icon icon="lucide:check" size="0.75rem" colour="currentColor" />
                            {/if}
                        </span>
                        <span class="ms-option-label">{opt.label}</span>
                    </button>
                {:else}
                    <p class="ms-empty">{t('No results')}</p>
                {/each}
            </div>

            {#if max}
                <div class="ms-footer">{t(['{n} / {max} selected', '{n} / {max} selected'], { n: value.length, max })}</div>
            {/if}
        </PickerPanel>
    {/if}
</FormField>

<style>

    .ms-trigger {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    2.5rem;
        padding:       var(--space-xs) var(--space-sm);
        background:    var(--colour-pulldown-inner);
        border:        var(--border-width-sm) solid var(--colour-pulldown-outline);
        border-radius: calc(var(--radius-xl) * var(--pulldown-roundness));
        cursor:        pointer;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .ms-trigger:hover:not(.is-disabled) { border-color: var(--colour-border-strong); }
    .ms-trigger:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }
    .ms-trigger.is-open    { border-color: var(--colour-border-focus); box-shadow: var(--shadow-focus-ring); }
    .ms-trigger.is-error   { border-color: var(--colour-border-error); }
    .ms-trigger.is-disabled { opacity: 0.6; cursor: not-allowed; }

    .ms-chips {
        flex:      1;
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-2xs);
        min-width: 0;
    }

    .ms-placeholder {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        opacity:     0.65;
    }

    .ms-chip {
        display:       inline-flex;
        align-items:   center;
        gap:           var(--space-3xs);
        height:        1.5rem;
        padding:       0 var(--space-xs);
        border-radius: var(--radius-pill);
        background:    var(--colour-state-hover);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-xs);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-secondary);
        white-space:   nowrap;
    }

    .ms-chip-remove {
        display:     flex;
        align-items: center;
        background:  none;
        border:      none;
        padding:     0;
        cursor:      pointer;
        color:       currentColor;
        opacity:     0.7;
        transition:  opacity var(--duration-fast) var(--ease-out);
    }

    .ms-chip-remove:hover { opacity: 1; }

    .ms-arrow {
        display:     flex;
        align-items: center;
        flex-shrink: 0;
        transition:  transform var(--duration-fast) var(--ease-out);
    }

    .ms-trigger.is-open .ms-arrow { transform: rotate(180deg); }

    /* Compact: one row that wraps as chips are added, the label inside on the left. */
    .ms-trigger.is-compact {
        gap:           var(--space-2xs);
        min-height:    var(--control-compact-height);
        padding:       0.125rem var(--control-compact-padding);
        font-size:     var(--control-compact-font-size);
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--pulldown-roundness));
    }

    .ms-trigger.is-compact:hover:not(.is-disabled) { background: var(--control-compact-bg-hover); }
    .ms-trigger.is-compact.is-error { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }

    .is-compact .ms-chips       { gap: var(--space-3xs); }
    .ms-trigger.is-compact.has-label .ms-chips { justify-content: flex-end; }
    .is-compact .ms-placeholder { font-size: inherit; line-height: var(--font-leading-none); }
    .is-compact .ms-chip {
        height:      calc(var(--control-compact-height) - 0.25rem);
        padding:     0 var(--space-2xs);
        font-size:   inherit;
        font-weight: var(--font-weight-regular);
        color:       var(--colour-text-primary);
    }

    .ms-options {
        flex:           1;
        overflow-y:     auto;
        padding:        var(--space-2xs);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .ms-option {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        2.25rem;
        padding:       0 var(--space-sm);
        border-radius: var(--radius-lg);
        border:        none;
        background:    none;
        cursor:        pointer;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        color:         var(--colour-text-secondary);
        text-align:    start;
        width:         100%;
        transition:    background var(--duration-fast) var(--ease-out),
                       color      var(--duration-fast) var(--ease-out);
    }

    .ms-option:hover:not(:disabled) {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .ms-option.is-selected { color: var(--colour-primary); }
    .ms-option:disabled    { opacity: 0.4; cursor: not-allowed; }

    .ms-check {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1rem;
        height:          1rem;
        flex-shrink:     0;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-xs);
        background:      var(--colour-bg-surface);
        transition:      background      var(--duration-fast) var(--ease-out),
                         border-color   var(--duration-fast) var(--ease-out);
    }

    .ms-option.is-selected .ms-check {
        background:   var(--colour-primary);
        border-color: var(--colour-primary);
        color:        var(--colour-primary-subtle);
    }

    .ms-option-label { flex: 1; }

    .ms-empty {
        padding:     var(--space-md);
        text-align:  center;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
    }

    .ms-footer {
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
        padding:     var(--space-xs) var(--space-md);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
        text-align:  end;
        flex-shrink: 0;
    }

</style>
