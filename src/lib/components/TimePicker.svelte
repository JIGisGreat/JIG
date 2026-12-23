<!-- A time of day as `HH:MM`: a field that can be typed in (`9`, `930`, `5:30 pm`…) with two lists
     under it, the hours and the minutes every `step`, as most time pickers have. Picking an hour
     keeps the list open for the minutes; picking a minute keeps the time. A time that isn't one is
     put back on leaving the field; an empty field clears the time. -->
<script lang="ts">

    import CompactLabel  from './CompactLabel.svelte';
    import FormField     from './FormField.svelte';
    import Icon          from './Icon.svelte';
    import PickerPanel   from './PickerPanel.svelte';
    import PickerTrigger from './PickerTrigger.svelte';
    import TimeLists     from './TimeLists.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { parse_time } from '#lib/utils/calendar.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:       string;
        helper?:      string;
        error?:       string;
        placeholder?: string;
        value?:       string;
        disabled?:    boolean;
        /** Minutes between the listed minutes. */
        step?:        number;
        /** Dense single row with the label inside the field (node editors, panels, widgets);
            messages become a tooltip. */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        /** Only a clock button that opens the lists, beside a field that holds the time as text
            (a node's date input); `aria_label` names it. */
        icon_only?:   boolean;
        /** A time was typed or picked, or the field was emptied (''). */
        onchange?:    (value: string) => void;
        onkeydown?:   (e: KeyboardEvent) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        helper,
        error,
        placeholder = '--:--',
        value       = $bindable(''),
        disabled    = false,
        step        = 5,
        compact     = false,
        aria_label,
        icon_only   = false,
        onchange,
        onkeydown,
    }: Props = $props();

    const uid     = `tp-${Math.floor(Math.random() * 1e9)}`;
    const list_id = `${uid}-list`;
    const pad2    = (n: number) => String(n).padStart(2, '0');

    let wrap_el:  HTMLElement | undefined = $state();
    let input_el: HTMLInputElement | undefined = $state();
    let icon_el:  HTMLButtonElement | undefined = $state();
    // What the lists open under, and what a click outside them is outside of.
    const anchor_el = $derived(icon_only ? icon_el : wrap_el);
    let open        = $state(false);
    let panel_style = $state('');
    // What's being typed or picked, until it's kept or the field is left.
    let typed = $state<string | null>(null);

    const text    = $derived(typed ?? value ?? '');
    // The time the lists show: what's typed or picked, else the value.
    const shown   = $derived(parse_time(text));

    function now(): string {
        const d = new Date();
        return `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
    }

    // The time `by` steps from `t`, on the minutes listed, round the clock.
    function stepped(t: string, by: 1 | -1): string {
        const day = 24 * 60;
        const m   = Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
        const on  = by > 0 ? Math.floor(m / step) * step + step : Math.ceil(m / step) * step - step;
        const n   = ((on % day) + day) % day;
        return `${pad2(Math.floor(n / 60))}:${pad2(n % 60)}`;
    }

    function open_list() {
        if (disabled || open) return;
        if (anchor_el) panel_style = popup_below(anchor_el.getBoundingClientRect(), 4, 200);
        open = true;
    }

    function commit(v: string) {
        typed = null;
        open = false;
        if (v === (value ?? '')) return;
        value = v;
        onchange?.(v);
    }

    // Leaving the field (or Enter, or a click outside the lists) keeps a time that parses, clears
    // an empty one and puts back anything else.
    function settle() {
        if (typed === null) return void (open = false);
        const t = typed.trim();
        if (!t) return commit('');
        const v = parse_time(t);
        if (v) commit(v);
        else { typed = null; open = false; }
    }

    function pick_hour(h: string) {
        typed = `${h}:${shown?.slice(3) ?? '00'}`;
    }

    function pick_minute(m: string) {
        commit(`${shown?.slice(0, 2) ?? now().slice(0, 2)}:${m}`);
    }

    function handle_input(e: Event) {
        typed = (e.currentTarget as HTMLInputElement).value;
        if (!open) open_list();
    }

    function handle_keydown(e: KeyboardEvent) {
        onkeydown?.(e);
        if (e.isComposing) return;
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            if (!open) return open_list();
            typed = stepped(shown ?? now(), e.key === 'ArrowDown' ? 1 : -1);
        } else if (e.key === 'Enter') {
            e.preventDefault();
            settle();
            input_el?.blur();
        } else if (e.key === 'Escape' && (open || typed !== null)) {
            e.preventDefault();
            e.stopPropagation();
            drop();
        }
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (open) settle();
        else {
            open_list();
            if (!icon_only) input_el?.focus();
        }
    }

    function drop() {
        typed = null;
        open = false;
    }

</script>

<FormField label={icon_only ? undefined : label} {helper} {error} {disabled} compact={compact || icon_only} fit={icon_only} id={uid}>

    {#if icon_only}
        <PickerTrigger bind:el={icon_el} {open} {disabled} icon_only icon="lucide:clock" {aria_label} onclick={toggle} />
    {:else}
        <div
            bind:this={wrap_el}
            class="tp-wrap"
            style={compact ? surface : undefined}
            class:is-compact={compact}
            class:is-open={open}
            class:is-error={!!error}
            class:is-disabled={disabled}
        >
            {#if compact && label}
                <CompactLabel text={label} for={uid} max="50%" />
            {/if}
            <input
                bind:this={input_el}
                class="tp-input"
                style={compact ? undefined : surface}
                class:is-labelled={compact && label}
                id={uid}
                type="text"
                autocomplete="off"
                role="combobox"
                aria-label={label ? undefined : aria_label}
                aria-expanded={open}
                aria-controls={list_id}
                aria-invalid={!!error}
                {placeholder}
                {disabled}
                value={text}
                onfocus={open_list}
                onclick={open_list}
                oninput={handle_input}
                onkeydown={handle_keydown}
                onblur={settle}
            />
            <button type="button" class="tp-icon" tabindex="-1" aria-hidden="true" {disabled} onclick={toggle}>
                <Icon icon="lucide:clock" size={compact ? '0.75rem' : '1rem'} colour="currentColor" />
            </button>
        </div>
    {/if}

    {#if open}
        <!-- A pointer down here would blur the field and keep what's typed before the click. -->
        <PickerPanel
            anchor={anchor_el}
            style={panel_style}
            compact={compact || icon_only}
            id={list_id}
            role="group"
            aria-label={label ?? aria_label ?? t('Time')}
            onpointerdown={(e) => e.preventDefault()}
            onclose={settle}
            onescape={drop}
        >
            <TimeLists time={shown ?? now()} selected={shown} {step} compact={compact || icon_only}
                onhour={pick_hour} onminute={pick_minute} />
        </PickerPanel>
    {/if}

</FormField>

<style>

    /* ---- Field ---- */

    .tp-wrap {
        position: relative;
        width:    100%;
    }

    .tp-input {
        display:       block;
        width:         100%;
        height:        2.5rem;
        padding-block:       0;
        padding-inline:       var(--space-sm) 2.25rem;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-regular);
        font-variant-numeric: tabular-nums;
        color:         var(--colour-text-input);
        background:    var(--colour-bg-surface);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        outline:       none;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .tp-input::placeholder {
        color:   var(--colour-text-secondary);
        opacity: 0.65;
    }

    .tp-input:hover:not(:disabled) {
        border-color: var(--colour-border-strong);
    }

    .tp-input:focus {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .is-error .tp-input,
    .is-error .tp-input:hover:not(:disabled),
    .is-error .tp-input:focus {
        border-color: var(--colour-border-error);
    }

    .is-error .tp-input:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-error) 20%, transparent);
    }

    .is-disabled .tp-input {
        background: var(--colour-state-disabled-bg);
        color:      var(--colour-state-disabled-text);
        cursor:     not-allowed;
        opacity:    0.85;
    }

    /* ---- Clock button ---- */

    .tp-icon {
        all:         unset;
        position:    absolute;
        inset-inline-end:       var(--space-sm);
        top:         50%;
        transform:   translateY(-50%);
        display:     flex;
        align-items: center;
        color:       var(--colour-text-tertiary);
        cursor:      pointer;
    }

    .tp-icon:hover:not(:disabled) { color: var(--colour-text-primary); }

    /* ---- Compact ---- */

    .tp-wrap.is-compact {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        font-size:     var(--control-compact-font-size);
        background:    var(--control-compact-bg);
        border-radius: var(--control-compact-radius);
        box-sizing:    border-box;
    }

    .tp-wrap.is-compact:hover        { background: var(--control-compact-bg-hover); }
    .tp-wrap.is-compact:focus-within,
    .tp-wrap.is-compact.is-open      { box-shadow: var(--shadow-focus-ring); }
    .tp-wrap.is-compact.is-error     { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }

    .is-compact .tp-input,
    .is-compact .tp-input:hover,
    .is-compact .tp-input:focus {
        flex:        1;
        min-width:   0;
        height:      auto;
        padding:     0;
        font-size:   inherit;
        line-height: var(--font-leading-none);
        background:  none;
        border:      none;
        box-shadow:  none;
    }

    .is-compact .tp-icon { position: static; transform: none; }

    .is-compact .tp-input.is-labelled { text-align: end; }

</style>
