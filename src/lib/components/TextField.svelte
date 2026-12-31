<script lang="ts">

    import type { Snippet } from 'svelte';
    import type { HTMLInputAttributes } from 'svelte/elements';
    import CompactLabel from './CompactLabel.svelte';
    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:        string;
        error?:        string;
        success?:      boolean;
        helper?:       string;
        prefix?:       Snippet;
        /** Shown at the field's end, inside it: a mark that belongs to the value (unsaved changes). */
        suffix?:       Snippet;
        required?:     boolean;
        disabled?:     boolean;
        /** Shown as a field, selectable, but not edited (a name that can't change here). */
        readonly?:     boolean;
        type?:         string;
        placeholder?:  string;
        value?:        string;
        id?:           string;
        name?:         string;
        autocomplete?: HTMLInputAttributes['autocomplete'];
        /** The most characters it takes. */
        maxlength?:    number;
        /** Dense single row with the label inside the field (node editors, panels). */
        compact?:      boolean;
        /** Taller, with the value large and centred, as PinInput's cells are: for typing a few
            words to confirm something. */
        large?:        boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:   string;
        /** In a dialog, given the caret as it opens, its text selected to type over: a name's
            field (`holdFocus`, docs/editors/window/forms.md#keyboard). */
        caret?:        boolean;
        /** `ltr` for what reads left to right in any language (an email address, a phone
            number), kept so and aligned with the page's side when it's right to left. */
        dir?:          'ltr';
        oninput?:      (e: Event) => void;
        onchange?:     (e: Event) => void;
        onblur?:       (e: FocusEvent) => void;
        onfocus?:      (e: FocusEvent) => void;
        onkeydown?:    (e: KeyboardEvent) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        error,
        success      = false,
        helper,
        prefix,
        suffix,
        required     = false,
        disabled     = false,
        readonly     = false,
        type         = 'text',
        placeholder,
        value        = $bindable(''),
        id,
        name,
        autocomplete,
        maxlength,
        compact      = false,
        large        = false,
        aria_label,
        caret        = false,
        dir,
        oninput,
        onchange,
        onblur,
        onfocus,
        onkeydown,
    }: Props = $props();

    const _uid        = `tf-${Math.floor(Math.random() * 1e8)}`;
    const field_id    = $derived(id ?? _uid);
    const msg_id      = $derived(`${field_id}-msg`);
    const is_password = $derived(type === 'password');

    let show_password = $state(false);

    const input_type   = $derived(is_password && show_password ? 'text' : type);
    const has_trailing = $derived(is_password || !!error || (success && !error) || !!suffix);

</script>

<div class="field" class:is-compact={compact} class:is-large={large && !compact} data-tooltip={compact ? (error ?? helper) : undefined}>

    {#if label && !compact}
        <label class="field-label" for={field_id}>
            {label}
            {#if required}<span class="field-required" aria-hidden="true">*</span>{/if}
        </label>
    {/if}

    <div
        class="field-wrap"
        style={compact ? surface : undefined}
        class:has-prefix={!!prefix}
        class:has-trailing={has_trailing}
        class:is-error={!!error}
        class:is-success={success && !error}
        class:is-disabled={disabled}
    >
        {#if compact && label}
            <CompactLabel text={label} for={field_id} max="50%" />
        {/if}

        {#if prefix}
            <span class="field-prefix" aria-hidden="true">{@render prefix()}</span>
        {/if}

        <input
            dir={dir ?? (/\p{L}/u.test(value) ? 'auto' : null)}
            class:is-ltr={dir === 'ltr'}
            data-caret={caret || undefined}
            class="field-input"
            style={compact ? undefined : surface}
            class:is-labelled={compact && label && !prefix}
            type={input_type}
            id={field_id}
            {name}
            {placeholder}
            {disabled}
            {readonly}
            {autocomplete}
            {maxlength}
            bind:value
            aria-label={aria_label}
            aria-invalid={!!error}
            aria-describedby={error || helper ? msg_id : undefined}
            {oninput}
            {onchange}
            {onblur}
            {onfocus}
            {onkeydown}
        />

        {#if is_password}
            <button
                class="field-trailing field-eye"
                type="button"
                tabindex="-1"
                onclick={() => (show_password = !show_password)}
                aria-label={show_password ? t('Hide password') : t('Show password')}
            >
                <Icon
                    icon={show_password ? 'lucide:eye' : 'lucide:eye-off'}
                    size="var(--size-sm)"
                    colour="var(--colour-text-secondary)"
                />
            </button>
        {:else if error}
            <span class="field-trailing" aria-hidden="true">
                <Icon icon="lucide:x-circle" size="var(--size-sm)" colour="var(--colour-feedback-error)" />
            </span>
        {:else if success}
            <span class="field-trailing" aria-hidden="true">
                <Icon icon="lucide:check-circle" size="var(--size-sm)" colour="var(--colour-feedback-success)" />
            </span>
        {:else if suffix}
            <div class="field-trailing field-suffix">{@render suffix()}</div>
        {/if}
    </div>

    {#if compact}
        <!-- Compact fields show messages as a tooltip and the error as the field's colour. -->
    {:else if error}
        <span class="field-msg field-msg-error" id={msg_id} role="alert">{error}</span>
    {:else if helper}
        <span class="field-msg field-msg-helper" id={msg_id}>{helper}</span>
    {/if}

</div>

<style>

    .field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .field-label {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .field-required {
        color:       var(--colour-feedback-error);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-bold);
        line-height: 1;
    }

    .field-wrap {
        position: relative;
        width:    100%;
    }

    .field-input {
        display:       block;
        width:         100%;
        height:        2.5rem;
        padding:       0 var(--space-sm);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-regular);
        line-height:   var(--font-leading-none);
        color:         var(--colour-field-text);
        background:    var(--colour-field-inner);
        border:        var(--border-width-sm) solid var(--colour-field-outline);
        border-radius: calc(var(--radius-lg) * var(--field-roundness));
        outline:       none;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .field-input::placeholder {
        color:   var(--colour-text-secondary);
        opacity: 0.65;
    }

    .field-input:hover:not(:disabled):not(:read-only) {
        border-color: var(--colour-border-strong);
    }

    .field-input:focus {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    /* Large: centred, so the room kept for an icon is kept on both sides. */
    /* Its start the page's side, not the value's: a number on the right in a right-to-left page. */
    .field-input.is-ltr {
        text-align: match-parent;
    }

    .is-large .field-wrap .field-input {
        height:       3rem;
        padding:      0 2.5rem;
        font-size:    var(--font-size-lg);
        font-weight:  var(--font-weight-semibold);
        text-align:   center;
        border-width: var(--border-width-md);
    }

    /* Prefix */
    .has-prefix .field-input { padding-inline-start: 2.25rem; }

    .field-prefix {
        position:       absolute;
        inset-inline-start:           var(--space-sm);
        top:            50%;
        transform:      translateY(-50%);
        display:        flex;
        align-items:    center;
        color:          var(--colour-text-secondary);
        pointer-events: none;
    }

    /* Trailing icon / toggle */
    .has-trailing .field-input { padding-inline-end: 2.25rem; }

    .field-trailing {
        position:    absolute;
        inset-inline-end:       var(--space-sm);
        top:         50%;
        transform:   translateY(-50%);
        display:     flex;
        align-items: center;
    }

    .field-eye {
        background:  none;
        border:      none;
        padding:     0;
        margin:      0;
        cursor:      pointer;
        color:       var(--colour-text-secondary);
        line-height: 1;
        transition:  color var(--duration-fast) var(--ease-out);
    }
    .field-eye:hover { color: var(--colour-text-primary); }

    /* Error state */
    .is-error .field-input,
    .is-error .field-input:hover:not(:disabled),
    .is-error .field-input:focus {
        border-color: var(--colour-border-error);
    }
    .is-error .field-input:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-error) 20%, transparent);
    }

    /* Success state */
    .is-success .field-input,
    .is-success .field-input:hover:not(:disabled),
    .is-success .field-input:focus {
        border-color: var(--colour-feedback-success);
    }
    .is-success .field-input:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-success) 20%, transparent);
    }

    /* Disabled */
    .is-disabled .field-input {
        background: var(--colour-state-disabled-bg);
        color:      var(--colour-state-disabled-text);
        cursor:     not-allowed;
        opacity:    0.85;
    }

    /* Compact: one dense row, the label inside on the left and the value on the right. */
    .is-compact { gap: 0; min-width: 0; }

    .is-compact .field-wrap {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        var(--control-compact-height);
        padding:       0 var(--control-compact-padding);
        background:    var(--control-compact-bg);
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
        font-size:     var(--control-compact-font-size);
        box-sizing:    border-box;
        cursor:        text;
    }

    .is-compact .field-wrap:hover        { background: var(--control-compact-bg-hover); }
    .is-compact .field-wrap:focus-within { box-shadow: var(--shadow-focus-ring); }
    .is-compact .field-wrap.is-error     { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }

    .is-compact .field-input,
    .is-compact .field-input:hover,
    .is-compact .field-input:focus {
        flex:       1;
        min-width:  0;
        height:     100%;
        padding:    0;
        font-size:  inherit;
        background: none;
        border:     none;
        box-shadow: none;
    }

    /* Right-aligned beside the label, unless a prefix sits between them. */
    .is-compact .field-input.is-labelled { text-align: end; }

    .is-compact .field-prefix,
    .is-compact .field-trailing { position: static; transform: none; }

    .is-compact.field .has-prefix .field-input,
    .is-compact.field .has-trailing .field-input { padding: 0; }

    /* Messages */
    .field-msg {
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-snug);
    }

    .field-msg-error  { color: var(--colour-feedback-error-text); }
    .field-msg-helper { color: var(--colour-text-secondary); }

</style>
