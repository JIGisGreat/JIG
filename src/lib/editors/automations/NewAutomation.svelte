<!-- New Automation on a phone (docs/editors/automations.md#on-a-phone): a form of menus in the
     list's place, with Back, for the workflow it runs, its trigger and that trigger's settings.
     Create makes it as the desktop's New does (`createAutomation`, the engine's Create Automation)
     and opens its page; its inputs and the rest are its settings there. -->
<script lang="ts">

    import { newName, t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { library, refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import { runnableWorkflows, workflowGroups } from '#lib/graph/WorkflowTarget.svelte';
    import { automations, createAutomation, type Automation, type Trigger, type TriggerInfo } from './automations.svelte.ts';
    import { newTrigger, TRIGGER_CHOICES } from './trigger-choices.ts';
    import TriggerFields from './TriggerFields.svelte';

    interface Props {
        oncreated: (a: Automation) => void;
        oncancel:  () => void;
    }

    let { oncreated, oncancel }: Props = $props();

    void refreshLibrary();

    const NONE = 'none';

    let name = $state(newName('Automation'));
    let workflow = $state<string | undefined>(undefined);
    let choice = $state('days');
    let trigger = $state<Omit<Trigger, 'id'> | null>(newTrigger('schedule', 'days'));
    let making = $state(false);

    const workflows = $derived(runnableWorkflows());
    const choices = $derived([
        ...TRIGGER_CHOICES.map((c) => ({ value: c.id, label: c.label, icon: c.icon })),
        { value: NONE, label: t('None: only Run Now') }
    ]);
    const chosen = $derived(TRIGGER_CHOICES.find((c) => c.id === choice));
    // The trigger as its fields draw it: its words are the engine's once it's made.
    const shown = $derived(trigger && chosen ? ({ ...trigger, id: '', text: chosen.label } as TriggerInfo) : null);

    function pick(id: string) {
        choice = id;
        const c = TRIGGER_CHOICES.find((x) => x.id === id);
        trigger = c ? newTrigger(c.kind, c.repeat, automations.timezone) : null;
    }

    async function create() {
        if (!workflow || making) return;
        making = true;
        try {
            const made = await createAutomation({
                name: name.trim() || newName('Automation'),
                run: { workflow },
                triggers: trigger ? [$state.snapshot(trigger) as Omit<Trigger, 'id'>] : []
            });
            if (made) oncreated(made);
        } finally {
            making = false;
        }
    }

</script>

<!-- Not a <form>: Enter in a trigger's field keeps it, rather than making the automation. -->
<div class="na" role="form" aria-label={t('New Automation')}>
    <div class="na-title" role="heading" aria-level="2">{t('New Automation')}</div>
    <TextField label={t('Name')} bind:value={name} />
    <Select
        label={t('Runs')}
        options={workflows}
        groups={workflowGroups(workflows)}
        value={workflow}
        placeholder={library.loaded && !workflows.length ? t('No workflow assets yet') : t('Choose a workflow…')}
        helper={library.loaded && !workflows.some((w) => !w.shipped) ? t('An automation runs a workflow asset: mark one as an asset on a desktop.') : undefined}
        onchange={(o) => (workflow = o?.value)}
    />
    <Select label={t('Trigger')} options={choices} value={choice} onchange={(o) => o && pick(o.value)} />
    {#if shown}
        <div class="na-trigger">
            <TriggerFields trigger={shown} timezone={automations.timezone} onchange={(next) => { const { id: _, ...rest } = next; trigger = rest; }} onremove={() => pick(NONE)} />
        </div>
    {/if}
    <div class="na-actions">
        <Button icon="lucide:plus" disabled={!workflow || making} onclick={() => void create()}>{t('Create')}</Button>
        <Button variant="ghost" onclick={oncancel}>{t('Cancel')}</Button>
    </div>
</div>

<style>

    .na {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        flex:           1;
        min-height:     0;
        overflow-y:     auto;
        padding:        var(--space-md) var(--space-sm);
    }

    .na-title {
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
    }

    .na-trigger {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-sm);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
    }

    .na-actions {
        display: flex;
        gap:     var(--space-xs);
    }

</style>
