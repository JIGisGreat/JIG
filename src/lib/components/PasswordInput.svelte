<script lang="ts">

    import Icon from './Icon.svelte';
    import TextField from './TextField.svelte';
    import type { HTMLInputAttributes } from 'svelte/elements';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:        string;
        helper?:       string;
        error?:        string;
        placeholder?:  string;
        value?:        string;
        id?:           string;
        name?:         string;
        autocomplete?: HTMLInputAttributes['autocomplete'];
        required?:     boolean;
        disabled?:     boolean;
        show_strength?: boolean;
        /** Dense single row, as `TextField`'s: the field is its compact password field. */
        compact?:      boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:   string;
        oninput?:      (e: Event) => void;
        onchange?:     (e: Event) => void;
        onblur?:       (e: FocusEvent) => void;
        onfocus?:      (e: FocusEvent) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        helper,
        error,
        placeholder: given_placeholder,
        value        = $bindable(''),
        id,
        name,
        autocomplete = 'current-password',
        required     = false,
        disabled     = false,
        show_strength = false,
        compact      = false,
        aria_label,
        oninput,
        onchange,
        onblur,
        onfocus,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Enter password…'));

    const _uid     = `pi-${Math.floor(Math.random() * 1e8)}`;
    const field_id = $derived(id ?? _uid);
    const msg_id   = $derived(`${field_id}-msg`);

    let visible = $state(false);
    const input_type = $derived(visible ? 'text' : 'password');

    type Strength = 0 | 1 | 2 | 3 | 4;

    const strength = $derived<Strength>((() => {
        if (!value) return 0;
        let score = 0;
        if (value.length >= 8)  score++;
        if (value.length >= 12) score++;
        if (/[A-Z]/.test(value) && /[a-z]/.test(value)) score++;
        if (/[0-9]/.test(value)) score++;
        if (/[^A-Za-z0-9]/.test(value)) score++;
        return Math.min(4, score) as Strength;
    })());

    const strength_labels = $derived<Record<Strength, string>>({
        0: '',
        1: t('Weak'),
        2: t('Fair'),
        3: t('Strong'),
        4: t('Very strong'),
    });

</script>

{#if compact}
    <TextField compact type="password" {surface} {label} {helper} {error} {placeholder} bind:value {id} {name} {autocomplete} {required} {disabled} {aria_label} {oninput} {onchange} {onblur} {onfocus} />
{:else}
    <div class="pi-field">

        {#if label}
            <label class="pi-label" for={field_id}>
                {label}
                {#if required}<span class="pi-required" aria-hidden="true">*</span>{/if}
            </label>
        {/if}

        <div class="pi-wrap" class:is-error={!!error} class:is-disabled={disabled}>
            <input
                class="pi-input"
                style={surface}
                type={input_type}
                id={field_id}
                {name}
                {placeholder}
                {disabled}
                {autocomplete}
                bind:value
                aria-label={aria_label}
                aria-invalid={!!error}
                aria-describedby={error || helper ? msg_id : undefined}
                {oninput}
                {onchange}
                {onblur}
                {onfocus}
            />
            <button
                class="pi-toggle"
                type="button"
                tabindex="-1"
                onclick={() => (visible = !visible)}
                aria-label={visible ? t('Hide password') : t('Show password')}
            >
                <Icon
                    icon={visible ? 'lucide:eye' : 'lucide:eye-off'}
                    size="var(--size-sm)"
                    colour="var(--colour-text-secondary)"
                />
            </button>
        </div>

        {#if show_strength && value}
            <div class="pi-strength" aria-label={t('Password strength: {strength}', { strength: strength_labels[strength] })}>
                <div class="pi-bars">
                    {#each [1, 2, 3, 4] as step}
                        <div class="pi-bar" class:is-filled={strength >= step} data-step={step}></div>
                    {/each}
                </div>
                {#if strength > 0}
                    <span class="pi-strength-label pi-strength-{strength}">{strength_labels[strength]}</span>
                {/if}
            </div>
        {/if}

        {#if error}
            <span class="pi-msg pi-msg-error" id={msg_id} role="alert">{error}</span>
        {:else if helper}
            <span class="pi-msg pi-msg-helper" id={msg_id}>{helper}</span>
        {/if}

    </div>
{/if}

<style>

    .pi-field {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .pi-label {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .pi-required {
        color:       var(--colour-feedback-error);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-bold);
        line-height: 1;
    }

    .pi-wrap {
        position: relative;
        width:    100%;
    }

    .pi-input {
        display:       block;
        width:         100%;
        height:        2.5rem;
        padding-block:       0;
        padding-inline:       var(--space-sm) 2.25rem;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        color:         var(--colour-field-text);
        background:    var(--colour-field-inner);
        border:        var(--border-width-sm) solid var(--colour-field-outline);
        border-radius: calc(var(--radius-lg) * var(--field-roundness));
        outline:       none;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .pi-input::placeholder {
        color:   var(--colour-text-secondary);
        opacity: 0.65;
    }

    .pi-input:hover:not(:disabled)    { border-color: var(--colour-border-strong); }
    .pi-input:focus                   { border-color: var(--colour-border-focus); box-shadow: var(--shadow-focus-ring); }

    .is-error .pi-input,
    .is-error .pi-input:hover:not(:disabled),
    .is-error .pi-input:focus         { border-color: var(--colour-border-error); }
    .is-error .pi-input:focus         { box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-error) 20%, transparent); }

    .is-disabled .pi-input {
        background: var(--colour-state-disabled-bg);
        color:      var(--colour-state-disabled-text);
        cursor:     not-allowed;
        opacity:    0.85;
    }

    .pi-toggle {
        position:    absolute;
        inset-inline-end:       var(--space-sm);
        top:         50%;
        transform:   translateY(-50%);
        display:     flex;
        align-items: center;
        background:  none;
        border:      none;
        padding:     0;
        cursor:      pointer;
        line-height: 1;
        transition:  color var(--duration-fast) var(--ease-out);
    }

    .pi-toggle:hover :global(svg) { opacity: 0.8; }

    /* Strength meter */

    .pi-strength {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .pi-bars {
        display: flex;
        gap:     var(--space-3xs);
        flex:    1;
    }

    .pi-bar {
        flex:          1;
        height:        3px;
        border-radius: 9999px;
        background:    var(--colour-border-default);
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .pi-bar.is-filled[data-step="1"],
    .pi-bar.is-filled[data-step="2"] { background: var(--colour-feedback-warning); }
    .pi-bar.is-filled[data-step="3"] { background: var(--colour-feedback-info); }
    .pi-bar.is-filled[data-step="4"] { background: var(--colour-feedback-success); }

    /* Colour the earlier bars when filled at a higher step */
    .pi-bars:has(.pi-bar[data-step="3"].is-filled) .pi-bar[data-step="1"],
    .pi-bars:has(.pi-bar[data-step="3"].is-filled) .pi-bar[data-step="2"] { background: var(--colour-feedback-info); }

    .pi-bars:has(.pi-bar[data-step="4"].is-filled) .pi-bar[data-step="1"],
    .pi-bars:has(.pi-bar[data-step="4"].is-filled) .pi-bar[data-step="2"],
    .pi-bars:has(.pi-bar[data-step="4"].is-filled) .pi-bar[data-step="3"] { background: var(--colour-feedback-success); }

    .pi-strength-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        white-space: nowrap;
        min-width:   5rem;
        text-align:  end;
    }

    .pi-strength-1, .pi-strength-2 { color: var(--colour-feedback-warning-text); }
    .pi-strength-3                  { color: var(--colour-feedback-info-text); }
    .pi-strength-4                  { color: var(--colour-feedback-success-text); }

    /* Messages */

    .pi-msg {
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-snug);
    }

    .pi-msg-error  { color: var(--colour-feedback-error-text); }
    .pi-msg-helper { color: var(--colour-text-secondary); }

</style>
