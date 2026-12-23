<!-- The sidebar's container (docs/editors/containers/editor.md#the-sidebar): its state and actions,
     its name to rename it, its CPU and memory while it runs (read only while it's shown), and what
     Docker says of it: image, stack, ports, networks, mounts, restart policy, command and
     environment. JIG's own is marked, what would stop it disabled, saying why. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { renameContainer } from './container-actions.ts';
    import { dated, ownWhy, portText, stateOf } from './container-words.ts';
    import { containers, type Container, type Inspected } from './containers.svelte.ts';
    import { containerItems } from './containers-menus.ts';
    import type { ContainersView } from './containers-view.svelte.ts';
    import Facts from './Facts.svelte';

    interface Props {
        cv:     ContainersView;
        detail: Inspected & Container;
    }

    let { cv, detail }: Props = $props();

    const doc = $derived(detail.inspect as { Config?: { Cmd?: string[]; Env?: string[]; Entrypoint?: string[] }; HostConfig?: { RestartPolicy?: { Name?: string } }; Mounts?: { Type?: string; Name?: string; Source?: string; Destination?: string; RW?: boolean }[] });
    const st = $derived(stateOf(detail));
    const use = $derived(detail.state === 'running' ? containers.stats[detail.id] : undefined);
    const made = $derived(dated(detail.created));
    // The actions as the row's right-click has them, but for Rename, which is the field.
    const actions = $derived(containerItems(cv, detail).filter((i) => i.id !== 'rename'));

    let name_field: HTMLDivElement | undefined = $state();
    $effect(() => {
        if (cv.renaming && name_field) {
            name_field.querySelector('input')?.select();
            cv.renaming = false;
        }
    });

    function renamed(e: Event) {
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        if (name && name !== detail.name) void renameContainer(detail.id, name);
    }

    const restart = $derived(doc.HostConfig?.RestartPolicy?.Name || 'no');
    const restartLabel = $derived(({ no: t('No'), always: t('Always'), 'unless-stopped': t('Unless Stopped'), 'on-failure': t('On Failure') } as Record<string, string>)[restart] ?? restart);

</script>

<div class="cp">
    <StatusLine compact title={detail.name} status={st.tone} said={st.label} details={[st.label, ...(detail.status && detail.status !== detail.state ? [{ text: detail.status }] : [])]}>
        {#snippet badges()}
            {#if detail.own}<span data-tooltip={tip('JIG runs in this container')}><Badge compact text={t('JIG')} colour="primary" /></span>{/if}
        {/snippet}
    </StatusLine>

    <div class="cp-actions" role="toolbar" aria-label={t('Container actions')}>
        {#each actions as a (a.id)}
            <Button size="xs" variant="ghost" icon={a.icon} disabled={a.disabled} tooltip={a.description ?? a.label} onclick={a.onclick} aria_label={a.label} />
        {/each}
    </div>

    <div bind:this={name_field}>
        <TextField compact label={t('Name')} value={detail.name} disabled={detail.own} helper={detail.own ? ownWhy() : undefined} onchange={renamed} />
    </div>

    {#if detail.state === 'running'}
        <div class="cp-usage" role="group" aria-label={t('Usage')}>
            <div class="cp-meter">
                <div class="cp-label">{t('CPU')}</div>
                <div class="cp-num">{use ? `${use.cpu.toLocaleString(locale())}%` : '…'}</div>
            </div>
            <ProgressBar value={use ? Math.min(100, use.cpu / Math.max(1, use.cpus)) : 0} thickness="0.25rem" aria_label={t('CPU')} />
            <div class="cp-meter">
                <div class="cp-label">{t('Memory')}</div>
                <div class="cp-num">{use ? (use.limit ? t('{used} of {limit}', { used: bytes(use.used), limit: bytes(use.limit) }) : bytes(use.used)) : '…'}</div>
            </div>
            <ProgressBar value={use?.limit ? (use.used / use.limit) * 100 : 0} thickness="0.25rem" aria_label={t('Memory')} />
        </div>
    {/if}

    <Facts facts={[
        { label: t('Image'), value: detail.image },
        { label: t('Stack'), value: detail.project ? `${detail.project}${detail.service ? ` › ${detail.service}` : ''}` : '' },
        { label: t('Created'), value: made.text, tooltip: made.full, ours: true },
        { label: t('Restart'), value: restartLabel, ours: true },
        { label: t('Ports'), value: detail.ports.map(portText).join('\n'), mono: true },
        { label: t('Networks'), value: detail.ips.map((x) => `${x.network} ${x.ip}`).join('\n'), mono: true },
        { label: t('Command'), value: [...(doc.Config?.Entrypoint ?? []), ...(doc.Config?.Cmd ?? [])].join(' '), mono: true },
        { label: t('ID'), value: detail.id, mono: true }
    ]} />

    {#if doc.Mounts?.length}
        <CollapsibleSection compact title={t('Mounts')}>
            <Facts facts={doc.Mounts.map((m) => ({ label: m.Destination ?? '', value: `${m.Name || m.Source || ''}${m.RW === false ? ' (ro)' : ''}`, mono: true }))} />
        </CollapsibleSection>
    {/if}
    {#if doc.Config?.Env?.length}
        <CollapsibleSection compact open={false} title={t('Environment')}>
            <Facts facts={doc.Config.Env.map((line) => ({ label: line.split('=')[0], value: line.slice(line.indexOf('=') + 1), mono: true }))} />
        </CollapsibleSection>
    {/if}
</div>

<style>

    .cp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .cp-actions { display: flex; flex-wrap: wrap; }

    .cp-usage {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        font-size:      var(--font-size-xs);
    }

    .cp-meter {
        display:         flex;
        justify-content: space-between;
    }

    .cp-label { color: var(--colour-text-tertiary); }
    .cp-num { font-variant-numeric: tabular-nums; }

</style>
