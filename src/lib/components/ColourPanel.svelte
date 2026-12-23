<!-- ColourPicker's panel: a square of saturation and value with a hue bar (`ColourSquare`), the
     colour as hex and its opacity, the theme's colours, and Save and Cancel when the owner saves
     by hand. Every change is the value at once. -->
<script lang="ts">

    import ColourSquare from './ColourSquare.svelte';
    import Icon from './Icon.svelte';
    import { hex_to_hsv, hsv_to_hex } from '#lib/utils/hsv.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const THEME_COLOURS = [
        '#757682', '#B79280', '#EF4444', '#FF6B3E', '#FBB931', '#84CC16',
        '#0ABF87', '#14B8A6', '#0694A2', '#00E1E2', '#3F83F8', '#6937E2',
        '#D946EF', '#E05362', '#FCA5A5', '#1E429F', '#04503E', '#7B2036',
    ];

    interface Props {
        /** Hex, e.g. '#FF0000' or '#FF000080'. */
        value:     string;
        onchange?: (colour: string) => void;
        onsave?:   () => void;
        oncancel?: () => void;
        /** After Save or Cancel. */
        onclose:   () => void;
    }

    let { value = $bindable(), onchange, onsave, oncancel, onclose }: Props = $props();

    let hue          = $state(0);
    let sat          = $state(1.0);
    let val          = $state(0.5);
    let alpha        = $state(1.0);
    let last_emitted = '';
    let hex_input    = $state('');

    function sync_from_hex(hex: string) {
        const hsv = hex_to_hsv(hex);
        if (!hsv) return;
        [hue, sat, val, alpha] = hsv;
        hex_input = (hex.startsWith('#') ? hex : '#' + hex).slice(0, 7).toUpperCase();
    }

    const colour = $derived(hsv_to_hex(hue, sat, val, alpha));

    if (value) sync_from_hex(value);

    function emit_change() {
        last_emitted = colour;
        value        = colour;
        hex_input    = colour.slice(0, 7).toUpperCase();
        onchange?.(colour);
    }

    // Follows a value changed from outside, not the one it just set.
    $effect(() => { if (value && value !== last_emitted) sync_from_hex(value); });

    // ---- Hex and opacity ----

    function handle_hex_input(e: Event) {
        hex_input = (e.target as HTMLInputElement).value;
    }

    function handle_hex_blur() {
        const raw = hex_input.startsWith('#') ? hex_input : '#' + hex_input;
        if (hex_to_hsv(raw)) { sync_from_hex(raw); emit_change(); }
        else hex_input = (value ?? '#000000').slice(0, 7).toUpperCase();
    }

    function handle_opacity_input(e: Event) {
        const raw = parseInt((e.target as HTMLInputElement).value.replace('%', ''), 10);
        alpha = Math.min(100, Math.max(0, isNaN(raw) ? 100 : raw)) / 100;
        emit_change();
    }

    function pick_theme(c: string) {
        sync_from_hex(c);
        emit_change();
    }

</script>

<div class="cp-panel">
    <ColourSquare bind:hue bind:sat bind:val onchange={emit_change} />

    <!-- Hex + opacity inputs -->
    <div class="cp-inputs">
        <div class="cp-input-wrap cp-hex-wrap">
            <input
                class="cp-input"
                type="text"
                maxlength={7}
                value={hex_input}
                oninput={handle_hex_input}
                onblur={handle_hex_blur}
                aria-label={t('Hex colour')}
            />
        </div>
        <div class="cp-input-wrap cp-opacity-wrap">
            <input
                class="cp-input"
                type="text"
                value="{Math.round(alpha * 100)}%"
                oninput={handle_opacity_input}
                aria-label={t('Opacity')}
            />
        </div>
    </div>

    <!-- Preset swatches -->
    <div class="cp-swatches">
        {#each THEME_COLOURS as swatch}
            {@const is_active = colour.slice(0, 7).toLowerCase() === swatch.toLowerCase()}
            <button
                type="button"
                class="cp-swatch-btn"
                style="background: {swatch}"
                aria-label={swatch}
                aria-pressed={is_active}
                onclick={() => pick_theme(swatch)}
            >
                {#if is_active}
                    <Icon icon="lucide:check" size="0.625rem" colour="white" />
                {/if}
            </button>
        {/each}
    </div>

    <!-- Save / Cancel -->
    {#if onsave}
        <div class="cp-actions">
            <button type="button" class="cp-cancel" onclick={() => { oncancel?.(); onclose(); }}>
                {t('Cancel')}
            </button>
            <button type="button" class="cp-save" onclick={() => { onsave?.(); onclose(); }}>
                {t('Save')}
            </button>
        </div>
    {/if}
</div>

<style>

    .cp-panel {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        width:          17rem;
        padding:        var(--space-md);
    }

    /* ---- Inputs ---- */

    .cp-inputs {
        display: flex;
        gap:     var(--space-2xs);
    }

    .cp-input-wrap {
        flex: 1;
    }

    .cp-opacity-wrap {
        flex: 0 0 3.75rem;
    }

    .cp-input {
        display:       block;
        width:         100%;
        height:        2rem;
        padding:       0 var(--space-xs);
        font-family:   var(--font-family-mono, monospace);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-secondary);
        background:    var(--colour-bg-surface);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        outline:       none;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out);
    }

    .cp-input:focus { border-color: var(--colour-border-focus); }

    /* ---- Swatches ---- */

    .cp-swatches {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-2xs);
    }

    .cp-swatch-btn {
        all:            unset;
        box-sizing:     border-box;
        width:          1.25rem;
        height:         1.25rem;
        border-radius:  var(--radius-sm);
        cursor:         pointer;
        display:        flex;
        align-items:    center;
        justify-content: center;
        box-shadow:     inset 0 0 0 1px rgba(0,0,0,0.1);
        transition:     transform var(--duration-fast) var(--ease-out),
                        box-shadow var(--duration-fast) var(--ease-out);
    }

    .cp-swatch-btn:hover { transform: scale(1.12); box-shadow: 0 0 0 2px var(--colour-border-focus); }

    /* ---- Actions ---- */

    .cp-actions {
        display:         flex;
        gap:             var(--space-xs);
        justify-content: flex-end;
    }

    .cp-cancel,
    .cp-save {
        all:           unset;
        box-sizing:    border-box;
        display:       inline-flex;
        align-items:   center;
        height:        1.75rem;
        padding:       0 var(--space-sm);
        border-radius: var(--radius-md);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-xs);
        font-weight:   var(--font-weight-semibold);
        cursor:        pointer;
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .cp-cancel {
        border: var(--border-width-sm) solid var(--colour-border-default);
        color:  var(--colour-text-secondary);
    }

    .cp-cancel:hover { background: var(--colour-state-hover); }

    .cp-save {
        background: var(--colour-accent);
        color:      var(--colour-text-on-primary);
    }

    .cp-save:hover { opacity: 0.9; }

</style>
