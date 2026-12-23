<!-- The Automations editor's sidebar (N): the selected automation (docs/editors/automations.md).
     What it runs (a workflow asset, or an agent with a message), the workflow's Group Input values drawn with the same widgets as a group
     instance's, each of which can take a field of the trigger's event data instead, its triggers,
     and what happens when runs overlap and how it reports them. Every change is saved at once, as
     an undo step. -->
<script lang="ts">

    import ProjectField from '#lib/app/ProjectField.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import AgentTarget from '#lib/editors/chat/AgentTarget.svelte';
    import { agents, loadAgents } from '#lib/editors/chat/agents.svelte.ts';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import WorkflowTarget from '#lib/graph/WorkflowTarget.svelte';
    import { automations, updateAutomation, type Automation, type Trigger } from './automations.svelte.ts';
    import TriggerFields from './TriggerFields.svelte';
    import { newTrigger, TRIGGER_CHOICES } from './trigger-choices.ts';

    interface Props {
        automation: Automation | undefined;
        onopen:     (a: Automation) => void;
    }

    let { automation: a, onopen }: Props = $props();

    void loadAgents();

    const OVERLAP = $derived([
        { value: 'skip', label: t('Skip'), description: tip('When its last run is still waiting or running, a trigger does nothing') },
        { value: 'queue', label: t('Queue another'), description: tip('Add another run to the queue anyway') }
    ]);

    const NOTIFY = $derived([
        { value: 'failures', label: t('Failures'), description: tip('Show a message when a run fails') },
        { value: 'always', label: t('Always'), description: tip('Show a message when each run ends') },
        { value: 'never', label: t('Never'), description: tip('Only Info and the history record its runs') }
    ]);

    /** Event data the triggers carry, for From trigger. */
    const fields = $derived.by(() => {
        const seen = new Map<string, string>();
        for (const tr of a?.triggers ?? []) for (const f of automations.events[tr.kind] ?? []) seen.set(f.id, f.name);
        return [...seen].map(([value, label]) => ({ value, label }));
    });

    // ── Triggers ─────────────────────────────────────────────────────────────

    const stored = (): Trigger[] => (a?.triggers ?? []).map(({ text: _t, next: _n, upcoming: _u, ...tr }) => $state.snapshot(tr) as Trigger);

    function setTrigger(i: number, tr: Trigger) {
        if (!a) return;
        const list = stored();
        list[i] = tr;
        void updateAutomation(a.id, { triggers: list }, t('Change Trigger'));
    }

    function removeTrigger(i: number) {
        if (!a) return;
        const list = stored();
        list.splice(i, 1);
        void updateAutomation(a.id, { triggers: list }, t('Remove Trigger'));
    }

    function addTrigger(kind: Trigger['kind'], repeat?: Trigger['repeat']) {
        if (!a) return;
        void updateAutomation(a.id, { triggers: [...stored(), newTrigger(kind, repeat, automations.timezone) as Trigger] }, t('Add Trigger'));
    }

    const add_items = () => TRIGGER_CHOICES.map((c) => ({ id: c.id, label: c.label, icon: c.icon, separator: c.id === 'startup', onclick: () => addTrigger(c.kind, c.repeat) }));

    // ── Fields ───────────────────────────────────────────────────────────────

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && (e.currentTarget as HTMLElement).tagName === 'INPUT') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<div class="asb nowheel" role="complementary" aria-label={t('Automation')}>
    {#if !a}
        <div class="asb-muted">{t('Select an automation to see and change it.')}</div>
    {:else}
        {#key a.id}
            <TextField compact label={t('Name')} value={a.name} onchange={(e) => void updateAutomation(a.id, { name: text(e) }, t('Rename Automation'))} onkeydown={stop} />
            <TextArea compact label={t('Description')} height="3rem" value={a.description} onchange={(e) => void updateAutomation(a.id, { description: text(e) }, t('Change Description'))} onkeydown={stop} />
        {/key}
        <div class="asb-row">
            <Switch compact label={t('Enabled')} checked={a.enabled} onchange={(v) => void updateAutomation(a.id, { enabled: v }, v ? t('Enable Automation') : t('Disable Automation'))} />
        </div>

        <div class="asb-section">
            <div class="asb-head">{t('Run')}</div>
            <SegmentedControl
                compact
                options={[{ value: 'workflow', label: t('A Workflow') }, { value: 'agent', label: t('An Agent') }]}
                value={a.run.agent !== undefined ? 'agent' : 'workflow'}
                onchange={(v) => {
                    if (!a) return;
                    const agent = v === 'agent';
                    if (agent === (a.run.agent !== undefined)) return;
                    void updateAutomation(a.id, { run: agent ? { agent: agents.list[0]?.key ?? '', message: '', chat: true } : {}, inputs: {} }, agent ? t('Run an Agent') : t('Run a Workflow'));
                }}
            />
            {#if a.run.agent !== undefined}
                <AgentTarget run={a.run} {fields} onchange={(run, name) => a && void updateAutomation(a.id, { run }, name)} />
            {:else}
            <WorkflowTarget
                owner={a.id}
                key={a.run.workflow}
                target={a.target}
                bindings={a.inputs}
                {fields}
                from_hint={tip("Take it from the trigger's event data (such as when it fired)")}
                onkey={(key) => void updateAutomation(a.id, { run: { workflow: key }, inputs: {} }, t('Change Workflow'))}
                oninputs={(id, inputs) => updateAutomation(id, { inputs }, t('Change Input'))}
                onopen={() => onopen(a)}
            />
            {/if}
        </div>

        <div class="asb-section">
            <div class="asb-head asb-head-row">
                <div>{t('Triggers')}</div>
                <MenuButton size="xs" compact icon="lucide:plus" label={t('Add')} heading={t('Add Trigger')} items={add_items} />
            </div>
            {#each a.triggers as tr, i (tr.id)}
                <TriggerFields window_undo trigger={tr} timezone={automations.timezone} off={!a.enabled} onchange={(next) => setTrigger(i, next)} onremove={() => removeTrigger(i)} />
            {:else}
                <div class="asb-muted">{t('None: it runs only with Run Now.')}</div>
            {/each}
            {#if a.awaiting_run && a.triggers.length}
                <div class="asb-note">{t('Disabled until it has a workflow or an agent to run.')}</div>
            {:else if !a.enabled && a.triggers.length}
                <div class="asb-note">{t("Disabled: its triggers don't fire.")}</div>
            {/if}
        </div>

        <div class="asb-section">
            <div class="asb-head">{t('Runs')}</div>
            <Select compact label={t('If still running')} options={OVERLAP} value={a.overlap} onchange={(o) => o && void updateAutomation(a.id, { overlap: o.value as Automation['overlap'] }, t('Change Overlap'))} />
            <Select compact label={t('Notify')} options={NOTIFY} value={a.notify} onchange={(o) => o && void updateAutomation(a.id, { notify: o.value as Automation['notify'] }, t('Change Notifications'))} />
            <ProjectField value={a.project} onchange={(p) => void updateAutomation(a.id, { project: p }, t('Change Project'))} />
        </div>
    {/if}
</div>

<style>

    .asb {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .asb-muted { color: var(--colour-text-tertiary); }

    .asb-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        color:         var(--colour-text-primary);
    }

    .asb-row {
        display:     flex;
        align-items: center;
        height:      var(--control-compact-height);
    }

    .asb-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .asb-head {
        padding-bottom: var(--space-2xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
        color:          var(--colour-text-secondary);
        font-weight:    var(--font-weight-semibold);
    }

    .asb-head-row {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
    }


</style>
