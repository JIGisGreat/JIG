<!-- Sign With (docs/library/sharing/signing.md#sign-with), in the export dialogs: one of JIG's SSH
     keys (docs/architecture/ssh-keys/README.md), or none. A key can't sign while the secrets are
     locked, nor an ECDSA one, whose signatures differ each time; either is offered greyed, saying
     why. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Select, { type SelectOption } from '#lib/components/Select.svelte';
    import { keyType, loadSshKeys, shortFingerprint, ssh, type SshKey } from '#lib/editors/preferences/ssh.svelte.ts';

    interface Props {
        /** The key's id; empty for unsigned. */
        value: string;
    }

    let { value = $bindable() }: Props = $props();

    onMount(() => { if (!ssh.loaded) void loadSshKeys(); });

    /** Why a key can't sign, or empty. */
    function cant(k: SshKey): string {
        if (k.locked) return t('locked until you sign in again');
        if (k.type === 'ecdsa') return t('ECDSA keys can’t sign packages');
        return '';
    }

    const options = $derived<SelectOption[]>([
        { value: '', label: t('Not signed'), icon: 'lucide:shield-off' },
        ...ssh.keys.filter((k) => k.state !== 'replaced').map((k) => ({
            value: k.id,
            label: k.name,
            description: cant(k) || `${keyType(k)} · ${shortFingerprint(k.fingerprint)}`,
            icon: 'lucide:key-round',
            disabled: !!cant(k)
        }))
    ]);

    // A key that can't sign any more (locked, or deleted) isn't kept chosen.
    $effect(() => {
        const k = ssh.keys.find((x) => x.id === value);
        if (value && ssh.loaded && (!k || cant(k))) value = '';
    });

</script>

<Select compact label={t('Sign With')} {options} bind:value tooltip={tip('Who made it, for whoever imports it: they see the key’s fingerprint, and a key they trust lets their workflows import it. Your SSH keys are in Preferences › Connections › SSH Keys.')} />
{#if ssh.keys.length && ssh.keys.every((k) => cant(k))}
    <div class="sw-note">{ssh.keys.some((k) => k.locked) ? t('Your SSH keys are locked until you sign in again, so it can’t be signed now.') : t('None of your SSH keys can sign: make an Ed25519 key in Preferences › Connections › SSH Keys.')}</div>
{/if}

<style>

    .sw-note {
        color:     var(--colour-text-secondary);
        font-size: inherit;
    }

</style>
