<!-- A new authenticator's seed to add to the app: the QR code of its `otpauth://` link and its key
     as text, with Copy (docs/architecture/sign-in/account.md#setup). Setup's, and Preferences ›
     Account's New Authenticator. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import QrCode from '#lib/components/QrCode.svelte';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
    import { message } from '../errors.ts';

    interface Props {
        seed: { link: string; key: string };
    }

    let { seed }: Props = $props();

    async function copy(): Promise<void> {
        try {
            await copyText(seed.key.replace(/\s/g, ''));
            toast.success(rpt('Copied the key'));
        } catch (err) {
            toast.error(rpt("Couldn't copy the key: {error}", { error: message(err) }));
        }
    }

</script>

<div class="as">
    <QrCode value={seed.link} aria_label={t("QR code of the authenticator's key")} />
    <div class="as-key">
        <div class="as-label">{t('Key')}</div>

        <code class="as-key-text">{seed.key}</code>
        <Button size="sm" variant="outline" icon="lucide:copy" onclick={copy}>{t('Copy')}</Button>
    </div>
</div>

<style>

    .as {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-md);
    }

    .as-key {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
    }

    .as-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .as-key-text {
        font-family: var(--font-family-mono);
        word-break:  break-all;
        text-align:  center;
        user-select: all;
    }

</style>
