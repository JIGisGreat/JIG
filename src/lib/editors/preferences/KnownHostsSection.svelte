<!-- Preferences › Connections › SSH Keys' known hosts
     (docs/architecture/ssh-keys/hosts.md#known-hosts): the SSH servers JIG trusts, a row for each
     key (host, port when it isn't 22, type, fingerprint, when it was added), each removed alone, or
     a host's keys together. Add Host… and Paste Lines… in the header open a card for it
     (SshAddHost). -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';
    import SshAddHost from './SshAddHost.svelte';
    import { hostKeyType, loadKnownHosts, removeHost, shortFingerprint, ssh, type KnownHost } from './ssh.svelte.ts';

    let adding = $state<'scan' | 'paste' | null>(null);

    // Followed by the engine's announcements once read, so read only the first time.
    onMount(() => { if (!ssh.hosts_loaded) void loadKnownHosts(); });

    const columns: TableColumn[] = $derived([
        { key: 'host', label: t('Host') },
        { key: 'port', label: t('Port'), width: '4.5rem' },
        { key: 'type', label: t('Type'), width: '8rem' },
        { key: 'fingerprint', label: t('Fingerprint'), width: '10rem' },
        { key: 'added', label: t('Added'), width: '8rem' },
        { key: 'actions', label: '', width: '4.5rem', align: 'right' }
    ]);

    // A host's keys together, and how many each has: the first row of one with several offers
    // removing them all.
    const rows = $derived(ssh.hosts.toSorted((a, b) => a.host.localeCompare(b.host) || a.port - b.port));
    const counts = $derived.by(() => {
        const n = new Map<string, number>();
        for (const h of ssh.hosts) n.set(h.name, (n.get(h.name) ?? 0) + 1);
        return n;
    });
    const firsts = $derived(new Set(rows.filter((h, i) => i === 0 || rows[i - 1].name !== h.name).map((h) => h.id)));

    async function remove(h: KnownHost, all: boolean): Promise<void> {
        try {
            await removeHost(h.host, h.port, all ? '' : h.fingerprint);
        } catch (err) {
            report('error', rpt("Couldn't stop trusting {host}: {error}", { host: h.name, error: message(err) }));
        }
    }

</script>

<PrefSection id="known-hosts" title={t('Known hosts')} description={tip("The SSH servers JIG trusts, checked before a key is lent to one, as well as your own ~/.ssh/known_hosts. A host JIG doesn't know fails rather than being trusted on first sight.")}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:plus" onclick={() => (adding = 'scan')}>{t('Add Host…')}</Button>
        <Button size="sm" variant="ghost" icon="lucide:clipboard-paste" onclick={() => (adding = 'paste')}>{t('Paste Lines…')}</Button>
    {/snippet}

    {#if adding}
        {#key adding}<SshAddHost mode={adding} onclose={() => (adding = null)} />{/key}
    {/if}

    {#if rows.length}
        <PrefTable {columns} rows={rows as unknown as Record<string, unknown>[]} row_key="id" hoverable={false}>
            {#snippet cell(col, r)}
                {@const h = r as unknown as KnownHost}
                {#if col.key === 'host'}
                    <div class="kh-name" translate="no">{h.host}</div>
                {:else if col.key === 'port'}
                    <div>{h.port === 22 ? '' : h.port}</div>
                {:else if col.key === 'type'}
                    <div>{hostKeyType(h.type)}</div>
                {:else if col.key === 'fingerprint'}
                    <div class="kh-fp" translate="no" data-tooltip={h.fingerprint}>{shortFingerprint(h.fingerprint)}</div>
                {:else if col.key === 'added'}
                    {@const at = Date.parse(h.added) / 1000}
                    <div data-tooltip={h.added ? exact(at) : undefined}>{h.added ? relative(at) : '—'}</div>
                {:else}
                    <div class="kh-actions">
                        {#if (counts.get(h.name) ?? 0) > 1 && firsts.has(h.id)}
                            <Button size="xs" variant="ghost" icon="lucide:server-off" tooltip={tip('Remove Host')} aria_label={t('Remove all keys of {host}', { host: h.name })} onclick={() => void remove(h, true)} />
                        {/if}
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" tooltip={tip('Remove Key')} aria_label={t('Remove {type} key of {host}', { type: hostKeyType(h.type), host: h.name })} onclick={() => void remove(h, false)} />
                    </div>
                {/if}
            {/snippet}
        </PrefTable>
    {:else}
        <div class="kh-empty">{t('No known hosts yet.')}</div>
    {/if}
</PrefSection>

<style>

    .kh-name {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .kh-fp { font-family: var(--font-family-mono); }

    .kh-actions {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-3xs);
    }

    .kh-empty { color: var(--colour-text-secondary); }

</style>
