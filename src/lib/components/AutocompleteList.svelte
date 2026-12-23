<!-- Autocomplete's suggestions, in its panel: the options under their groups' headings, notes that
     can't be picked, the active one (moved with the arrow
     keys) and the current value marked, each option's detail on its right; or Loading…, a message
     (a fetch that failed) or that nothing matches. The field keeps focus: an option is picked as
     the pointer goes down on it. -->
<script lang="ts">

    import Spinner from './Spinner.svelte';
    import type { AutocompleteOption } from './Autocomplete.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        options:     AutocompleteOption[];
        /** The option the arrow keys are on, or -1. */
        active:      number;
        value:       string;
        /** The list's id; option `i` is `${id}-${i}`. */
        id:          string;
        loading:     boolean;
        message?:    string;
        empty_label: string;
        compact?:    boolean;
        onpick:      (option: AutocompleteOption) => void;
    }

    let { options, active, value, id, loading, message, empty_label, compact = false, onpick }: Props = $props();

</script>

<div class="al" class:is-compact={compact}>
    {#if loading}
        <div class="al-note"><Spinner size="0.75rem" /> {t('Loading…')}</div>
    {:else if message}
        <div class="al-note al-note-message">{message}</div>
    {:else if !options.length}
        <div class="al-note">{empty_label}</div>
    {/if}
    {#if !loading && !message}
        {#each options as opt, i (`${opt.group ?? ''}\n${opt.value}\n${opt.note ? opt.label : ''}`)}
            {#if opt.group && opt.group !== options[i - 1]?.group}
                <div class="al-group" role="presentation">{opt.group}</div>
            {/if}
            {#if opt.note}
                <div class="al-note al-note-message" role="presentation">{opt.label}</div>
            {:else}
            <div
                id="{id}-{i}"
                class="al-option"
                class:is-active={i === active}
                class:is-current={opt.value === value}
                class:is-action={!!opt.action}
                role="option"
                tabindex="-1"
                aria-selected={i === active}
                data-tooltip={opt.label ?? opt.value}
                onmousedown={() => onpick(opt)}
            >
                <div class="al-label">{opt.label ?? opt.value}</div>
                {#if opt.detail}<div class="al-detail">{opt.detail}</div>{/if}
            </div>
            {/if}
        {/each}
    {/if}
</div>

<style>

    .al {
        max-height:      20rem;
        overflow-y:      auto;
        scrollbar-width: thin;
    }

    .al-option {
        display:         flex;
        justify-content: space-between;
        gap:             var(--space-sm);
        padding:         var(--space-xs) var(--space-sm);
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        background:      var(--colour-menu-item-inner);
        font-size:       var(--font-size-sm);
        color:           var(--colour-menu-item-text);
        cursor:          pointer;
        transition:      background var(--duration-fast) var(--ease-out);
    }

    .al-option:hover,
    .al-option.is-active { background: var(--colour-menu-item-inner-selected); color: var(--colour-menu-item-text-selected); }

    .is-current .al-label,
    .is-action .al-label { color: var(--colour-menu-item-item); }

    .al-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .al-detail {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

    .al-note {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-xs) var(--space-sm);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
    }

    .al-note-message { color: var(--colour-feedback-error-text); }

    .al-group {
        padding:     var(--space-xs) var(--space-sm) var(--space-3xs);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .al-group:not(:first-child) { margin-top: var(--space-2xs); }

    /* ---- Compact ---- */

    .al.is-compact {
        padding:    var(--space-3xs);
        max-height: 16rem;
    }

    .is-compact .al-group { padding: var(--space-2xs) var(--space-xs) 0; }

    .is-compact .al-option,
    .is-compact .al-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: calc(var(--control-compact-radius) * var(--menu-item-roundness));
        font-size:     var(--control-compact-font-size);
    }

</style>
