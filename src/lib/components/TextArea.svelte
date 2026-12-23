<script lang="ts">

    interface Props {
        label?:       string;
        error?:       string;
        success?:     boolean;
        helper?:      string;
        required?:    boolean;
        disabled?:    boolean;
        /** Text that comes from elsewhere: dimmed, with no caret, selectable and copied but not
            edited. Trying to type, paste or drop into it draws attention to `helper`, which should
            say where it's changed. */
        readonly?:    boolean;
        placeholder?: string;
        value?:       string;
        height?:      string;
        resize?:      'none' | 'vertical' | 'both' | 'horizontal';
        rows?:        number;
        maxlength?:   number;
        id?:          string;
        name?:        string;
        /** Dense styling for node editors and panels; messages become a tooltip. */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        /** No border or fill: the field is inside something that already looks like one (a chat
            composer's card). */
        bare?:        boolean;
        /** Grow with the text, from `height` up to this, then scroll. */
        max_height?:  string;
        oninput?:     (e: Event) => void;
        onchange?:    (e: Event) => void;
        onblur?:      (e: FocusEvent) => void;
        onfocus?:     (e: FocusEvent) => void;
        onkeydown?:   (e: KeyboardEvent) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        error,
        success     = false,
        helper,
        required    = false,
        disabled    = false,
        readonly    = false,
        placeholder,
        value       = $bindable(''),
        height      = '7rem',
        resize      = 'vertical',
        rows,
        maxlength,
        id,
        name,
        compact     = false,
        aria_label,
        bare        = false,
        max_height,
        oninput,
        onchange,
        onblur,
        onfocus,
        onkeydown,
    }: Props = $props();

    const _uid     = `ta-${Math.floor(Math.random() * 1e8)}`;
    const field_id = $derived(id ?? _uid);
    const msg_id   = $derived(`${field_id}-msg`);

    // A read-only field says why when typed into: its helper stands out for a moment.
    let nudged = $state(false);
    let nudge_timer: ReturnType<typeof setTimeout> | undefined;
    function nudge() {
        nudged = true;
        clearTimeout(nudge_timer);
        nudge_timer = setTimeout(() => (nudged = false), 2500);
    }
    function keydown(e: KeyboardEvent) {
        if (readonly && !e.ctrlKey && !e.metaKey && !e.altKey
            && (e.key.length === 1 || e.key === 'Backspace' || e.key === 'Delete' || e.key === 'Enter')) nudge();
        onkeydown?.(e);
    }
    $effect(() => () => clearTimeout(nudge_timer));

    // Growing with the text: measure it at its least height, then let the CSS cap it.
    let textarea: HTMLTextAreaElement | undefined = $state();
    $effect(() => {
        void value;
        if (!max_height || !textarea) return;
        textarea.style.height = '';
        textarea.style.height = `${textarea.scrollHeight + 2}px`;
    });

</script>

<div class="field" class:is-compact={compact} class:is-bare={bare} class:is-growing={!!max_height} data-tooltip={compact ? (error ?? helper) : undefined} style="--ta-height: {height}; --ta-resize: {resize}; --ta-max-height: {max_height ?? 'none'};">

    {#if label}
        <label class="field-label" for={field_id}>
            {label}
            {#if required}<span class="field-required" aria-hidden="true">*</span>{/if}
        </label>
    {/if}

    <textarea
        dir={/\p{L}/u.test(value) ? 'auto' : null}
        bind:this={textarea}
        class="field-textarea"
        style={surface}
        class:is-error={!!error}
        class:is-success={success && !error}
        class:is-disabled={disabled}
        class:is-readonly={readonly && !disabled}
        id={field_id}
        {name}
        {placeholder}
        {disabled}
        {readonly}
        {rows}
        {maxlength}
        bind:value
        aria-label={aria_label}
        aria-invalid={!!error}
        aria-describedby={error || helper ? msg_id : undefined}
        {oninput}
        {onchange}
        {onblur}
        {onfocus}
        onkeydown={keydown}
        onpaste={readonly ? nudge : undefined}
        oncut={readonly ? nudge : undefined}
        ondrop={readonly ? nudge : undefined}
    ></textarea>

    {#if compact}
        <!-- Compact fields show messages as a tooltip. -->
    {:else if error}
        <span class="field-msg field-msg-error" id={msg_id} role="alert">{error}</span>
    {:else if helper}
        <span class="field-msg field-msg-helper" class:is-nudged={nudged} id={msg_id} aria-live="polite">{helper}</span>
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

    .field-textarea {
        display:       block;
        width:         100%;
        height:        var(--ta-height, 7rem);
        resize:        var(--ta-resize, vertical);
        padding:       var(--space-xs) var(--space-sm);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-regular);
        line-height:   var(--font-leading-relaxed);
        color:         var(--colour-field-text);
        background:    var(--colour-field-inner);
        border:        var(--border-width-sm) solid var(--colour-field-outline);
        border-radius: calc(var(--radius-lg) * var(--field-roundness));
        outline:       none;
        box-sizing:    border-box;
        transition:    border-color var(--duration-fast) var(--ease-out),
                       box-shadow   var(--duration-fast) var(--ease-out);
    }

    .field-textarea::placeholder {
        color:   var(--colour-text-secondary);
        opacity: 0.65;
    }

    .field-textarea:hover:not(:disabled) {
        border-color: var(--colour-border-strong);
    }

    .field-textarea:focus {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    /* Error state */
    .field-textarea.is-error,
    .field-textarea.is-error:hover:not(:disabled),
    .field-textarea.is-error:focus {
        border-color: var(--colour-border-error);
    }
    .field-textarea.is-error:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-error) 20%, transparent);
    }

    /* Success state */
    .field-textarea.is-success,
    .field-textarea.is-success:hover:not(:disabled),
    .field-textarea.is-success:focus {
        border-color: var(--colour-feedback-success);
    }
    .field-textarea.is-success:focus {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-feedback-success) 20%, transparent);
    }

    /* Disabled */
    .field-textarea.is-disabled {
        background: var(--colour-state-disabled-bg);
        color:      var(--colour-state-disabled-text);
        cursor:     not-allowed;
        opacity:    0.85;
    }

    /* Read-only: dimmed, no caret, no highlight when hovered or clicked into. */
    .field-textarea.is-readonly {
        color:       var(--colour-text-secondary);
        background:  var(--colour-bg-subtle);
        caret-color: transparent;
        cursor:      default;
    }
    .field-textarea.is-readonly:hover:not(:disabled),
    .field-textarea.is-readonly:focus { border-color: var(--colour-field-outline); box-shadow: none; }
    .field-textarea.is-readonly:focus-visible { box-shadow: var(--shadow-focus-ring); }

    /* Growing: `height` is the least, `max_height` the most. */
    .is-growing .field-textarea {
        min-height: var(--ta-height, 7rem);
        max-height: var(--ta-max-height);
        resize:     none;
    }

    /* Compact */
    .is-compact { gap: var(--space-3xs); min-width: 0; }

    .is-compact .field-label {
        font-size:   var(--control-compact-font-size);
        font-weight: var(--font-weight-regular);
        color:       var(--control-compact-label);
    }

    .is-compact .field-textarea {
        padding:       var(--space-2xs) var(--control-compact-padding);
        font-size:     var(--control-compact-font-size);
        line-height:   var(--font-leading-normal);
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
        white-space:   pre-wrap;
    }

    .is-compact .field-textarea:hover:not(:disabled) { background: var(--control-compact-bg-hover); }
    .is-compact .field-textarea.is-error { box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-border-error); }

    /* Bare: inside a card that is the field. */
    .is-bare .field-textarea,
    .is-bare .field-textarea:hover:not(:disabled),
    .is-bare .field-textarea:focus {
        border-color: transparent;
        background:   transparent;
        box-shadow:   none;
    }

    /* Messages */
    .field-msg {
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-snug);
    }

    .field-msg-error  { color: var(--colour-feedback-error-text); }
    .field-msg-helper { color: var(--colour-text-secondary); transition: color var(--duration-fast) var(--ease-out); }
    .field-msg-helper.is-nudged { color: var(--colour-feedback-warning-text); font-weight: var(--font-weight-semibold); }

</style>
