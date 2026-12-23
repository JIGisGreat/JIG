<!-- Preferences › System › Runtimes (docs/ai/models/runtime.md#installed-from-preferences): JIG's
     own runtimes, llama.cpp and PyTorch, each installed for the GPU found, and Chromium, which
     draws layouts. The build that suits this machine is picked, with why; another can be chosen.
     Each is one line (StatusLine, d04b); an install shows its progress under it as the engine
     announces it, and can be stopped. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { bytes } from '#lib/utils/bytes.ts';
    import { listOf } from '#lib/utils/list.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import Select from '#lib/components/Select.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import PrefSection from './PrefSection.svelte';
    import { cancelInstall, checkForUpdate, installRuntime, loadRuntimes, removeRuntime, runtimes, type Runtime } from './runtimes.svelte.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { engineText, errorText } from '#lib/app/errors.ts';

    onMount(loadRuntimes);

    // The build picked to install, by runtime; the one that suits this machine until another is.
    let picked = $state<Record<string, string>>({});
    const chosen = (r: Runtime) => picked[r.id] ?? r.installed?.variant ?? r.recommended?.build ?? '';

    const size = (n: number) => bytes(n);

    // The GPUs found, before why the build suits them; why says when there's none.
    function machine(r: Runtime): string {
        const gpus = r.gpus.map((g) => (g.total ? t('{gpu} ({size})', { gpu: g.name, size: size(g.total) }) : g.name));
        return gpus.length ? t('This machine has {gpus}.', { gpus: listOf(gpus) }) : '';
    }

    // Install the build picked, when it isn't the one installed.
    const installable = (r: Runtime) => !r.installed || chosen(r) !== r.installed.variant;

    // The day it was installed, here (2026-10-27).
    const day = (iso: string) => new Date(iso).toLocaleDateString(locale(), { dateStyle: 'medium' });

    const loaded = (r: Runtime) => (r.workers ? [tip(['{n} model loaded', '{n} models loaded'], { n: r.workers })] : []);

    function going(r: Runtime): { value: number; label: string; indeterminate: boolean } {
        const p = r.installing!;
        if (p.step === 'unpack') return { value: 0, label: t('Unpacking {name}…', { name: p.label }), indeterminate: true };
        const value = p.total ? Math.round((p.done / p.total) * 100) : 0;
        return { value, label: t('Downloading {name}: {done} of {total}', { name: p.label, done: size(p.done), total: size(p.total) }), indeterminate: !p.total };
    }

</script>

<PrefSection id="runtimes"
    title={t('Runtimes')}
    description={tip("Programs JIG runs itself, so nothing else has to be installed, each downloaded into JIG's data folder: llama.cpp and PyTorch run models on this machine's GPU (on the CPU without one, more slowly), and Chromium draws layouts to PDFs and pictures.")}
>
    {#if runtimes.error}
        <div class="rt-error" role="alert">{t("Couldn't read the runtimes: {error}", { error: runtimes.error })}</div>
    {/if}

    <div class="rt-list">
        {#each runtimes.list as r (r.id)}
            {@const i = r.installed}
            <div role="group" aria-label={r.label}>
                <StatusLine
                    title={r.label}
                    status={r.installing ? 'busy' : i ? 'success' : 'none'}
                    said={r.installing ? t('Installing') : i ? t('Installed') : t('Not installed')}
                    details={i ? [tip('{name}, {build}, {size}', { name: i.label, build: i.build, size: size(i.size) }), tip('Installed {day}', { day: day(i.installed) }), ...loaded(r)] : [tip('Not installed')]}
                    role={i ? 'status' : undefined}
                    aria-label={i ? t('{name} installed', { name: r.label }) : undefined}
                >
                    {#snippet actions()}
                        {#if r.installing}
                            <Button size="sm" variant="ghost" icon="lucide:square" tooltip={tip('Stop')} onclick={() => cancelInstall(r.id)} />
                        {:else}
                            {#if r.builds.length}
                                <div class="rt-build">
                                    <Select
                                        compact
                                        label={t('Build', null, 'version')}
                                        value={chosen(r)}
                                        options={r.builds.map((b) => ({
                                            value: b.build,
                                            label: t('{name} ({size} download)', { name: b.label, size: size(b.size) }),
                                            description: b.build === r.recommended?.build ? tip('Suits this machine') : ''
                                        }))}
                                        onchange={(o) => { if (o) picked[r.id] = o.value; }}
                                    />
                                </div>
                                {#if installable(r)}
                                    <Button size="sm" variant="outline" icon="lucide:download" onclick={() => installRuntime(r.id, chosen(r))}>{t('Install')}</Button>
                                {/if}
                            {/if}
                            {#if i}
                                {#if r.update}
                                    <Button size="sm" variant="outline" icon="lucide:download" onclick={() => installRuntime(r.id, i.variant)}>{t('Update to {version}', { version: r.current })}</Button>
                                {:else}
                                    <Button size="sm" variant="ghost" icon="lucide:refresh-cw" tooltip={tip('Check for Updates')} onclick={() => checkForUpdate(r.id)} />
                                {/if}
                                <Button size="sm" variant="ghost" icon="lucide:trash-2" tooltip={tip('Remove {name}', { name: r.label })} onclick={() => removeRuntime(r.id)} />
                            {/if}
                        {/if}
                    {/snippet}
                    <div>{tip.engine(r.description)}</div>
                    <div>{machine(r)}{#if machine(r) && r.why}{' '}{/if}{engineText(r.why, r.why_said, t.engine)}</div>
                    {#if r.installing}
                        {@const g = going(r)}
                        <ProgressBar value={g.value} label={g.label} indeterminate={g.indeterminate} />
                    {/if}
                    {#if r.error}
                        <div role="alert"><FieldHint variant="error">{errorText(r)}</FieldHint></div>
                    {/if}
                </StatusLine>
            </div>
        {/each}
    </div>
</PrefSection>

<style>

    .rt-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .rt-build { width: 16rem; }

    .rt-error { color: var(--colour-feedback-error-text); }

</style>
