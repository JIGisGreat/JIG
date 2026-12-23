<!-- The engine machine's state (docs/editors/preferences/models.md#machine): storage under JIG's
     folders, a row per volume, the CPU, memory, and each GPU with its driver and the runtimes that
     would run on it. Read every two seconds while it's in view (`followMachine`), never otherwise.
     -->
<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Meter from '#lib/components/Meter.svelte';
    import { bytes } from '#lib/utils/bytes.ts';
    import { listOf } from '#lib/utils/list.ts';
    import PrefSection from './PrefSection.svelte';
    import { followMachine, type MachineState } from './machine.ts';

    let now = $state<MachineState | null>(null);
    let error = $state<string | null>(null);
    let el = $state<HTMLElement>();

    onMount(() => followMachine(
        el!,
        (got) => { now = got; error = null; },
        (e) => { error = e instanceof Error ? e.message : String(e); }
    ));

    const HOLDS: Record<string, () => string> = {
        data: () => t('Data'),
        files: () => t('Files'),
        cache: () => t('Cache'),
        models: () => t('Models')
    };
    const holds = (names: string[]) => listOf(names.map((n) => HOLDS[n]?.() ?? n));
    const percent = (n: number) => new Intl.NumberFormat(locale(), { style: 'percent', maximumFractionDigits: 0 }).format(n / 100);
    const share = (part: number, whole: number) => (whole > 0 ? (part / whole) * 100 : 0);
    const celsius = (n: number) => new Intl.NumberFormat(locale(), { style: 'unit', unit: 'celsius', maximumFractionDigits: 0 }).format(n);
    const number = (n: number) => n.toLocaleString(locale(), { maximumFractionDigits: 2 });
    const freeOf = (free: number, total: number) => t('{free} free of {total}', { free: bytes(free), total: bytes(total) });

    // Colour says only how near a bar is to its limit: success, then warning, then error, by the
    // share used (Meter's low, high and optimum). A disk fills further before it matters.
    const FULLER = { low: 90, high: 97, optimum: 0 };
    const FULL = { low: 85, high: 95, optimum: 0 };

    const cores = $derived.by(() => {
        const cpu = now?.cpu;
        if (!cpu?.cores) return '';
        const n = cpu.cores;
        return cpu.available && cpu.available < n ? t('{n} of {cores} cores', { n: cpu.available, cores: n }) : t(['{n} core', '{n} cores'], { n });
    });

</script>

<PrefSection id="machine" title={t('Machine')}>
    <div class="ms" bind:this={el}>
        {#if error && !now}
            <div class="ms-note" translate="no">{error}</div>
        {:else if !now}
            <div class="ms-note">…</div>
        {:else}
            <div class="ms-label">{t('Storage')}</div>
            <div class="ms-rows">
                {#each now.storage as v (v.path)}
                    <div class="ms-row">
                        <Meter label={holds(v.holds)} value_text={freeOf(v.free, v.total)} value={share(v.used, v.total)} {...FULLER} />
                        <div class="ms-path" translate="no">{v.path}</div>
                    </div>
                {/each}
            </div>

            <div class="ms-label">{t('CPU')}</div>
            <div class="ms-row">
                {#if now.cpu.name}<div translate="no">{now.cpu.name}</div>{/if}
                {#if now.cpu.use != null}<Meter label={t('Use')} value_text={percent(now.cpu.use)} value={now.cpu.use} optimum={0} />{/if}
                <div class="ms-detail">
                    {[
                        ...(cores ? [cores] : []),
                        ...(now.cpu.load ? [t('Load {load}', { load: now.cpu.load.map(number).join(' / ') })] : [])
                    ].join(' · ')}
                </div>
            </div>

            <div class="ms-label">{t('Memory')}</div>
            <div class="ms-row">
                {#if now.memory}
                    <Meter label={t('System memory')} value_text={freeOf(now.memory.available, now.memory.total)} value={share(now.memory.used, now.memory.total)} {...FULL} />
                {:else}
                    <div class="ms-note">{t('This machine’s memory can’t be read.')}</div>
                {/if}
            </div>

            <div class="ms-label">{t('GPU')}</div>
            <div class="ms-rows">
                {#each now.gpus as g, i (i)}
                    <div class="ms-row">
                        <div translate="no">{g.name}</div>
                        {#if g.use != null}
                            <Meter label={t('Use')} value_text={percent(g.use)} value={g.use} optimum={0} />
                        {/if}
                        <Meter
                            label={g.unified ? t('Memory, shared with the system') : t('Memory')}
                            value_text={t('{used} of {total}', { used: bytes(g.used), total: bytes(g.total) })}
                            value={share(g.used, g.total)}
                            {...FULL}
                        />
                        {#if g.temperature != null && g.temperature_limit}
                            {@const limit = g.temperature_limit}
                            <Meter
                                label={t('Temperature')}
                                value_text={g.vendor === 'amd'
                                    ? t('{temperature}, critical at {limit}', { temperature: celsius(g.temperature), limit: celsius(limit) })
                                    : t('{temperature}, slows at {limit}', { temperature: celsius(g.temperature), limit: celsius(limit) })}
                                value={Math.min(g.temperature, limit)}
                                max={limit}
                                low={limit - 15}
                                high={limit - 5}
                                optimum={0}
                            />
                        {:else if g.temperature != null}
                            <div class="ms-head"><div>{t('Temperature')}</div><div>{celsius(g.temperature)}</div></div>
                        {/if}
                        {#if g.driver}<div class="ms-detail">{t('Driver {driver}', { driver: g.driver })}</div>{/if}
                    </div>
                {:else}
                    <div class="ms-note">
                        {now.no_gpu === 'unreadable'
                            ? t('There’s an NVIDIA tool here, but it can’t reach the GPU’s driver: the driver may not be loaded, or the container not given the GPU. JIG’s own models run on the CPU.')
                            : t('No GPU found: JIG’s own models run on the CPU.')}
                    </div>
                {/each}
                <div class="ms-detail">
                    {#each now.runtimes as r (r.label)}
                        <div>
                            {#if !r.build}{t('{runtime}: not installed', { runtime: r.label })}
                            {:else if r.gpu}{t('{runtime}: {build} build, on the GPU', { runtime: r.label, build: r.build })}
                            {:else}{t('{runtime}: {build} build', { runtime: r.label, build: r.build })}{/if}
                        </div>
                    {/each}
                </div>
            </div>
        {/if}
    </div>
</PrefSection>

<style>

    .ms {
        display:               grid;
        grid-template-columns: 8rem 1fr;
        gap:                   var(--space-sm) var(--space-md);
        align-items:           start;
    }

    .ms-label { color: var(--colour-text-secondary); }

    .ms-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        min-width:      0;
    }

    .ms-row {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-width:      0;
    }


    .ms-path {
        color:         var(--colour-text-tertiary);
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        min-width:     0;
        user-select:   text;
    }

    .ms-detail { color: var(--colour-text-secondary); }

    /* A reading without a bar, headed as a Meter's header is. */
    .ms-head {
        display:         flex;
        justify-content: space-between;
        font-size:       var(--font-size-xs);
        color:           var(--colour-progress-text);
    }

    .ms-head > :first-child { font-weight: var(--font-weight-semibold); }

    .ms-note {
        grid-column: 1 / -1;
        color:       var(--colour-text-secondary);
    }

    .ms-rows .ms-note { grid-column: auto; }

</style>
