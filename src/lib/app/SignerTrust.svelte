<!-- Trusting a signer (docs/library/sharing/signing.md#trusting-is-the-users-alone), the user's
     alone: a card in Preferences' Trusted Signers (a public line pasted, with the fingerprint its
     owner gave) and in the Import dialog and Add Library's question (a package's signer, its
     fingerprint shown and ticked as checked, as Known Hosts' Add Host ticks a host's key). The
     engine trusts only a fingerprint that is the key's (`trustSigner`). -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { message } from './errors.ts';
    import { trustSigner, type TrustedSigner } from './signers.svelte.ts';

    interface Props {
        /** A package's signer: its fingerprint shown to check. Without one, a line is pasted. */
        signer?:    { fingerprint: string; public: string; type: string } | null;
        /** Dense, inside a dialog. */
        compact?:   boolean;
        onclose:    () => void;
        ontrusted?: (made: TrustedSigner) => void;
    }

    let { signer = null, compact = false, onclose, ontrusted }: Props = $props();

    let line = $state('');
    let fingerprint = $state('');
    let name = $state('');
    let checked = $state(false);
    let busy = $state(false);
    let error = $state('');

    const ready = $derived(signer ? checked : !!line.trim() && !!fingerprint.trim());
    const keep = (e: KeyboardEvent) => e.stopPropagation();

    async function trust(): Promise<void> {
        busy = true;
        error = '';
        try {
            const made = signer
                ? await trustSigner(signer.public, signer.fingerprint, name.trim())
                : await trustSigner(line.trim(), fingerprint.trim(), name.trim());
            toast.success(rpt('Trusted “{name}” to sign packages', { name: made.name }));
            ontrusted?.(made);
            onclose();
        } catch (e) {
            error = message(e);
        } finally {
            busy = false;
        }
    }

</script>

<StatusLine role="group" aria-label={t('Trust signer')} title={t('Trust signer')} icon="lucide:shield-check" {compact}>
    <div class="st" class:st--compact={compact}>
        {#if signer}
            <div>{t("Check this fingerprint with the package's author, where they publish their key (github.com/<user>.keys, say): once trusted, JIG imports what that key signs without asking.")}</div>
            <div class="st-fp" translate="no">{signer.fingerprint}</div>
            <Checkbox {compact} label={t("I've checked it with its author")} checked={checked} onchange={(v) => (checked = v)} />
        {:else}
            <div>{t("The key's public line, as its owner publishes it (github.com/<user>.keys has one per line), and the fingerprint they gave you, which must be its own: nothing is trusted otherwise.")}</div>
            <TextArea {compact} label={t('Public key')} placeholder={t('ssh-ed25519 AAAAC3Nza… ada@example.org')} rows={2} bind:value={line} onkeydown={keep} />
            <TextField {compact} label={t('Fingerprint')} placeholder={t('SHA256:…')} helper={tip('The fingerprint its owner gave you, as ssh-keygen -l prints it')} bind:value={fingerprint} onkeydown={keep} />
        {/if}
        <TextField {compact} label={t('Name')} placeholder={t('The key’s comment')} bind:value={name} onkeydown={keep} />
        {#if error}<FieldHint variant="error">{error}</FieldHint>{/if}
        <FormActions>
            <Button variant="ghost" size={compact ? 'sm' : undefined} onclick={onclose}>{t('Cancel')}</Button>
            <Button icon="lucide:shield-check" size={compact ? 'sm' : undefined} loading={busy} disabled={!ready} onclick={trust}>{t('Trust')}</Button>
        </FormActions>
    </div>
</StatusLine>

<style>

    .st {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

    .st--compact { gap: var(--space-xs); font-size: var(--font-size-sm); }

    .st-fp {
        font-family: var(--font-family-mono);
        word-break:  break-all;
    }

</style>
