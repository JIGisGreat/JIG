<!-- A colour: a swatch that opens ColourPanel under it, and beside it a field with its hex to type one
     into. The owner's `trigger` takes the place of both, the whole button. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import ColourPanel from './ColourPanel.svelte';
    import FieldHint   from './FieldHint.svelte';
    import PickerPanel from './PickerPanel.svelte';
    import TextField   from './TextField.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:    string;
        helper?:   string;
        error?:    string;
        value?:    string;      // hex colour, e.g. '#FF0000' or '#FF000080'
        trigger?:  Snippet;
        /** A trigger the height of the compact controls beside it. */
        compact?:  boolean;
        /** The trigger takes all the width it's given (a node's colour socket). */
        fill?:     boolean;
        onchange?: (colour: string) => void;
        onsave?:   () => void;
        oncancel?: () => void;
    }

    let {
        label,
        helper,
        error,
        value    = $bindable('#000000'),
        trigger,
        compact  = false,
        fill     = false,
        onchange,
        onsave,
        oncancel,
    }: Props = $props();

    const _uid = `cp-${Math.floor(Math.random() * 1e8)}`;

    let trigger_el: HTMLButtonElement | undefined = $state();
    let open        = $state(false);
    let panel_style = $state('');

    // A hex typed into the field, with or without its #: kept if it's a colour, else put back.
    function typed(e: Event) {
        const input = e.currentTarget as HTMLInputElement;
        const hex = input.value.trim().replace(/^#?/, '#');
        if (/^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(hex)) {
            const full = hex.length === 4 ? '#' + [...hex.slice(1)].map((c) => c + c).join('') : hex;
            value = full;
            onchange?.(full);
        }
        input.value = value.toUpperCase();
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (open) open = false;
        else {
            if (trigger_el) panel_style = popup_below(trigger_el.getBoundingClientRect(), 4, 340);
            open = true;
        }
    }

</script>

<div class="cp-field" class:is-fill={fill}>

    {#if label}
        <label class="cp-label" for={_uid}>{label}</label>
    {/if}

    {#if trigger}
        <button
            id={_uid}
            type="button"
            bind:this={trigger_el}
            class="cp-trigger"
            class:is-fill={fill}
            aria-haspopup="dialog"
            aria-expanded={open}
            onclick={toggle}
        >{@render trigger()}</button>
    {:else}
        <div class="cp-row" class:is-compact={compact}>
            <button
                type="button"
                bind:this={trigger_el}
                class="cp-swatch"
                style="--cp-colour: {value}"
                aria-label={label ? t('Choose {label}', { label }) : t('Choose a colour')}
                data-tooltip={tip('Choose a colour')}
                aria-haspopup="dialog"
                aria-expanded={open}
                onclick={toggle}
            ></button>
            <div class="cp-hex">
                <TextField
                    {compact}
                    id={_uid}
                    aria_label={label ? undefined : t('Hex colour')}
                    value={value.toUpperCase()}
                    onchange={typed}
                    onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') typed(e); }}
                />
            </div>
        </div>
    {/if}

    {#if open}
        <PickerPanel anchor={trigger_el} style={panel_style} role="dialog" aria-label={t('Colour picker')} onclose={() => (open = false)}>
            <ColourPanel bind:value {onchange} {onsave} {oncancel} onclose={() => (open = false)} />
        </PickerPanel>
    {/if}

    {#if error}
        <FieldHint variant="error">{error}</FieldHint>
    {:else if helper}
        <FieldHint>{helper}</FieldHint>
    {/if}

</div>

<style>

    .cp-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    /* As FormField's. */
    .cp-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    /* ---- The owner's trigger: the whole look, no box of the picker's round it ---- */

    .cp-trigger {
        all:           unset;
        box-sizing:    border-box;
        display:       inline-flex;
        cursor:        pointer;
        border-radius: var(--radius-sm);
    }

    .cp-field.is-fill   { flex: 1; min-width: 0; }
    .cp-trigger.is-fill { display: flex; width: 100%; }

    .cp-trigger:focus-visible { box-shadow: var(--shadow-focus-ring); }

    /* ---- A swatch, and the hex beside it ---- */

    .cp-row {
        --cp-height: 2.5rem;
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .cp-row.is-compact { --cp-height: var(--control-compact-height); }

    .cp-swatch {
        all:           unset;
        box-sizing:    border-box;
        flex-shrink:   0;
        width:         var(--cp-height);
        height:        var(--cp-height);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        background:    var(--cp-colour);
        cursor:        pointer;
    }

    .cp-swatch:hover         { border-color: var(--colour-border-strong); }
    .cp-swatch:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .cp-hex {
        flex:        1;
        min-width:   0;
        max-width:   8rem;
        font-family: var(--font-family-mono, monospace);
    }

</style>
