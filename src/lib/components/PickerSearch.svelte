<!-- The search row at the top of a picker's panel, focused as the panel opens. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:        string;
        placeholder?: string;
        aria_label?:  string;
        compact?:     boolean;
        /** The option the keys point at, by its id. */
        activedescendant?: string;
        onkeydown?:   (e: KeyboardEvent) => void;
        oninput?:     (query: string) => void;
    }

    let {
        value       = $bindable(),
        placeholder: given_placeholder,
        aria_label: given_aria_label,
        compact     = false,
        activedescendant,
        onkeydown,
        oninput,
    }: Props = $props();
    const aria_label = $derived(given_aria_label ?? t('Search'));
    const placeholder = $derived(given_placeholder ?? t('Search…'));

    /** Focused once the panel is in place (it's moved to the body as it mounts). */
    function focus(el: HTMLElement) {
        requestAnimationFrame(() => el.focus());
    }

</script>

<div class="ps" class:is-compact={compact}>
    <Icon icon="lucide:search" size={compact ? '0.75rem' : '0.875rem'} colour="currentColor" />
    <input
        use:focus
        type="text"
        class="ps-input"
        {placeholder}
        aria-label={aria_label}
        aria-activedescendant={activedescendant}
        bind:value
        {onkeydown}
        oninput={() => oninput?.(value)}
    />
</div>

<style>

    .ps {
        display:       flex;
        flex-shrink:   0;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-xs) var(--space-sm);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        color:         var(--colour-text-tertiary);
    }

    .ps-input {
        all:         unset;
        flex:        1;
        min-width:   0;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-primary);
    }

    .ps-input::placeholder { color: var(--colour-text-tertiary); }

    .ps.is-compact { padding: var(--space-2xs) var(--space-xs); }
    .ps.is-compact .ps-input { font-size: var(--control-compact-font-size); }

</style>
