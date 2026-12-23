<!-- A search field: the magnifier, the query, and × to clear it; Esc clears it too, then leaves
     the field. Typing here isn't the editor's shortcuts. In a header (`compact`) it has one width,
     sized to the header (`cqi`); at the top of a list it fills the row (`fill`). With `settle`,
     the search waits for typing to settle (one that asks the engine). Match with
     `matches()` from `utils/search.ts` (docs/editors/window/area-header.md#search-and-filter). -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Icon from './Icon.svelte';
    import TextField from './TextField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The query searched with: with `settle`, it changes once typing settles. */
        value?:       string;
        placeholder?: string;
        /** Accessible name: "Search tasks". */
        aria_label?:  string;
        label?:       string;
        helper?:      string;
        id?:          string;
        name?:        string;
        disabled?:    boolean;
        compact?:     boolean;
        /** Fills its row (a list's) instead of a header's width. */
        fill?:        boolean;
        /** In a dialog, given the caret as it opens (TextField's `caret`): Preferences'. */
        caret?:       boolean;
        /** Milliseconds to wait for typing to settle before searching. */
        settle?:      number;
        /** The query changed (after `settle`). */
        onsearch?:    (query: string) => void;
    }

    let {
        value       = $bindable(''),
        placeholder: given_placeholder,
        aria_label,
        label,
        helper,
        id,
        name,
        disabled    = false,
        compact     = false,
        fill        = false,
        caret       = false,
        settle      = 0,
        onsearch,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Search'));

    // What's typed, ahead of `value` while typing settles.
    let text = $state(untrack(() => value));
    let sent = untrack(() => value);
    let timer: ReturnType<typeof setTimeout> | undefined;
    let root: HTMLDivElement | undefined = $state();

    // Changed from outside (another area, a reset): show it.
    $effect(() => {
        if (value !== sent) {
            sent = value;
            text = value;
        }
    });

    $effect(() => () => clearTimeout(timer));

    function send(q: string) {
        clearTimeout(timer);
        if (q === sent) return;
        sent = q;
        value = q;
        onsearch?.(q);
    }

    function input(e: Event) {
        text = (e.currentTarget as HTMLInputElement).value;
        if (!settle) return send(text);
        clearTimeout(timer);
        const q = text;
        timer = setTimeout(() => send(q), settle);
    }

    function clear() {
        text = '';
        send('');
        root?.querySelector('input')?.focus();
    }

    function keydown(e: KeyboardEvent) {
        // Empty in a dialog, Esc is the dialog's: it closes, as from any field.
        if (e.key === 'Escape' && !text && (e.currentTarget as HTMLElement).closest('[aria-modal="true"]')) return;
        e.stopPropagation();
        if (e.key === 'Enter') send(text);
        else if (e.key === 'Escape') {
            e.preventDefault();
            if (text) clear();
            else (e.currentTarget as HTMLInputElement).blur();
        }
    }

</script>

<div class="si" class:is-compact={compact} class:is-fill={fill} bind:this={root}>
    <TextField
        {compact}
        {caret}
        {label}
        {helper}
        {id}
        {name}
        {disabled}
        {placeholder}
        aria_label={aria_label ?? placeholder}
        type="search"
        autocomplete="off"
        value={text}
        oninput={input}
        onkeydown={keydown}
    >
        {#snippet prefix()}
            <Icon icon="lucide:search" size={compact ? '0.8rem' : 'var(--size-sm)'} colour="var(--colour-text-secondary)" />
        {/snippet}
        {#snippet suffix()}
            {#if text}
                <button class="si-clear" type="button" tabindex="-1" aria-label={t('Clear search')} data-tooltip={tip('Clear (Esc)')} onclick={clear}>
                    <Icon icon="lucide:x" size={compact ? '0.8rem' : 'var(--size-sm)'} colour="currentColor" />
                </button>
            {/if}
        {/snippet}
    </TextField>
</div>

<style>

    .si { width: 100%; min-width: 0; }

    /* One width in every header, sized to it. */
    .si.is-compact { width: clamp(8rem, 25cqi, 14rem); flex-shrink: 1; }

    .si.is-fill { flex: 1; width: auto; }

    /* A searchbox, without the browser's own clear button: this one has its own. */
    .si :global(input::-webkit-search-cancel-button) { display: none; }

    .si-clear {
        display:     flex;
        align-items: center;
        padding:     0;
        border:      none;
        background:  none;
        color:       var(--colour-text-secondary);
        cursor:      pointer;
        line-height: 1;
        transition:  color var(--duration-fast) var(--ease-out);
    }

    .si-clear:hover { color: var(--colour-text-primary); }

</style>
