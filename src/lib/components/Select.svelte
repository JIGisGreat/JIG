<!-- A choice from a list: a trigger showing the chosen option, its icon before it, and a panel of
     every option with a search field over a long list. Up or Down on the trigger opens it, as
     Enter and Space do, pointing at the option chosen; then they move through the options and
     Enter or Space picks one (`PickerList`). -->
<script lang="ts">

    import FormField     from './FormField.svelte';
    import Icon          from './Icon.svelte';
    import PickerList, { type PickerGroup } from './PickerList.svelte';
    import PickerPanel   from './PickerPanel.svelte';
    import PickerTrigger from './PickerTrigger.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    export interface SelectOption {
        value:        string;
        label:        string;
        description?: string;
        /** An icon before its label, here and on the trigger, in `icon_colour` (the text's by default). */
        icon?:        string;
        icon_colour?: string;
        disabled?:    boolean;
    }

    interface Props {
        options:      SelectOption[];
        /** The options shown under headings, some folded away (`PickerGroup`); `options` is still
            every one, for the trigger. */
        groups?:      PickerGroup[];
        value?:       string;
        label?:       string;
        placeholder?: string;
        helper?:      string;
        error?:       string;
        required?:    boolean;
        disabled?:    boolean;
        tooltip?:     string;
        /** Dense single row with the label inside the trigger (node editors, panels). */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        /** A search field over the options; on by default for a long list. */
        search?:      boolean;
        onchange?:    (option: SelectOption | undefined) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        options,
        groups:     given_groups,
        value       = $bindable(undefined),
        label,
        placeholder: given_placeholder,
        helper,
        error,
        required    = false,
        disabled    = false,
        tooltip,
        compact     = false,
        aria_label,
        search,
        onchange,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Select an option'));

    /** How many options a list has before it gets a search field by default. */
    const SEARCH_FROM = 8;

    const _uid   = `sel-${Math.floor(Math.random() * 1e8)}`;
    const msg_id = `${_uid}-msg`;

    let trigger_el: HTMLButtonElement | undefined = $state();
    let open        = $state(false);
    let panel_style = $state('');
    // The option the keys point at (`PickerList`).
    let active      = $state<string | null>(null);

    const selected = $derived(options.find(o => o.value === value));
    const groups   = $derived(given_groups ?? [{ items: options }]);

    /** Opened by key, it points at the option chosen. */
    function open_panel(by_key: boolean) {
        active = by_key ? (value ?? null) : null;
        if (trigger_el) {
            const r = trigger_el.getBoundingClientRect();
            panel_style = compact
                ? `${popup_below(r, 4, 200)};min-width:${r.width}px`
                : popup_below(r, 4, 200, true);
        }
        open = true;
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (disabled) return;
        // A click made by Enter or Space has no detail.
        if (open) open = false; else open_panel(e.detail === 0);
    }

    let list: PickerList | undefined = $state();
    let active_desc = $state<string>();
    // Space picked on its way down: its way up is swallowed, or a browser that clicks a button
    // then would open the list again.
    let space_pick = false;

    function keyup(e: KeyboardEvent) {
        if (space_pick && e.key === ' ') e.preventDefault();
        space_pick = false;
    }

    function keydown(e: KeyboardEvent) {
        // Open, the list's keys: the trigger keeps focus (a closing list, still fading, has none).
        if (open) {
            if (list?.keys(e)) {
                e.stopPropagation();
                space_pick = e.key === ' ' && !open;
            }
            return;
        }
        if (disabled || e.defaultPrevented || e.ctrlKey || e.metaKey || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp')) return;
        e.preventDefault();
        e.stopPropagation();
        open_panel(true);
    }

    function select_option(option: SelectOption) {
        value = option.value;
        onchange?.(option);
        open = false;
    }

</script>

<FormField {label} {helper} {error} {required} {disabled} {tooltip} {compact} id={_uid}>
    <PickerTrigger
        {surface}
        id={_uid}
        bind:el={trigger_el}
        {open}
        error={!!error}
        {disabled}
        {compact}
        {label}
        placeholder={!selected}
        {required}
        controls="{_uid}-panel"
        describedby={error || helper ? msg_id : undefined}
        aria_label={compact && label ? t('{label}: {value}', { label, value: selected?.label ?? placeholder ?? '' }) : aria_label}
        onclick={toggle}
        onkeydown={keydown}
        onkeyup={keyup}
        activedescendant={open ? active_desc : undefined}
    >
        {#if selected?.icon}
            <span class="sel-icon"><Icon icon={selected.icon} size={compact ? '0.75rem' : '1rem'} colour={selected.icon_colour ?? 'currentColor'} /></span>
        {/if}
        {selected ? selected.label : placeholder}
    </PickerTrigger>

    {#if open}
        <PickerPanel id="{_uid}-panel" anchor={trigger_el} style={panel_style} {compact} onclose={() => (open = false)}>
            <PickerList
                {groups}
                selected={value}
                search={search ?? options.length >= SEARCH_FROM}
                {compact}
                aria_label={label ?? aria_label}
                bind:this={list}
                bind:active
                onactive={(id) => (active_desc = id)}
                onpick={(o) => select_option(o as SelectOption)}
            />
        </PickerPanel>
    {/if}
</FormField>

<style>

    .sel-icon {
        display:        inline-flex;
        margin-inline-end:   var(--space-2xs);
        vertical-align: -0.125em;
    }

</style>
