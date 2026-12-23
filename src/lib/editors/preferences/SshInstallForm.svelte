<!-- Install on Host and Remove from Host for one SSH key on Preferences › Connections › SSH Keys
     (docs/architecture/ssh-keys/keys.md#installing-on-a-host), opened under its line: the host,
     port and user whose ~/.ssh/authorized_keys is changed, and the key to sign in with, one the
     host trusts already, or any key JIG lends. The host must be in the known hosts. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { message } from '#lib/app/errors.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { installKey, keyType, ssh, uninstallKey, type SshKey } from './ssh.svelte.ts';

    interface Props {
        key:     SshKey;
        onclose: () => void;
    }

    let { key, onclose }: Props = $props();

    let host = $state('');
    let port = $state(22);
    let user = $state('');
    // The old key, when this one replaced it: what the host trusts until this one is installed.
    let sign_with = $state(ssh.keys.find((k) => k.replaced_by === key.id)?.id ?? '');
    let busy = $state<'install' | 'remove' | null>(null);
    let error = $state('');

    const SIGNERS = $derived([
        { value: '', label: t('Any key JIG lends') },
        ...ssh.keys.filter((k) => k.id !== key.id).map((k) => ({ value: k.id, label: k.name, description: `${keyType(k)} · ${k.fingerprint}` }))
    ]);

    const ready = $derived(!!host.trim() && !!user.trim() && !busy);

    const keep = (e: KeyboardEvent) => e.stopPropagation();

    async function run(which: 'install' | 'remove'): Promise<void> {
        busy = which;
        error = '';
        const on = { host: host.trim(), port, user: user.trim(), sign_with };
        try {
            if (which === 'install') {
                const done = await installKey(key.id, on);
                toast.success(done.added ? rpt('Installed “{name}” for {host}', { name: key.name, host: done.host }) : rpt('“{name}” was installed for {host} already', { name: key.name, host: done.host }));
            } else {
                const done = await uninstallKey(key.id, on);
                toast.success(done.removed ? rpt('Removed “{name}” from {host}', { name: key.name, host: done.host }) : rpt("“{name}” wasn't installed for {host}", { name: key.name, host: done.host }));
            }
            onclose();
        } catch (err) {
            error = message(err);
        } finally {
            busy = null;
        }
    }

</script>

<div class="if" role="group" aria-label={t('Install on host')}>
    <div>{t("Adds its public key to the user's ~/.ssh/authorized_keys on the host, or takes it out, signing in with a key the host trusts already. The host must be in the known hosts below.")}</div>
    <div class="if-target">
        <TextField label={t('Host')} placeholder={t('server.example.org')} bind:value={host} onkeydown={keep} />
        <div class="if-port"><NumberField label={t('Port')} integer min={1} max={65535} value={port} onchange={(v) => (port = v)} /></div>
        <div class="if-user"><TextField label={t('User')} placeholder={t('deploy')} bind:value={user} onkeydown={keep} /></div>
    </div>
    <div class="if-sign">
        <Select label={t('Sign in with')} options={SIGNERS} bind:value={sign_with} />
    </div>
    <FieldHint>{tip('A key the host trusts already: for a key Rotate made, the one it replaced.')}</FieldHint>
    {#if error}<FieldHint variant="error">{error}</FieldHint>{/if}
    <FormActions>
        <Button variant="ghost" onclick={onclose}>{t('Cancel')}</Button>
        <Button variant="outline" icon="lucide:server-off" loading={busy === 'remove'} disabled={!ready} onclick={() => run('remove')}>{t('Remove from Host')}</Button>
        <Button icon="lucide:server" loading={busy === 'install'} disabled={!ready} onclick={() => run('install')}>{t('Install')}</Button>
    </FormActions>
</div>

<style>

    .if {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

    .if-target {
        display:     flex;
        align-items: flex-end;
        flex-wrap:   wrap;
        gap:         var(--space-sm);
    }

    .if-target > :global(:first-child) { flex: 0 1 20rem; }
    .if-port { width: 6rem; }
    .if-user { width: 12rem; }
    .if-sign { max-width: 26rem; }

</style>
