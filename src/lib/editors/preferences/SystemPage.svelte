<!-- About the engine this editor is talking to and the machine it runs on (MachineSection), how
     its run queue chooses the next run (docs/graph/execution/run-queue.md#run-priority), JIG's own
     runtimes (RuntimesSection) and the Run tab's longest timeout
     (docs/editors/containers/logs-and-console.md#the-run-tab), a tab each. The queue settings are
     environment variables, read each time the queue chooses, so a change applies at once. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import { engine } from '#lib/app/engine.svelte.ts';
    import { workflows } from '#lib/graph/workflow.svelte.ts';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import RuntimesSection from './RuntimesSection.svelte';
    import MachineSection from './MachineSection.svelte';
    import { environment, loadEnvironment, resetVariable, setVariable } from './environment.svelte.ts';

    onMount(loadEnvironment);

    const number = (name: string, fallback: number) => {
        const v = Number(environment.variables.find((x) => x.name === name)?.value);
        return Number.isFinite(v) && environment.variables.some((x) => x.name === name && x.value) ? v : fallback;
    };

    // The Run tab's longest timeout (docs/editors/containers/logs-and-console.md#the-run-tab):
    // seconds, 0 for no cap.
    const RUN_MOST = 'JIG_CONTAINER_RUN_MOST';
    const DAY = 86400;

    /** Set a queue variable; its default removes JIG's change instead. */
    function change(name: string, value: number, fallback: number) {
        if (value === number(name, fallback)) return;
        void (value === fallback ? resetVariable(name) : setVariable(name, String(value)));
    }

    let info = $state<{ version: string; build: string; python: string; platform: string; pid: number } | null>(null);

    onMount(async () => {
        try {
            info = await (await fetch('/api/system')).json();
        } catch {
            info = null;
        }
    });

    const rows = $derived([
        [t('Engine'), engine.connected ? t('Connected ({host})', { host: location.host }) : t('Not connected')],
        ['JIG', info?.version ?? '…'],
        [t('Build', null, 'version'), info ? info.build || t('Not known') : '…'],
        ['Python', info?.python ?? '…'],
        [t('Platform'), info?.platform ?? '…'],
        [t('Process'), info ? String(info.pid) : '…'],
        [t('Open workflows'), workflows.open.length.toLocaleString(locale())]
    ]);

</script>

<PrefTab id="about">
<PrefSection id="system" title={t('System')}>
    <div class="sp">
        {#each rows as [label, value] (label)}
            <div class="sp-label">{label}</div>
            <div class="sp-value">{value}</div>
        {/each}
    </div>
</PrefSection>
<MachineSection />

</PrefTab>

<PrefTab id="runs">
<PrefSection id="runs"
    title={t('Runs')}
    description={tip('Runs go one at a time, so they never compete for a model. Interactive runs (yours) go before background ones (automations), and quick runs may pass slow ones a few times. Saved as the JIG_RUN_MAX_WAIT (seconds), JIG_RUN_PASS_LIMIT and JIG_LIGHT_RUNS variables.')}
>
    <PrefFields>
        <NumberField
            integer
            label={t('Maximum wait (min)')}
            min={1}
            soft_max={60}
            value={Math.round(number('JIG_RUN_MAX_WAIT', 300) / 60)}
            onchange={(v) => change('JIG_RUN_MAX_WAIT', Math.max(1, Math.round(v)) * 60, 300)}
        />
        <FieldHint>{t('A background run that has waited this long goes before your runs, and a slow run stops being passed.')}</FieldHint>
        <NumberField
            integer
            label={t('Times a slow run is passed')}
            min={0}
            soft_max={10}
            value={number('JIG_RUN_PASS_LIMIT', 3)}
            onchange={(v) => change('JIG_RUN_PASS_LIMIT', Math.max(0, Math.round(v)), 3)}
        />
        <FieldHint>{t('How many quick runs may go before a slow one that was waiting first.')}</FieldHint>
        <NumberField
            integer
            label={t('Light runs alongside')}
            min={0}
            soft_max={4}
            value={number('JIG_LIGHT_RUNS', 1)}
            onchange={(v) => change('JIG_LIGHT_RUNS', Math.max(0, Math.round(v)), 1)}
        />
        <FieldHint>{t('Runs with nothing slow in them (no model calls or commands) that may run while a slow run holds the queue. 0 runs everything one at a time.')}</FieldHint>
    </PrefFields>
</PrefSection>
</PrefTab>

<PrefTab id="runtimes"><RuntimesSection /></PrefTab>

<PrefTab id="containers">
<PrefSection id="containers"
    title={t('Containers')}
    description={tip('The Containers editor’s Run tab runs a command in a container until it ends or its timeout passes. Saved as the JIG_CONTAINER_RUN_MOST variable (seconds).')}
>
    <PrefFields>
        <NumberField
            label={t('Longest Run Timeout (hours)')}
            min={0}
            soft_max={48}
            value={number(RUN_MOST, DAY) / 3600}
            onchange={(v) => change(RUN_MOST, Math.max(0, Math.round(v * 3600)), DAY)}
        />
        <FieldHint>{t('The most a run’s Timeout may be; one past it is refused. At 0 there’s no cap.')}</FieldHint>
    </PrefFields>
</PrefSection>
</PrefTab>

<style>

    .sp {
        display:               grid;
        grid-template-columns: 8rem 1fr;
        gap:                   var(--space-xs) var(--space-md);
    }

    .sp-label { color: var(--colour-text-secondary); }
    .sp-value { user-select: text; }

</style>
