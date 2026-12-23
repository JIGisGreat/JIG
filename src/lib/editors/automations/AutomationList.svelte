<!-- The Automations editor's list on a phone (docs/editors/automations.md#on-a-phone), in the
     table's place, which a phone can't fit: each automation's name, when it runs, how its last
     run went and its switch; tapped, it opens into its page. Long lists are drawn only where
     they're in view. Those that couldn't be read follow, in red with why, as the table's. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import BrokenAutomations from './BrokenAutomations.svelte';
    import { relative } from '#lib/app/when.ts';
    import { RUN_STATUS, summaryText, updateAutomation, type Automation } from './automations.svelte.ts';

    interface Props {
        automations: Automation[];
        /** The clock "in 5 min" is worked out from. */
        now:         number;
        onopen:      (a: Automation) => void;
    }

    let { automations: list, now, onopen }: Props = $props();

</script>

<div class="al">
    <div role="list" aria-label={t('Automations')}>
        <VirtualList items={list} key={(a) => a.id} estimate={60}>
            {#snippet children(a)}
                {@const s = a.last ? RUN_STATUS[a.last.status] : null}
                <div class="al-row" role="listitem">
                    <button type="button" class="al-open" onclick={() => onopen(a)}>
                        <div class="al-name" class:is-off={!a.enabled}>{a.name}</div>
                        <div class="al-line">
                            {#if a.target?.missing}
                                <Icon icon="lucide:triangle-alert" size="0.9em" colour="var(--colour-feedback-warning)" />
                            {/if}
                            {#if s}
                                <div class="al-status ae-tone-{s.tone}" role="img" aria-label={s.label}><Icon icon={s.icon} size="0.9em" colour="currentColor" /></div>
                            {/if}
                            <div class="al-when">
                                {summaryText(a.summary, a.summary_said)}{#key now}{a.next ? ` · ${relative(a.next)}` : ''}{/key}
                            </div>
                        </div>
                    </button>
                    <Switch checked={a.enabled} aria_label={a.enabled ? t('Disable {name}', { name: a.name }) : t('Enable {name}', { name: a.name })}
                        onchange={(v) => void updateAutomation(a.id, { enabled: v }, v ? t('Enable Automation') : t('Disable Automation'))} />
                </div>
            {/snippet}
        </VirtualList>
    </div>
    <BrokenAutomations />
</div>

<style>

    .al {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
    }

    .al-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-sm);
        padding-inline-end: var(--space-sm);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        background:    var(--colour-list-item-inner);
        color:         var(--colour-list-item-text);
    }

    .al-open {
        all:            unset;
        box-sizing:     border-box;
        display:        flex;
        flex-direction: column;
        justify-content: center;
        gap:            var(--space-3xs);
        flex:           1;
        min-width:      0;
        min-height:     3.5rem;
        padding:        var(--space-xs) var(--space-sm);
        cursor:         pointer;
    }

    .al-open:active { background: var(--colour-state-hover); }
    .al-open:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .al-name {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-weight:   var(--font-weight-semibold);
    }

    .al-name.is-off { color: var(--colour-text-tertiary); }

    .al-line {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   0;
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
    }

    .al-status { display: flex; }

    .al-when {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ae-tone-muted   { color: var(--colour-text-tertiary); }
    .ae-tone-primary { color: var(--colour-primary); }
    .ae-tone-success { color: var(--colour-feedback-success); }
    .ae-tone-error   { color: var(--colour-feedback-error); }

</style>
