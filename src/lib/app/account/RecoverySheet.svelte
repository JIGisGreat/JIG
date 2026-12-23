<!-- The recovery codes and the recovery key, shown once
     (docs/architecture/sign-in/account.md#setup), with Copy and Download as a text file: setup's
     last step, and Preferences › Account's new ones. The browser's download, not JIG's file dialog:
     they're for keeping off this machine. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
    import { message } from '../errors.ts';

    interface Props {
        username:      string;
        /** None when only the recovery key is new. */
        codes:         string[];
        /** A new account's, or a new key; null when only the codes are new. */
        recovery_key?: string | null;
    }

    let {
        username,
        codes,
        recovery_key = null,
    }: Props = $props();

    const text = $derived(
        [
            ...(codes.length
                ? [
                      t('JIG recovery codes for {username}', { username: username.trim() }),
                      t('Each works once, in place of the code from the authenticator app.'),
                      '',
                      ...codes,
                      ''
                  ]
                : [t("JIG's recovery key for {username}", { username: username.trim() }), '']),
            ...(recovery_key
                ? [
                      ...(codes.length ? [t('Recovery key')] : []),
                      t('The recovery key keeps your secrets, such as API keys, through a forgotten password: {command} asks for it. Keep it apart from this machine.', { command: 'jig reset-password' }),
                      '',
                      recovery_key
                  ]
                : []),
            ''
        ].join('\n')
    );

    async function copy(): Promise<void> {
        try {
            await copyText(text);
            toast.success(!codes.length ? rpt('Copied the recovery key') : recovery_key ? rpt('Copied the recovery codes and key') : rpt('Copied the recovery codes'));
        } catch (err) {
            toast.error(rpt("Couldn't copy them: {error}", { error: message(err) }));
        }
    }

    function download(): void {
        const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'jig-recovery.txt';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

</script>

<div class="rs">
    {#if codes.length}
        <div class="rs-text">{t("Each recovery code works once in place of the authenticator's code, if you lose it. This is the only time they're shown.")}</div>
        <div class="rs-codes" aria-label={t('Recovery codes')}>
            {#each codes as code (code)}
                <code class="rs-code">{code}</code>
            {/each}
        </div>
    {/if}
    {#if recovery_key}
        {@const values = { command: 'jig reset-password' }}
        <div class="rs-text">
            {#each codes.length
                ? t.parts('The recovery key keeps your secrets, such as API keys, through a forgotten password: {command} asks for it. Keep it apart from this machine.', values)
                : t.parts('This is the only time the recovery key is shown. It keeps your secrets, such as API keys, through a forgotten password: {command} asks for it. Keep it apart from this machine.', values) as part, i (i)}{#if typeof part === 'string'}{part}{:else}<code>{part.value}</code>{/if}{/each}
        </div>
        <code class="rs-key" aria-label={t('Recovery key')}>{recovery_key}</code>
    {/if}
    <div class="rs-actions">
        <Button size="sm" variant="outline" icon="lucide:copy" onclick={copy}>{t('Copy')}</Button>
        <Button size="sm" variant="outline" icon="lucide:download" onclick={download}>{t('Download')}</Button>

    </div>
</div>

<style>

    .rs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .rs-text {
        color:       var(--colour-text-secondary);
        line-height: 1.5;
    }

    .rs-codes {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(9rem, 1fr));
        gap:                   var(--space-xs) var(--space-md);
        padding:               var(--space-md);
        border-radius:         var(--radius-lg);
        background:            var(--colour-bg-subtle);
    }

    .rs-code,
    .rs-key {
        font-family:          var(--font-family-mono);
        font-size:            var(--font-size-md);
        font-variant-numeric: tabular-nums;
        user-select:          all;
    }

    .rs-key {
        padding:       var(--space-md);
        border-radius: var(--radius-lg);
        background:    var(--colour-bg-subtle);
        word-break:    break-all;
        text-align:    center;
    }

    .rs-actions {
        display: flex;
        gap:     var(--space-sm);
    }

</style>
