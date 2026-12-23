<!-- New Key and Import Key on Preferences › Connections › SSH Keys
     (docs/architecture/ssh-keys/keys.md#making-and-importing): a card of its own, as API Tokens'
     New Token is, its buttons in its body. New Key takes a name, comment, type and hosts; Import
     Key a private key's text or file, its passphrase (used once, never kept) and the same. `onmade`
     gets the key kept, to show its public half. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import Select from '#lib/components/Select.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { ApiError, message } from '#lib/app/errors.ts';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import { importKey, makeKey, type SshKey } from './ssh.svelte.ts';

    interface Props {
        mode:     'new' | 'import';
        onmade:   (key: SshKey) => void;
        oncancel: () => void;
    }

    let { mode, onmade, oncancel }: Props = $props();

    let name = $state('');
    let comment = $state('');
    let type = $state('ed25519');
    let hosts = $state<string[]>([]);
    let text = $state('');
    let path = $state('');
    let passphrase = $state('');
    let busy = $state(false);
    let error = $state('');
    let wrong_passphrase = $state('');

    const TYPES = $derived([
        { value: 'ed25519', label: 'Ed25519', description: tip('Short and fast; most servers and Git hosts take it.') },
        { value: 'rsa', label: 'RSA 4096', description: tip("For servers that don't take Ed25519.") }
    ]);

    const ready = $derived(mode === 'new' || !!text.trim() || !!path);

    // Keys typed here stay here: the window's shortcuts don't see them.
    const keep = (e: KeyboardEvent) => e.stopPropagation();

    function pick(): void {
        chooseFile({ title: t('Import Key'), action: t('Use Key'), action_icon: 'lucide:file-key', mode: 'open', onpick: (p) => { path = p; text = ''; } });
    }

    async function submit(): Promise<void> {
        busy = true;
        error = '';
        wrong_passphrase = '';
        try {
            const fields = { name: name.trim(), comment: comment.trim(), hosts };
            const made = mode === 'new'
                ? await makeKey({ ...fields, type })
                : await importKey({ ...fields, text: path ? '' : text, path, passphrase });
            onmade(made);
        } catch (err) {
            if (err instanceof ApiError && err.code === 'wrong_passphrase') wrong_passphrase = err.message;
            else error = message(err);
        } finally {
            busy = false;
            passphrase = '';
        }
    }

</script>

<StatusLine role="group" aria-label={mode === 'new' ? t('New key') : t('Import key')} title={mode === 'new' ? t('New key') : t('Import key')} icon={mode === 'new' ? 'lucide:key-round' : 'lucide:file-key'}>
    <div class="kf">
        {#if mode === 'import'}
            <div>{t("The private key's text, or its file: OpenSSH's own or PEM. JIG keeps it sealed, without its passphrase, and never gives it back.")}</div>
            <PrefFields wide>
                {#if path}
                    <TextField label={t('File')} value={path} readonly />
                {:else}
                    <TextArea label={t('Private key')} placeholder={t('-----BEGIN OPENSSH PRIVATE KEY-----')} rows={5} bind:value={text} onkeydown={keep} />
                {/if}
                <FormActions align="start">
                    <Button variant="outline" size="sm" icon="lucide:folder-open" onclick={pick}>{t('Choose File…')}</Button>
                    {#if path}<Button variant="ghost" size="sm" onclick={() => (path = '')}>{t('Paste Text Instead')}</Button>{/if}
                </FormActions>
            </PrefFields>
            <PrefFields>
                <PasswordInput label={t('Passphrase')} placeholder={t('If it has one')} autocomplete="off" bind:value={passphrase} error={wrong_passphrase || undefined} />
                <FieldHint>{tip("Opens it this once; it isn't kept.")}</FieldHint>
            </PrefFields>
        {/if}
        <PrefFields>
            <TextField label={t('Name')} placeholder={mode === 'new' ? t('Ed25519 key') : t("Its comment, or its file's name")} bind:value={name} onkeydown={keep} />
            {#if mode === 'new'}
                <Select label={t('Type')} options={TYPES} bind:value={type} />
            {/if}
            <TextField label={t('Comment')} placeholder={t('me@laptop')} bind:value={comment} onkeydown={keep} />
            <FieldHint>{tip('The end of its public line, which servers show beside it.')}</FieldHint>
            <TagInput label={t('Hosts')} placeholder={t('github.com, *.example.org')} bind:value={hosts} />
            <FieldHint>{tip('Git to one of these hosts uses only this key; none is any host, and ! leaves one out.')}</FieldHint>
        </PrefFields>
        {#if error}<FieldHint variant="error">{error}</FieldHint>{/if}
        <FormActions>
            <Button variant="ghost" onclick={oncancel}>{t('Cancel')}</Button>
            <Button icon={mode === 'new' ? 'lucide:plus' : 'lucide:file-down'} loading={busy} disabled={!ready} onclick={submit}>{mode === 'new' ? t('Make Key') : t('Import Key')}</Button>
        </FormActions>
    </div>
</StatusLine>

<style>

    .kf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

</style>
