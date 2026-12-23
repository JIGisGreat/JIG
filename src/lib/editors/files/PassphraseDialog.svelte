<!-- The File Browser's passphrase dialog, for Encrypt (asked twice) and Decrypt
     (docs/editors/file-browser/nodes.md#archives-and-encryption). A wrong passphrase stays in it,
     to try again. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Modal from '#lib/components/Modal.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import type { Browser } from './browser.svelte.ts';
    import { usePassphrase } from './file-ops.ts';
    import { baseName } from './files.svelte.ts';

    interface Props {
        b:    Browser;
        mode: 'encrypt' | 'decrypt';
        path: string;
    }

    let { b, mode, path }: Props = $props();

    let passphrase = $state('');
    let again = $state('');
    let error = $state('');
    let working = $state(false);

    const close = () => (b.secret = null);

    async function use() {
        if (working) return;
        if (!passphrase) return void (error = t('Type a passphrase.'));
        if (mode === 'encrypt' && passphrase !== again) return void (error = t("The passphrases don't match."));
        error = '';
        working = true;
        try {
            error = await usePassphrase(b, mode, path, passphrase);
        } finally {
            working = false;
        }
        if (!error) close();
    }

</script>

<Modal open title={mode === 'encrypt' ? t('Encrypt “{name}”', { name: baseName(path) }) : t('Decrypt “{name}”', { name: baseName(path) })} size="sm" onclose={close}>
    <form class="pp" onsubmit={(e) => { e.preventDefault(); void use(); }}>
        <div class="pp-note">
            {mode === 'encrypt'
                ? t('An encrypted copy is written beside it, in age’s format, so age -d opens it too. The original stays as it is. Without the passphrase, nothing can open the copy.')
                : t('What it decrypts to is written beside it.')}
        </div>
        <PasswordInput label={t('Passphrase')} bind:value={passphrase} autocomplete={mode === 'encrypt' ? 'new-password' : 'current-password'} placeholder="" error={mode === 'decrypt' ? error : ''} />
        {#if mode === 'encrypt'}
            <PasswordInput label={t('Again')} bind:value={again} autocomplete="new-password" placeholder="" {error} />
        {/if}
        <button type="submit" hidden aria-hidden="true"></button>
    </form>
    {#snippet footer()}
        <div class="pp-actions">
            <Button variant="outline" onclick={close}>{t('Cancel')}</Button>
            <Button icon={mode === 'encrypt' ? 'lucide:lock' : 'lucide:lock-open'} disabled={working} onclick={() => void use()}>
                {working ? (mode === 'encrypt' ? t('Encrypting…') : t('Decrypting…')) : mode === 'encrypt' ? t('Encrypt') : t('Decrypt')}
            </Button>
        </div>
    {/snippet}
</Modal>

<style>

    .pp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .pp-note {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-sm);
    }

    .pp-actions {
        display:         flex;
        width:           100%;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
