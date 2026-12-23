<!-- Who signed a package (docs/library/sharing/signing.md#checking-it), in one line: a trusted
     signer by name, a key JIG doesn't trust by its fingerprint with Trust Signer…
     (`SignerTrust.svelte`), unsigned, or a broken signature with why. The Import dialog's, and Add
     Library's question for a library's packages. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import StatusLine, { type LineDetail, type LineStatus } from '#lib/components/StatusLine.svelte';
    import { hostKeyType, shortFingerprint } from '#lib/editors/preferences/ssh.svelte.ts';
    import { engineText } from './errors.ts';
    import SignerTrust from './SignerTrust.svelte';
    import type { Signature } from './sharing.svelte.ts';

    interface Props {
        signature:  Signature;
        /** What it signs, when it isn't the package the dialog is about: a library's file. */
        file?:      string;
        ontrusted?: () => void;
    }

    let { signature, file, ontrusted }: Props = $props();

    let trusting = $state(false);

    const STATUS: Record<Signature['state'], LineStatus> = { trusted: 'success', unknown: 'warning', unsigned: 'warning', broken: 'error' };
    const ICON: Record<Signature['state'], string> = {
        trusted:  'lucide:shield-check',
        unknown:  'lucide:shield-question',
        unsigned: 'lucide:shield-off',
        broken:   'lucide:shield-x'
    };

    const SAID: Record<Signature['state'], () => string> = {
        trusted:  () => t('Trusted'),
        unknown:  () => t('Unknown signer'),
        unsigned: () => t('Unsigned'),
        broken:   () => t('Broken')
    };

    const signer = $derived(signature.signer);

    const title = $derived.by(() => {
        const s = signature.state;
        if (s === 'trusted' && signer) return file ? t('{file}: signed by {name}', { file, name: signer.name }) : t('Signed by {name}', { name: signer.name });
        if (s === 'unknown') return file ? t('{file}: signed by a key JIG doesn’t trust', { file }) : t('Signed by a key JIG doesn’t trust');
        if (s === 'broken') return file ? t('{file}: its signature is broken', { file }) : t('Its signature is broken');
        return file ? t('{file}: not signed', { file }) : t('Not signed');
    });

    const details = $derived<LineDetail[]>(
        signer ? [hostKeyType(signer.type), { text: shortFingerprint(signer.fingerprint), tooltip: signer.fingerprint, mono: true }] : []
    );

    const said = $derived.by(() => {
        const s = signature.state;
        if (s === 'trusted' && signer?.own) return t('One of your own SSH keys: nothing in it changed since you signed it.');
        if (s === 'trusted') return t('A trusted signer: nothing in it changed since they signed it.');
        if (s === 'unknown') return t('Nothing in it changed since it was signed, but JIG doesn’t know the key: take it only if you trust where it came from, or trust its signer once you’ve checked the fingerprint with them.');
        if (s === 'broken') return t('It changed since it was signed, so it can’t be taken: {why}', { why: engineText(signature.why, signature.why_said) });
        return t('Nothing says who made it: take it only if you trust where it came from.');
    });

</script>

<StatusLine compact title={title} status={STATUS[signature.state]} icon={ICON[signature.state]} said={SAID[signature.state]()} {details}>
    {#snippet actions()}
        {#if signature.state === 'unknown' && signer && !trusting}
            <Button size="xs" variant="ghost" icon="lucide:shield-plus" tooltip={tip('Trust this key to sign packages, once you’ve checked its fingerprint')} onclick={() => (trusting = true)}>{t('Trust Signer…')}</Button>
        {/if}
    {/snippet}
    <div class="sl-said">{said}</div>
    {#if trusting && signer}
        <SignerTrust compact {signer} onclose={() => (trusting = false)} ontrusted={() => ontrusted?.()} />
    {/if}
</StatusLine>

<style>

    .sl-said {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-sm);
    }

</style>
