<!-- One of JIG's models as a card in Preferences › AI › Models' grid
     (docs/ai/models/model-store.md): its kind's icon and its name, cut short with the whole in its
     tooltip; what it is in a line; a rule; then a few facts, its size and quantization or
     precision, context and whether it's loaded, and what's wrong with it. A click shows its
     details, in the sidebar or in place of the page (ModelDetails). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { ModelEntry } from './model-groups.ts';

    interface Props {
        entry:    ModelEntry;
        /** Its details are the ones shown. */
        selected: boolean;
        onopen:   () => void;
    }

    let { entry, selected, onopen }: Props = $props();

</script>

<div class="mc-item" role="listitem" aria-label={entry.key}>
    <button type="button" class="mc" class:is-selected={selected} aria-pressed={selected}
        aria-label={t('{name}: details', { name: entry.key })} onclick={onopen}>
        <span class="mc-head">
            <span class="mc-icon" role="img" aria-label={entry.kind} data-tooltip={entry.kind}>
                <Icon icon={entry.icon} size="1.1em" colour="currentColor" />
            </span>
            <span class="mc-name" data-tooltip={entry.key}>{entry.name}</span>
        </span>
        <span class="mc-about">{#if entry.about.length}{#each entry.about as part, i (i)}<span class="mc-part">{part}</span>{/each}{:else}{entry.kind}{/if}</span>
        {#if entry.tags.length}
            <span class="mc-tags">
                {#each entry.tags as tag (tag.label)}<span class="mc-tag" data-tooltip={tag.tip}>{tag.label}</span>{/each}
            </span>
        {/if}
        <span class="mc-rule"></span>
        <span class="mc-facts">
            {#each entry.facts as f (f.icon + f.text)}
                <span class="mc-fact" class:is-ok={f.tone === 'ok'} data-tooltip={f.tip}>
                    <Icon icon={f.icon} size="1em" colour="currentColor" />{f.text}
                </span>
            {/each}
        </span>
        {#if entry.warn}
            <span class="mc-warn" data-tooltip={entry.warn.tip}>
                <Icon icon="lucide:circle-alert" size="1em" colour="currentColor" /><span class="mc-warn-text">{entry.warn.text}</span>
            </span>
        {/if}
    </button>
</div>

<style>

    .mc-item { display: flex; min-width: 0; }

    .mc {
        all:            unset;
        box-sizing:     border-box;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        flex:           1;
        min-width:      0;
        padding:        var(--space-md);
        border:         var(--border-width-sm) solid var(--colour-box-outline);
        border-radius:  calc(var(--radius-lg) * var(--box-roundness));
        background:     var(--colour-box-inner);
        color:          var(--colour-box-text);
        font-size:      var(--font-size-xs);
        cursor:         pointer;
        transition:     border-color var(--duration-fast) var(--ease-out), background-color var(--duration-fast) var(--ease-out);
    }

    .mc:hover         { border-color: var(--colour-text-secondary); background: color-mix(in srgb, var(--colour-box-inner), var(--colour-state-hover)); }
    .mc:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .mc.is-selected   { border-color: var(--colour-primary); box-shadow: inset 0 0 0 var(--border-width-sm) var(--colour-primary); }

    .mc-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        min-width:   0;
    }

    /* The kind's icon in a tile, as the reference's app icons. */
    .mc-icon {
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex-shrink:     0;
        width:           var(--size-2xl);
        height:          var(--size-2xl);
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   calc(var(--radius-md) * var(--box-roundness));
        background:      var(--colour-bg-surface);
        color:           var(--colour-text-secondary);
    }

    .mc-name {
        min-width:     0;
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
        white-space:   nowrap;
        overflow:      hidden;
        text-overflow: ellipsis;
    }

    .mc-about {
        color:         var(--colour-text-secondary);
        white-space:   nowrap;
        overflow:      hidden;
        text-overflow: ellipsis;
    }
    .mc-part + .mc-part::before {
        content: " · ";
    }

    .mc-tags { display: flex; flex-wrap: wrap; gap: var(--space-2xs); }

    .mc-tag {
        padding:       0 var(--space-xs);
        border-radius: calc(0.5lh * var(--tag-roundness));
        background:    var(--colour-tag-inner);
        color:         var(--colour-tag-text);
        font-size:     var(--font-size-2xs);
    }

    /* Pushed to the bottom, so a row of cards' facts line up. */
    .mc-rule {
        margin-top:  auto;
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .mc-facts {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-2xs) var(--space-md);
        color:     var(--colour-text-tertiary);
    }

    .mc-fact {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-2xs);
        white-space: nowrap;
    }

    .mc-fact.is-ok { color: var(--colour-feedback-success-text); }

    .mc-warn {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   0;
        color:       var(--colour-feedback-warning-text);
    }

    .mc-warn-text { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

</style>
