<!-- Asked before an asset library whose packages a trusted signer didn't all sign is added or
     pointed at (docs/library/assets.md#asset-libraries), as File › Import asks about a package:
     each package's signer (`app/SignatureLine.svelte`, with Trust Signer… for a key JIG doesn't
     know), then Add Anyway or Cancel. A node never adds one. Shown by `libraryTrust.asking`. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SignatureLine from '#lib/app/SignatureLine.svelte';
    import { answerLibrary, assetLibraries, libraryTrust } from '#lib/editors/assets/asset-libraries.svelte.ts';

    let open = $state(false);
    let busy = $state(false);

    $effect(() => { if (libraryTrust.asking) open = true; });

    const asking = $derived(libraryTrust.asking);
    const name = $derived(asking ? (asking.name || assetLibraries.list.find((l) => l.id === asking.id)?.name || asking.path.split('/').pop() || '') : '');

    async function answer(allow: boolean): Promise<void> {
        busy = true;
        try {
            await answerLibrary(allow);
        } finally {
            busy = false;
        }
        if (!libraryTrust.asking) open = false;
    }

    function close(): void {
        open = false;
        libraryTrust.asking = null;
    }

</script>

<Modal bind:open title={asking?.id ? t('Point “{name}” here?', { name }) : t('Add “{name}”?', { name })} size="md" onclose={close}>
    {#if asking}
        <div class="lt win-chrome">
            <div>{t('A library’s workflows run as they are, linked from it without an import, so its packages are held to what the Import File node takes: these weren’t signed by a key JIG trusts. Add it only if you trust where they came from.')}</div>
            <div class="lt-list">
                {#each asking.packages as p (p.file)}
                    <SignatureLine signature={p.signature} file={p.file} ontrusted={() => void answer(false)} />
                {/each}
            </div>
        </div>
    {/if}
    {#snippet footer()}
        <div class="lt-actions">
            <Button variant="outline" onclick={close}>{t('Cancel')}</Button>
            <Button icon="lucide:library" loading={busy} onclick={() => void answer(true)}>{t('Add Anyway')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .lt {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        font-size:      var(--font-size-sm);
    }

    .lt-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-height:     20rem;
        overflow-y:     auto;
    }

    .lt-actions {
        display:         flex;
        width:           100%;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
