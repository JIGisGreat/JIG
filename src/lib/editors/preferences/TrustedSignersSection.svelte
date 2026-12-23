<!-- Preferences › Connections › SSH Keys' trusted signers
     (docs/library/sharing/signing.md#trusted-signers), beside the known hosts and laid out as they
     are: the keys whose packages JIG trusts, a row for each (name, type, fingerprint, when it was
     added), each removed alone. Add Signer… opens a card (`app/SignerTrust.svelte`) for a public
     line and the fingerprint its owner gave; only the user adds one
     (docs/architecture/operations/how-it-works.md#the-exceptions). -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import SignerTrust from '#lib/app/SignerTrust.svelte';
    import { loadSigners, removeSigner, signers, type TrustedSigner } from '#lib/app/signers.svelte.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';
    import { hostKeyType, shortFingerprint } from './ssh.svelte.ts';

    let adding = $state(false);

    // Followed by the engine's announcements once read, so read only the first time.
    onMount(() => { if (!signers.loaded) void loadSigners(); });

    const columns: TableColumn[] = $derived([
        { key: 'name', label: t('Name') },
        { key: 'type', label: t('Type'), width: '8rem' },
        { key: 'fingerprint', label: t('Fingerprint'), width: '10rem' },
        { key: 'added', label: t('Added'), width: '8rem' },
        { key: 'actions', label: '', width: '3rem', align: 'right' }
    ]);

    const rows = $derived(signers.list.toSorted((a, b) => a.name.localeCompare(b.name)));

    async function remove(s: TrustedSigner): Promise<void> {
        try {
            await removeSigner(s.fingerprint);
        } catch (err) {
            report('error', rpt("Couldn't stop trusting “{name}”: {error}", { name: s.name, error: message(err) }));
        }
    }

</script>

<PrefSection id="trusted-signers" title={t('Trusted signers')} description={tip('The keys whose packages JIG trusts: File › Import names who signed a package, and the Import File node and asset libraries a node adds take only what one of these signed. A key is trusted only once you’ve confirmed its fingerprint with its owner.')}>
    {#snippet actions()}
        <Button size="sm" variant="ghost" icon="lucide:shield-plus" onclick={() => (adding = true)}>{t('Add Signer…')}</Button>
    {/snippet}

    {#if adding}
        <SignerTrust onclose={() => (adding = false)} />
    {/if}

    {#if signers.error}
        <div class="ts-empty">{signers.error}</div>
    {:else if rows.length}
        <PrefTable {columns} rows={rows as unknown as Record<string, unknown>[]} row_key="fingerprint" hoverable={false}>
            {#snippet cell(col, r)}
                {@const s = r as unknown as TrustedSigner}
                {#if col.key === 'name'}
                    <div class="ts-name">{s.name}</div>
                {:else if col.key === 'type'}
                    <div>{hostKeyType(s.type)}</div>
                {:else if col.key === 'fingerprint'}
                    <div class="ts-fp" translate="no" data-tooltip={s.fingerprint}>{shortFingerprint(s.fingerprint)}</div>
                {:else if col.key === 'added'}
                    {@const at = Date.parse(s.added) / 1000}
                    <div data-tooltip={s.added ? exact(at) : undefined}>{s.added ? relative(at) : '—'}</div>
                {:else}
                    <div class="ts-actions">
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" tooltip={tip('Stop Trusting')} aria_label={t('Stop trusting {name}', { name: s.name })} onclick={() => void remove(s)} />
                    </div>
                {/if}
            {/snippet}
        </PrefTable>
    {:else}
        <div class="ts-empty">{t('No trusted signers yet.')}</div>
    {/if}
</PrefSection>

<style>

    .ts-name {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ts-fp { font-family: var(--font-family-mono); }

    .ts-actions {
        display:         flex;
        justify-content: flex-end;
    }

    .ts-empty { color: var(--colour-text-secondary); }

</style>
