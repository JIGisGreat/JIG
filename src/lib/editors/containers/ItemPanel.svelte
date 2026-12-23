<!-- The sidebar's image, network or volume (docs/editors/containers/editor.md#the-sidebar): what
     Docker says of it and what acts on it; a network's containers, each disconnected here, and any
     other connected to it. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import { connectNetwork } from './container-actions.ts';
    import { dated, KIND_ICONS, kindLabel } from './container-words.ts';
    import { listPage, type Container, type Image, type Inspected, type Network, type Volume } from './containers.svelte.ts';
    import { itemItems } from './containers-menus.ts';
    import type { ContainersView } from './containers-view.svelte.ts';
    import Facts from './Facts.svelte';

    interface Props {
        cv:     ContainersView;
        detail: Inspected;
    }

    let { cv, detail }: Props = $props();

    const kind = $derived(cv.space.kind);
    const made = $derived(dated(detail.created));
    const actions = $derived(itemItems(cv, detail).filter((i) => i.id !== 'prune' && i.id !== 'prune-all'));
    const used = (n: number) => (n ? t(['{n} container', '{n} containers'], { n }) : t('Unused'));

    const title = $derived(kind === 'images' ? ((detail as Image).tags[0] ?? (detail as Image).short_id) : 'name' in detail ? detail.name : '');

    // A network's containers, and the others to connect: every container's name, asked once shown.
    const attached = $derived(
        kind === 'networks'
            ? Object.entries((detail.inspect.Containers ?? {}) as Record<string, { Name?: string; IPv4Address?: string }>).map(([id, c]) => ({ id, name: c.Name ?? id.slice(0, 12), ip: c.IPv4Address ?? '' }))
            : []
    );
    let all = $state<Container[]>([]);
    let joining = $state('');
    $effect(() => {
        if (kind !== 'networks') return;
        void listPage('containers', { offset: 0, limit: 500 }).then((p) => (all = (p?.items ?? []) as Container[]));
    });
    const others = $derived(all.filter((c) => !attached.some((a) => a.id === c.id)).map((c) => ({ value: c.id, label: c.name })));

    const facts = $derived.by(() => {
        if (kind === 'images') {
            const i = detail as Image & Inspected;
            const doc = i.inspect as { Os?: string; Architecture?: string; Config?: { ExposedPorts?: Record<string, unknown> } };
            return [
                { label: t('Tags'), value: i.tags.join('\n') },
                { label: t('Size'), value: bytes(i.size), ours: true },
                { label: t('Created'), value: made.text, tooltip: made.full, ours: true },
                { label: t('In Use'), value: used(i.containers), ours: true },
                { label: t('Platform'), value: [doc.Os, doc.Architecture].filter(Boolean).join('/') },
                { label: t('Exposes'), value: Object.keys(doc.Config?.ExposedPorts ?? {}).join(', '), mono: true },
                { label: t('ID'), value: i.id, mono: true }
            ];
        }
        if (kind === 'networks') {
            const n = detail as Network & Inspected;
            const ipam = (n.inspect.IPAM as { Config?: { Subnet?: string; Gateway?: string }[] } | undefined)?.Config?.[0];
            return [
                { label: t('Driver'), value: n.driver },
                { label: t('Scope'), value: n.scope },
                { label: t('Subnet'), value: ipam?.Subnet, mono: true },
                { label: t('Gateway'), value: ipam?.Gateway, mono: true },
                { label: t('Internal'), value: n.internal ? t('Yes') : t('No'), ours: true },
                { label: t('Created'), value: made.text, tooltip: made.full, ours: true },
                { label: t('ID'), value: n.id, mono: true }
            ];
        }
        const v = detail as Volume & Inspected;
        return [
            { label: t('Driver'), value: v.driver },
            { label: t('Stack'), value: v.project },
            { label: t('In Use'), value: used(v.containers), ours: true },
            { label: t('Created'), value: made.text, tooltip: made.full, ours: true },
            { label: t('Mount Point'), value: v.mountpoint, mono: true }
        ];
    });

    async function connect() {
        if (joining && (await connectNetwork((detail as Network).id, joining, true))) joining = '';
    }

</script>

<div class="ip">
    <StatusLine compact {title} status="none" icon={KIND_ICONS[kind]} said={kindLabel(kind)} />
    <div class="ip-actions" role="toolbar" aria-label={t('Actions')}>
        {#each actions as a (a.id)}
            <Button size="xs" variant="ghost" icon={a.icon} disabled={a.disabled} tooltip={a.description ?? a.label} onclick={a.onclick}>{a.label}</Button>
        {/each}
    </div>
    <Facts {facts} />

    {#if kind === 'networks'}
        <div class="ip-heading">{t('Containers')}</div>
        {#each attached as a (a.id)}
            <div class="ip-attached">
                <div class="ip-name" translate="no">{a.name}</div>
                <div class="ip-ip" translate="no">{a.ip}</div>
                <Button size="xs" variant="ghost" icon="lucide:unplug" tooltip={tip('Disconnect from the network')} onclick={() => void connectNetwork((detail as Network).id, a.id, false)} />
            </div>
        {:else}
            <div class="ip-muted">{t('No container is connected.')}</div>
        {/each}
        <div class="ip-connect">
            <Select compact label={t('Connect')} placeholder={t('A container…')} options={others} value={joining} onchange={(o) => (joining = o?.value ?? '')} />
            <Button size="xs" variant="outline" icon="lucide:plug" disabled={!joining} onclick={connect}>{t('Connect')}</Button>
        </div>
    {/if}
</div>

<style>

    .ip {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .ip-actions { display: flex; flex-wrap: wrap; gap: var(--space-2xs); }

    .ip-heading {
        color:       var(--colour-text-tertiary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
    }

    .ip-attached {
        display:               grid;
        grid-template-columns: minmax(0, 1fr) auto auto;
        align-items:           center;
        gap:                   var(--space-xs);
        font-size:             var(--font-size-xs);
    }

    .ip-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .ip-ip { font-family: var(--font-family-mono); color: var(--colour-text-secondary); }
    .ip-muted { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    .ip-connect {
        display:               grid;
        grid-template-columns: minmax(0, 1fr) auto;
        gap:                   var(--space-xs);
        align-items:           center;
    }

</style>
