<!-- Blender-style number field (docs/editors/window/forms.md#number-fields): drag horizontally to
     scrub, click to type, the arrows at either end to step. The pointer is locked while dragging,
     so a drag goes on past the screen's edge. Shift while dragging = fine steps, Ctrl = snap to
     whole steps. Typed text can be arithmetic (`5 * (2+3)`). A `slider`, as Blender draws a factor,
     shows a fill bar over its range instead of the arrows. Given a `default_value`, Backspace
     over it, or while it has focus, puts that back, as Blender's Reset to Default Value. A value
     typed past min or max is kept to it, and the field says so. Given `onclear`, it may be unset:
     a `value` that isn't a number shows empty, and typing it empty unsets it. -->
<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import { evaluate } from '#lib/utils/arithmetic.ts';
    import { leftOff, pointedAt, Scrub } from './number-scrub.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:     number;
        label?:    string;
        integer?:  boolean;
        min?:      number;
        max?:      number;
        /** Range the fill bar and drag speed use; typed values may go past it up to min/max. */
        soft_min?: number;
        soft_max?: number;
        step?:     number;
        /** Decimals shown for non-integers. */
        precision?: number;
        /** A fill bar from its lower to its upper bound, as Blender draws a factor (or a field
            laid out with `slider`); without both bounds it's a plain field. */
        slider?:   boolean;
        disabled?: boolean;
        /** Dense row for node editors and panels. */
        compact?:  boolean;
        /** Accessible name when there's no visible label, or a fuller one than it ("Vector X"). */
        aria_label?: string;
        onchange?: (value: number) => void;
        /** It was typed empty, for a value that may be unset; left out, emptying changes nothing. */
        onclear?: () => void;
        /** What Backspace puts back (Blender's Reset to Default Value); left out, it does nothing. */
        default_value?: number;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        value,
        label,
        integer   = false,
        min,
        max,
        soft_min,
        soft_max,
        step,
        precision = 3,
        slider    = false,
        disabled  = false,
        compact   = false,
        aria_label,
        onchange,
        onclear,
        default_value,
    }: Props = $props();

    let editing = $state(false);
    let draft = $state('');
    let input_el: HTMLInputElement | undefined = $state();

    const lo = $derived(soft_min ?? min);
    const hi = $derived(soft_max ?? max);
    const bounded = $derived(lo !== undefined && hi !== undefined && hi > lo);
    const fill = $derived(slider && bounded ? Math.min(Math.max(((Number.isFinite(value) ? value : lo!) - lo!) / (hi! - lo!), 0), 1) : null);
    // What an arrow, or an arrow key, adds or takes away.
    const nudge = $derived(integer ? Math.max(1, Math.round(step ?? 1)) : (step ?? 0.1));
    const unset = $derived(!Number.isFinite(value));
    /** What it steps and drags from: unset, its lower bound or 0. */
    const from = $derived(unset ? Math.max(min ?? 0, 0) : value);
    const display = $derived(unset ? '' : integer ? String(Math.round(value)) : value.toFixed(precision));

    // Value change per pixel dragged. A slider covers its range in ~300px.
    const per_px = $derived(
        integer ? 1 / 8 : fill !== null ? (hi! - lo!) / 300 : (step ?? 0.1) / 10
    );

    function step_by(dir: -1 | 1) {
        if (disabled) return;
        // Onto the next whole step, as Blender's arrows go.
        const next = Math.round((from + dir * nudge) / nudge) * nudge;
        onchange?.(clamp(integer ? next : Number(next.toFixed(10))));
    }

    // A whole number stays one JSON and the engine's integers (int64) both hold exactly.
    const WHOLE = Number.MAX_SAFE_INTEGER;

    function clamp(v: number): number {
        if (min !== undefined) v = Math.max(v, min);
        if (max !== undefined) v = Math.min(v, max);
        return integer ? Math.min(Math.max(Math.round(v), -WHOLE), WHOLE) : v;
    }

    // What was typed that isn't a number, or past min or max, said by the field for a few seconds
    // (QA-69, QA-123).
    let rejected = $state<{ text: string; past: boolean } | null>(null);
    let reject_timer: ReturnType<typeof setTimeout> | undefined;
    function reject(text: string, past = false) {
        rejected = { text, past };
        clearTimeout(reject_timer);
        reject_timer = setTimeout(() => (rejected = null), 4000);
    }
    const range = $derived(min !== undefined && max !== undefined ? t('{min} to {max}', { min, max }) : min !== undefined ? t('at least {min}', { min }) : t('at most {max}', { max }));
    const rejection = $derived(rejected === null ? undefined
        : rejected.past ? t('{text} is outside its range ({range}), so it’s {value}', { text: rejected.text, range, value: display })
        : t('“{text}” isn’t a number, so the value stays {value}', { text: rejected.text, value: display }));

    function reset(): void {
        if (disabled || default_value === undefined) return;
        rejected = null;
        onchange?.(clamp(default_value));
    }

    const pointerenter = () => { if (default_value !== undefined) pointedAt(reset); };
    const pointerleave = () => leftOff(reset);
    $effect(() => pointerleave);

    const scrub = new Scrub({
        get value() { return from; },
        get min() { return min; },
        get max() { return max; },
        get integer() { return integer; },
        get step() { return step; },
        get per_px() { return per_px; },
        get blocked() { return disabled || editing; },
        change: (v) => onchange?.(clamp(v)),
        stepBy: (dir) => step_by(dir),
        edit: () => start_edit()
    });

    function start_edit() {
        if (disabled) return;
        draft = unset ? '' : integer ? String(Math.round(value)) : String(value);
        editing = true;
        queueMicrotask(() => input_el?.select());
    }

    // Tab (or Shift+Tab) from a field being edited lands here already editing, so typing replaces
    // the value, as Blender's does: focus arrives from a text input. A press never focuses.
    function focused(e: FocusEvent) {
        const from = e.relatedTarget;
        if (compact && !editing && (from instanceof HTMLInputElement || from instanceof HTMLTextAreaElement)) start_edit();
    }

    function commit() {
        // Arithmetic, as Blender's fields take; anything else leaves the value as it was, and says so.
        if (!editing) return;
        const parsed = evaluate(draft);
        if (parsed !== null && Number.isFinite(parsed)) {
            const kept = clamp(parsed);
            if ((min !== undefined && parsed < min) || (max !== undefined && parsed > max)) reject(draft.trim(), true);
            onchange?.(kept);
        } else if (draft.trim()) reject(draft.trim());
        else if (!unset) onclear?.();
        editing = false;
    }

    function key(e: KeyboardEvent) {
        if (e.key === 'Enter') start_edit();
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') step_by(-1);
        else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') step_by(1);
        else if (e.key === 'Backspace' && default_value !== undefined) reset();
        else return;
        e.preventDefault();
    }

    function keydown(e: KeyboardEvent) {
        if (e.key === 'Enter') commit();
        if (e.key === 'Escape') editing = false;
    }

</script>

<!-- The arrows are parts of the field the pointer presses (`arrow_dir`); the keyboard steps with
     the arrow keys. -->
{#snippet arrow(dir: -1 | 1)}
    <div class="nf-arrow" class:is-end={dir === 1} aria-hidden="true"></div>
{/snippet}

<!-- Compact, the label is inside on the left (Blender's); otherwise it's above, as other fields'.
     A press doesn't focus it (Tab does), so after a scrub or a step keys go on to the editor. -->
{#snippet control(inline: boolean)}
    {#if editing}
        <input
            bind:this={input_el}
            bind:value={draft}
            class="nf nf-input"
            style={surface}
            class:is-compact={compact}
            aria-label={aria_label ?? label}
            onkeydown={keydown}
            onblur={commit}
        />
    {:else}
        <div
            class="nf nf-scrub"
            style={surface}
            class:is-compact={compact}
            class:is-disabled={disabled}
            class:is-rejected={rejected !== null}
            data-tooltip={rejection}
            role="slider"
            tabindex={disabled ? -1 : 0}
            aria-label={aria_label ?? label}
            aria-valuenow={unset ? undefined : value}
            aria-valuemin={min}
            aria-valuemax={max}
            aria-disabled={disabled}
            onpointerenter={pointerenter}
            onpointerleave={pointerleave}
            onpointerdown={scrub.down}
            onmousedown={(e) => e.preventDefault()}
            onpointermove={scrub.move}
            onpointerup={scrub.up}
            onkeydown={key}
            onfocus={focused}
        >
            {#if fill !== null}
                <div class="nf-fill" style="--nf-fill: {fill * 100}%"></div>
            {:else}
                {@render arrow(-1)}
            {/if}
            {#if label && inline}<CompactLabel text={label} fill />{/if}
            <div class="nf-value">{display}</div>
            {#if fill === null}{@render arrow(1)}{/if}
        </div>
    {/if}
{/snippet}

{#if label && !compact}
    <div class="nf-field">
        <div class="nf-field-label">{label}</div>
        {@render control(false)}
    </div>
{:else}
    {@render control(true)}
{/if}

<style>

    .nf.is-rejected { outline: 1px solid var(--colour-feedback-error); }

    .nf {
        position:      relative;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        width:         100%;
        min-width:     0;
        height:        2.5rem;
        padding:       0 var(--space-sm);
        overflow:      hidden;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        line-height:   var(--font-leading-none);
        /* A number field's colours and roundness (docs/library/themes.md#controls). */
        color:         var(--colour-number-text);
        background:    var(--colour-number-inner);
        border:        var(--border-width-sm) solid var(--colour-number-outline);
        border-radius: calc(var(--radius-lg) * var(--number-roundness));
        outline:       none;
    }

    .nf:focus-visible,
    .nf-input:focus { border-color: var(--colour-border-focus); box-shadow: var(--shadow-focus-ring); }

    .nf-scrub {
        justify-content: space-between;
        cursor:          ew-resize;
        user-select:     none;
    }

    .nf-scrub:hover:not(.is-disabled) { border-color: var(--colour-border-strong); }

    .nf-scrub.is-disabled { opacity: 0.5; cursor: not-allowed; }

    .nf-input { cursor: text; }

    .nf-fill {
        position:   absolute;
        inset:      0 auto 0 0; /* physical: a drag to the right adds, in any language */
        width:      var(--nf-fill);
        background: var(--colour-number-item);
    }

    .nf-value {
        position:      relative;
        white-space:   nowrap;
        overflow:      hidden;
        text-overflow: ellipsis;
    }

    /* The label (CompactLabel, filling the row, the value right) drawn over the fill. */
    .nf-scrub :global(.compact-label) { position: relative; }

    /* Blender's arrows: at either end, shown while the pointer is over the field. */
    .nf-arrow {
        position:        relative;
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        align-self:      stretch;
        width:           1rem;
        margin-inline:   calc(-1 * var(--space-2xs));
        color:           var(--colour-button-tool-text);
        cursor:          pointer;
        opacity:         0;
        border-radius:   calc(var(--control-compact-radius) * var(--button-tool-roundness));
    }

    /* A chevron drawn in CSS: a field is drawn many times over, on every node. */
    .nf-arrow::before {
        content:       '';
        width:         0.3rem;
        height:        0.3rem;
        border-inline-start:   var(--border-width-md) solid currentColor;
        border-bottom: var(--border-width-md) solid currentColor;
        transform:     translateX(15%) rotate(45deg);
    }

    .nf-arrow.is-end::before { transform: translateX(-15%) rotate(-135deg); }

    .nf-scrub:hover:not(.is-disabled) .nf-arrow,
    .nf-scrub:focus-visible .nf-arrow { opacity: 1; }
    .nf-arrow:hover { color: var(--colour-text-primary); background: var(--colour-state-hover); }
    .nf-value { flex-shrink: 0; font-variant-numeric: tabular-nums; }

    .nf-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
        min-width:      0;
    }

    /* As a TextField's label, which the base layer's `label` pads below, so the two line up
       side by side (the Add Host card's Host and Port). */
    .nf-field-label {
        padding-bottom: var(--space-4xs);
        font-size:      var(--font-size-xs);
        font-weight:    var(--font-weight-semibold);
        color:          var(--colour-text-secondary);
        line-height:    var(--font-leading-none);
        user-select:    none;
    }

    /* Compact */

    .nf.is-compact {
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        font-size:     var(--control-compact-font-size);
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--number-roundness));
    }

    .nf-scrub.is-compact:hover:not(.is-disabled) { background: var(--control-compact-bg-hover); }

</style>
