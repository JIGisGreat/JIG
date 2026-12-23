<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value?:      string;
        length?:     number;
        type?:       'numeric' | 'alphanumeric';
        masked?:     boolean;
        label?:      string;
        error?:      string;
        disabled?:   boolean;
        /** One dense row (`--control-compact-*`): the label on the left, small cells on the
            right, the error as a tooltip. */
        compact?:    boolean;
        /** Accessible name when there's no visible label. */
        aria_label?: string;
        onchange?:   (value: string) => void;
        oncomplete?: (value: string) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        value      = $bindable(''),
        length     = 6,
        type       = 'numeric',
        masked     = false,
        label,
        error,
        disabled   = false,
        compact    = false,
        aria_label,
        onchange,
        oncomplete,
    }: Props = $props();

    const _uid = `pin-${Math.random().toString(36).slice(2, 7)}`;

    const layout = (v: string, n: number) => Array.from({ length: n }, (_, i) => v[i] ?? '');

    /** A character per cell. They follow `value` and `length` only when those differ from what
        the cells hold: rebuilt from the value it reported, which a parent passes back, they lost
        what was typed since, and emptying a middle cell would shift the rest left (B40). */
    let cells: string[] = $state(untrack(() => layout(value, length)));

    $effect.pre(() => {
        const v = value ?? '';
        const n = length;
        untrack(() => {
            if (cells.length !== n || v !== cells.join('')) cells = layout(v, n);
        });
    });

    function set_cell(idx: number, c: string) {
        cells = cells.map((x, i) => i === idx ? c : x);
    }

    let inputs: (HTMLInputElement | undefined)[] = $state([]);

    function sync() {
        value = cells.join('');
        onchange?.(value);
        if (cells.every(c => c !== '')) oncomplete?.(value);
    }

    function handle_input(e: Event, idx: number) {
        const raw  = (e.target as HTMLInputElement).value;
        const char = type === 'numeric'
            ? raw.replace(/\D/g, '').slice(-1)
            : raw.replace(/[^a-zA-Z0-9]/g, '').slice(-1).toUpperCase();

        set_cell(idx, char);
        sync();

        if (char && idx < length - 1) {
            inputs[idx + 1]?.focus();
            inputs[idx + 1]?.select();
        }
    }

    function handle_keydown(e: KeyboardEvent, idx: number) {
        if (e.key === 'Backspace') {
            if (cells[idx]) {
                set_cell(idx, '');
                sync();
            } else if (idx > 0) {
                set_cell(idx - 1, '');
                sync();
                inputs[idx - 1]?.focus();
                inputs[idx - 1]?.select();
            }
            e.preventDefault();
        } else if (e.key === 'ArrowLeft' && idx > 0) {
            inputs[idx - 1]?.focus();
        } else if (e.key === 'ArrowRight' && idx < length - 1) {
            inputs[idx + 1]?.focus();
        }
    }

    function handle_paste(e: ClipboardEvent, idx: number) {
        e.preventDefault();
        const text   = e.clipboardData?.getData('text') ?? '';
        const clean  = type === 'numeric'
            ? text.replace(/\D/g, '')
            : text.replace(/[^a-zA-Z0-9]/g, '').toUpperCase();
        const chars  = clean.slice(0, length - idx).split('');
        cells = cells.map((x, i) => i >= idx && i - idx < chars.length ? chars[i - idx] : x);
        sync();
        const next = Math.min(idx + chars.length, length - 1);
        inputs[next]?.focus();
        inputs[next]?.select();
    }

    function handle_focus(e: FocusEvent) {
        (e.target as HTMLInputElement).select();
    }

</script>

<div class="pi-root" class:pi-error={!!error} class:pi-disabled={disabled} class:is-compact={compact} data-tooltip={compact ? error : undefined}>
    {#if label}
        {#if compact}
            <CompactLabel text={label} id="{_uid}-label" fill />
        {:else}
            <span id="{_uid}-label" class="pi-label">{label}</span>
        {/if}
    {/if}

    <div class="pi-cells" role="group" aria-labelledby={label ? `${_uid}-label` : undefined} aria-label={label ? undefined : aria_label}>
        {#each cells as cell, i}
            <input
                class="pi-cell"
                style={surface}
                bind:this={inputs[i]}
                type={masked ? 'password' : 'text'}
                inputmode={type === 'numeric' ? 'numeric' : 'text'}
                maxlength={1}
                value={cell}
                {disabled}
                autocomplete="one-time-code"
                aria-label={t('Digit {n} of {length}', { n: i + 1, length })}
                oninput={(e) => handle_input(e, i)}
                onkeydown={(e) => handle_keydown(e, i)}
                onpaste={(e) => handle_paste(e, i)}
                onfocus={handle_focus}
            />
            {#if i === Math.floor(length / 2) - 1 && length > 4}
                <span class="pi-sep" aria-hidden="true">–</span>
            {/if}
        {/each}
    </div>

    {#if error && !compact}
        <p class="pi-error-msg" role="alert">{error}</p>
    {/if}
</div>

<style>

    .pi-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          fit-content;
        /* A phone's card is narrower than six cells: they shrink rather than overhang it. */
        max-width:      100%;
    }

    .pi-label {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .pi-cells {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .pi-cell {
        width:            2.75rem;
        min-width:        0;
        flex:             0 1 auto;
        height:           3rem;
        border:           var(--border-width-md) solid var(--colour-field-outline);
        border-radius:    calc(var(--radius-lg) * var(--field-roundness));
        background:       var(--colour-field-inner);
        color:            var(--colour-field-text);
        font-size:        var(--font-size-xl);
        font-weight:      var(--font-weight-semibold);
        text-align:       center;
        font-variant-numeric: tabular-nums;
        outline:          none;
        transition:       border-color var(--duration-fast) var(--ease-out),
                          box-shadow   var(--duration-fast) var(--ease-out);
        caret-color:      transparent;
    }

    .pi-cell:focus {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .pi-error .pi-cell {
        border-color: var(--colour-border-error);
    }

    .pi-error .pi-cell:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-error) 20%, transparent);
    }

    .pi-disabled .pi-cell {
        opacity:        0.45;
        pointer-events: none;
    }

    .pi-sep {
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-lg);
        user-select: none;
    }

    /* Compact: one row, the label on the left and the cells on the right. */
    .pi-root.is-compact {
        flex-direction: row;
        align-items:    center;
        gap:            var(--space-xs);
        width:          100%;
        min-width:      0;
        font-size:      var(--control-compact-font-size);
    }

    .is-compact .pi-cells { gap: var(--space-3xs); margin-inline-start: auto; }

    .is-compact .pi-cell {
        width:         calc(var(--control-compact-height) * 0.9);
        height:        var(--control-compact-height);
        padding:       0;
        font-size:     inherit;
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
    }

    .is-compact .pi-cell:hover { background: var(--control-compact-bg-hover); }
    .is-compact .pi-cell:focus { box-shadow: var(--shadow-focus-ring); }
    .is-compact.pi-error .pi-cell { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }
    .is-compact .pi-sep { font-size: inherit; }

    .pi-error-msg {
        font-size: var(--font-size-xs);
        color:     var(--colour-feedback-error);
        margin:    0;
    }

</style>
