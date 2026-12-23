<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:       string;
        helper?:      string;
        error?:       string;
        placeholder?: string;
        value?:       number;
        min?:         number;
        max?:         number;
        disabled?:    boolean;
        /** One dense row (`--control-compact-*`): the label inside on the left, then −, the
            number and +; the helper or error as a tooltip. */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        onchange?:    (value: number | undefined) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        helper,
        error,
        placeholder,
        value    = $bindable(),
        min,
        max,
        disabled = false,
        compact  = false,
        aria_label,
        onchange,
    }: Props = $props();

    const uid = `ci-${Math.floor(Math.random() * 1e9)}`;

    let display = $state(value !== undefined ? String(value) : '');

    $effect(() => {
        display = value !== undefined ? String(value) : '';
    });

    function clamp(n: number): number {
        if (min !== undefined && n < min) return min;
        if (max !== undefined && n > max) return max;
        return n;
    }

    function commit(n: number | undefined) {
        const next  = n !== undefined ? clamp(n) : undefined;
        display     = next !== undefined ? String(next) : '';
        value       = next;
        onchange?.(next);
    }

    function handle_input(e: Event) {
        const raw   = (e.target as HTMLInputElement).value;
        const clean = raw.replace(/[^0-9]/g, '');
        commit(clean ? parseInt(clean, 10) : undefined);
    }

    function increment() { commit((value ?? 0) + 1); }
    function decrement() { commit((value ?? 0) - 1); }

</script>

{#snippet step(dir: -1 | 1)}
    <button
        class="counter-btn"
        type="button"
        {disabled}
        onclick={dir === 1 ? increment : decrement}
        aria-label={dir === 1 ? t('Increment') : t('Decrement')}
    >
        <Icon icon={dir === 1 ? 'lucide:plus' : 'lucide:minus'} size={compact ? '0.75rem' : '1rem'} colour="currentColor" />
    </button>
{/snippet}

{#snippet input()}
    <input
        class="counter-input"
        style={compact ? undefined : surface}
        id={uid}
        type="text"
        inputmode="numeric"
        {placeholder}
        {disabled}
        value={display}
        oninput={handle_input}
        aria-label={label ? undefined : aria_label}
        aria-invalid={!!error}
    />
{/snippet}

{#if compact}
    <div class="counter-compact" style={surface} class:is-error={!!error} class:is-disabled={disabled} data-tooltip={error ?? helper}>
        {#if label}<CompactLabel text={label} for={uid} fill />{/if}
        {@render step(-1)}
        {@render input()}
        {@render step(1)}
    </div>
{:else}
<div class="counter-field">

    {#if label}
        <label class="counter-label" for={uid}>{label}</label>
    {/if}

    <div class="counter-row">

        <div
            class="counter-wrap"
            class:is-error={!!error}
            class:is-disabled={disabled}
        >
            {@render input()}
        </div>

        <div class="counter-buttons">
            {@render step(-1)}
            {@render step(1)}
        </div>

    </div>

    {#if error}
        <span class="counter-msg counter-msg-error" role="alert">{error}</span>
    {:else if helper}
        <span class="counter-msg counter-msg-helper">{helper}</span>
    {/if}

</div>
{/if}

<style>

    .counter-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    /* ---- Label ---- */

    .counter-label {
        display:     flex;
        align-items: center;
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    /* ---- Row ---- */

    .counter-row {
        display: flex;
        gap:     var(--space-xs);
    }

    /* ---- Input ---- */

    .counter-wrap {
        position: relative;
        flex:     1;
    }

    .counter-input {
        display:       block;
        width:         100%;
        height:        2.5rem;
        padding:       0 var(--space-sm);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-regular);
        /* A number field's colours and roundness (docs/library/themes.md#controls). */
        color:         var(--colour-number-text);
        background:    var(--colour-number-inner);
        border:        var(--border-width-sm) solid var(--colour-number-outline);
        border-radius: calc(var(--radius-lg) * var(--number-roundness));
        outline:       none;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .counter-input::placeholder {
        color:   var(--colour-text-secondary);
        opacity: 0.65;
    }

    .counter-input:hover:not(:disabled) {
        border-color: var(--colour-border-strong);
    }

    .counter-input:focus {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .is-error .counter-input,
    .is-error .counter-input:hover:not(:disabled),
    .is-error .counter-input:focus {
        border-color: var(--colour-border-error);
    }
    .is-error .counter-input:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-error) 20%, transparent);
    }

    .is-disabled .counter-input {
        background: var(--colour-state-disabled-bg);
        color:      var(--colour-state-disabled-text);
        cursor:     not-allowed;
        opacity:    0.85;
    }

    /* ---- Buttons ---- */

    .counter-buttons {
        display: flex;
        gap:     var(--space-xs);
    }

    .counter-btn {
        all:            unset;
        box-sizing:     border-box;
        display:        flex;
        align-items:    center;
        justify-content: center;
        width:          2.5rem;
        height:         2.5rem;
        /* A button's (docs/library/themes.md#controls). */
        border-radius:  calc(var(--radius-md) * var(--button-roundness));
        border:         var(--border-width-sm) solid var(--colour-button-outline);
        background:     var(--colour-button-inner);
        color:          var(--colour-button-text);
        cursor:         pointer;
        flex-shrink:    0;
        transition:     background     var(--duration-fast) var(--ease-out),
                        border-color   var(--duration-fast) var(--ease-out),
                        color          var(--duration-fast) var(--ease-out);
    }

    .counter-btn:hover:not(:disabled) {
        background:   var(--colour-state-hover);
        border-color: var(--colour-text-secondary);
    }

    .counter-btn:disabled {
        opacity: 0.5;
        cursor:  not-allowed;
    }

    /* ---- Compact: one row, the label on the left, − number + on the right ---- */

    .counter-compact {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        width:         100%;
        min-width:     0;
        height:        var(--control-compact-height);
        padding-block:       0;
        padding-inline:       var(--control-compact-padding) var(--space-3xs);
        font-size:     var(--control-compact-font-size);
        background:    var(--control-compact-bg);
        border-radius: calc(var(--control-compact-radius) * var(--number-roundness));
        box-sizing:    border-box;
    }

    .counter-compact:hover        { background: var(--control-compact-bg-hover); }
    .counter-compact:focus-within { box-shadow: var(--shadow-focus-ring); }
    .counter-compact.is-error     { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }
    .counter-compact.is-disabled  { opacity: 0.5; }

    .counter-compact .counter-input,
    .counter-compact .counter-input:hover,
    .counter-compact .counter-input:focus {
        width:      4ch;
        height:     100%;
        padding:    0;
        font-size:  inherit;
        text-align: center;
        background: none;
        border:     none;
        box-shadow: none;
    }

    .counter-compact > .counter-btn:first-of-type { margin-inline-start: auto; }

    .counter-compact .counter-btn {
        width:         calc(var(--control-compact-height) - 0.25rem);
        height:        calc(var(--control-compact-height) - 0.25rem);
        border:        none;
        background:    none;
        border-radius: calc(var(--control-compact-radius) * var(--button-tool-roundness));
    }

    .counter-compact .counter-btn:hover:not(:disabled) {
        background: color-mix(in srgb, var(--control-compact-bg-hover), var(--colour-text-primary) 8%);
    }

    /* ---- Message ---- */

    .counter-msg {
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-snug);
    }

    .counter-msg-error  { color: var(--colour-feedback-error-text); }
    .counter-msg-helper { color: var(--colour-text-secondary); }

</style>
