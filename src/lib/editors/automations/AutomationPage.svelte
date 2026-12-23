<!-- An automation's page on a phone (docs/editors/automations.md#on-a-phone), opened from the
     list with Back to it: what it runs and when, its switch, Run Now, and its recent runs. Its
     settings are the sidebar's, slid in from Settings; its workflow's graph is a desktop's. -->
<script lang="ts">

    import { missingText } from '#lib/app/errors.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import { relative, when } from '#lib/app/when.ts';
    import AutomationRuns from './AutomationRuns.svelte';
    import { runAutomation, summaryText, updateAutomation, type Automation } from './automations.svelte.ts';

    interface Props {
        automation: Automation | undefined;
        now:        number;
        onsettings: () => void;
    }

    let { automation: a, now, onsettings }: Props = $props();

    const runs = $derived(a?.target?.name ?? (a?.run.agent !== undefined ? t('An agent') : t('Nothing yet')));

</script>

<div class="ap">
    {#if !a}
        <div class="ap-gone">{t('This automation is gone.')}</div>
    {:else}
        <div class="ap-title" class:is-off={!a.enabled} role="heading" aria-level="2">{a.name}</div>
        {#if a.description}<div class="ap-desc" translate="no">{a.description}</div>{/if}

        <div class="ap-facts">
            <div class="ap-label">{t('Runs')}</div>
            <div class="ap-value">
                {#if a.target?.missing}
                    <div class="ap-warn"><Icon icon="lucide:triangle-alert" size="0.9em" colour="currentColor" /> {missingText(a.target)}</div>
                {:else}
                    {runs}
                {/if}
            </div>
            <div class="ap-label">{t('When')}</div>
            <div class="ap-value">{summaryText(a.summary, a.summary_said)}</div>
            <div class="ap-label">{t('Next run')}</div>
            {#key now}
                <div class="ap-value">{a.next ? `${when(a.next)} · ${relative(a.next)}` : '—'}</div>
            {/key}
        </div>

        <div class="ap-row">
            <Switch label={t('Enabled')} checked={a.enabled} onchange={(v) => void updateAutomation(a.id, { enabled: v }, v ? t('Enable Automation') : t('Disable Automation'))} />
        </div>
        {#if a.awaiting_run && a.triggers.length}
            <div class="ap-note">{t('Disabled until it has a workflow or an agent to run.')}</div>
        {:else if !a.enabled && a.triggers.length}
            <div class="ap-note">{t("Disabled: its triggers don't fire.")}</div>
        {/if}

        <div class="ap-actions">
            <Button icon="lucide:play" onclick={() => void runAutomation(a.id)}>{t('Run Now')}</Button>
            <Button variant="outline" icon="lucide:settings-2" onclick={onsettings}>{t('Settings')}</Button>
        </div>

        <AutomationRuns automation={a} page />
    {/if}
</div>

<style>

    .ap {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        flex:           1;
        min-height:     0;
        overflow-y:     auto;
        padding:        var(--space-md) var(--space-sm);
    }

    .ap-gone { color: var(--colour-text-tertiary); }

    .ap-title {
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
        overflow-wrap: anywhere;
    }

    .ap-title.is-off { color: var(--colour-text-tertiary); }

    .ap-desc { color: var(--colour-text-secondary); white-space: pre-wrap; }

    .ap-facts {
        display:               grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap:                   var(--space-2xs) var(--space-sm);
    }

    .ap-label { color: var(--colour-text-tertiary); }
    .ap-value { overflow-wrap: anywhere; }

    .ap-warn {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        color:       var(--colour-feedback-warning-text, var(--colour-feedback-warning));
    }

    .ap-row {
        display:     flex;
        align-items: center;
        min-height:  2.75rem;
    }

    .ap-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
    }

    .ap-actions {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-xs);
    }

</style>
