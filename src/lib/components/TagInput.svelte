<!-- A list of short tags: chips, each with a remove button, then a field. Enter or a comma
     adds what's typed; Backspace in an empty field removes the last tag. Duplicates are
     ignored. -->
<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:       string;
        helper?:      string;
        disabled?:    boolean;
        placeholder?: string;
        value?:       string[];
        id?:          string;
        /** Dense styling for node editors and panels; the label sits inside on the left. */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        onchange?:    (tags: string[]) => void;
        /** Each change of the tags is an undo step of the window's: with nothing typed, Ctrl+Z and
            Ctrl+Y go to the window (docs/editors/window/saving-and-undo.md#undo). Without it the
            field keeps every key, as a form not yet saved needs. */
        window_undo?: boolean;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        helper,
        disabled    = false,
        placeholder: given_placeholder,
        value       = $bindable([]),
        id,
        compact     = false,
        aria_label,
        onchange,
        window_undo = false,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Add…'));

    const _uid     = `ti-${Math.floor(Math.random() * 1e8)}`;
    const field_id = $derived(id ?? _uid);

    let draft = $state('');
    let input: HTMLInputElement | undefined = $state();

    function set(next: string[]) {
        value = next;
        onchange?.(next);
    }

    function commit() {
        const tags = draft.split(',').map((t) => t.trim()).filter((t) => t && !value.includes(t));
        draft = '';
        if (tags.length) set([...value, ...new Set(tags)]);
    }

    // With `window_undo` and nothing typed, Ctrl+Z and Ctrl+Y are the window's (its undo of the
    // tags), not the field's own, which would bring back text already made a tag.
    const undoing = (e: KeyboardEvent) => (e.ctrlKey || e.metaKey) && !e.altKey && ['z', 'y'].includes(e.key.toLowerCase());

    function keydown(e: KeyboardEvent) {
        if (window_undo && undoing(e) && !draft) return;
        e.stopPropagation();
        if (e.key === 'Enter' || e.key === ',') {
            e.preventDefault();
            commit();
        } else if (e.key === 'Backspace' && !draft && value.length) {
            set(value.slice(0, -1));
        }
    }

</script>

<div class="ti" class:is-compact={compact} class:is-disabled={disabled} data-tooltip={compact ? helper : undefined}>
    {#if label && !compact}
        <label class="ti-label" for={field_id}>{label}</label>
    {/if}

    <div class="ti-wrap" style={surface} role="presentation" onclick={() => input?.focus()}>
        {#if compact && label}
            <CompactLabel text={label} for={field_id} max="50%" />
        {/if}
        {#each value as tag (tag)}
            <div class="ti-tag">
                <div class="ti-text">{tag}</div>
                {#if !disabled}
                    <button
                        class="ti-remove"
                        type="button"
                        aria-label={t('Remove {name}', { name: tag })}
                        onclick={(e) => { e.stopPropagation(); set(value.filter((t) => t !== tag)); }}
                    >
                        <Icon icon="lucide:x" size="0.75em" colour="currentColor" />
                    </button>
                {/if}
            </div>
        {/each}
        <input
            class="ti-input"
            id={field_id}
            {disabled}
            placeholder={value.length ? '' : placeholder}
            aria-label={aria_label ?? label}
            bind:this={input}
            bind:value={draft}
            data-window-undo={window_undo && !draft ? '' : undefined}
            onkeydown={keydown}
            onblur={commit}
        />
    </div>

    {#if helper && !compact}
        <div class="ti-msg">{helper}</div>
    {/if}
</div>

<style>

    .ti {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
        min-width:      0;
    }

    .ti-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        user-select: none;
    }

    .ti-wrap {
        display:       flex;
        flex-wrap:     wrap;
        align-items:   center;
        gap:           var(--space-3xs);
        min-height:    2.5rem;
        padding:       var(--space-2xs) var(--space-sm);
        background:    var(--colour-field-inner);
        border:        var(--border-width-sm) solid var(--colour-field-outline);
        border-radius: calc(var(--radius-lg) * var(--field-roundness));
        box-sizing:    border-box;
        cursor:        text;
    }

    .ti-wrap:focus-within {
        border-color: var(--colour-border-focus);
        box-shadow:   var(--shadow-focus-ring);
    }

    .ti-tag {
        display:       inline-flex;
        align-items:   center;
        gap:           var(--space-3xs);
        max-width:     100%;
        padding-block:       0;
        padding-inline:       var(--space-2xs) var(--space-3xs);
        border-radius: calc(0.75em * var(--tag-roundness));
        background:    var(--colour-tag-inner);
        color:         var(--colour-tag-text);
        font-size:     var(--font-size-xs);
        line-height:   1.5;
    }

    .ti-text {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ti-remove {
        display:       inline-flex;
        padding:       0;
        border:        none;
        background:    none;
        color:         inherit;
        cursor:        pointer;
        border-radius: var(--radius-sm);
    }

    .ti-remove:hover         { color: var(--colour-text-primary); }
    .ti-remove:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .ti-input {
        flex:        1;
        min-width:   4rem;
        padding:     0;
        border:      none;
        background:  none;
        outline:     none;
        color:       var(--colour-field-text);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
    }

    .ti-input::placeholder { color: var(--colour-text-secondary); opacity: 0.65; }

    .ti-msg { font-size: var(--font-size-xs); color: var(--colour-text-secondary); }

    .is-disabled .ti-wrap { opacity: 0.6; cursor: not-allowed; }

    /* Compact: Blender-style dense field, the label inside on the left. */
    .is-compact .ti-wrap {
        min-height:    var(--control-compact-height);
        padding:       var(--space-3xs) var(--control-compact-padding);
        background:    var(--control-compact-bg);
        border:        none;
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
        font-size:     var(--control-compact-font-size);
    }

    .is-compact .ti-wrap:hover        { background: var(--control-compact-bg-hover); }
    .is-compact .ti-wrap:focus-within { border: none; }

    .ti-wrap :global(.compact-label) { margin-inline-end: var(--space-2xs); }

    .is-compact .ti-input { font-size: inherit; min-width: 3rem; }
    .is-compact .ti-tag   { font-size: inherit; line-height: 1.4; }

</style>
