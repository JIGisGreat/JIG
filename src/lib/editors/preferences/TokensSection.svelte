<!-- API tokens (docs/architecture/sign-in/sessions.md#api-tokens): made with a name and shown
     once, listed with when each was made and last used, and revoked. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { account } from '#lib/app/account/account.svelte.ts';
    import AccountChange from '#lib/app/account/AccountChange.svelte';
    import { message } from '#lib/app/errors.ts';
    import { exact, when } from '#lib/app/when.ts';
    import { toast } from '#lib/state/toast.svelte.ts';
    import { copyText } from '#lib/utils/clipboard.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';
    import { makeToken, revokeToken, signIns, type TokenRow } from './sign-ins.svelte.ts';

    let name = $state('');
    let error = $state('');
    let made = $state<{ name: string; token: string } | null>(null);
    let revoking = $state<TokenRow | null>(null);
    // The name asked for, while the password and a code are asked for (`AccountChange`).
    let asking = $state('');

    const columns: TableColumn[] = $derived([
        { key: 'name', label: t('Name') },
        { key: 'made', label: t('Made'), width: '10rem' },
        { key: 'used', label: t('Last Used'), width: '10rem' },
        { key: 'actions', label: '', width: '4rem', align: 'right' }
    ]);
    const row = (t: TokenRow) => ({ ...t }) as unknown as Record<string, unknown>;

    function make(): void {
        const wanted = name.trim();
        if (!wanted) return;
        // Said before the code is asked for, as the engine would after.
        const taken = signIns.tokens.some((t) => t.name.toLocaleLowerCase() === wanted.toLocaleLowerCase());
        error = taken ? t("There's a token named “{name}” already", { name: wanted }) : '';
        if (!taken) asking = wanted;
    }

    /** Given the password and a code: its errors are the dialog's, to try again. */
    async function confirmed(password: string, code: string): Promise<void> {
        made = { name: asking, token: await makeToken(asking, password, code) };
        name = '';
    }

    async function copy(): Promise<void> {
        if (!made) return;
        try {
            await copyText(made.token);
            toast.success(rpt('Copied the token'));
        } catch (err) {
            toast.error(rpt("Couldn't copy the token: {error}", { error: message(err) }));
        }
    }

    // The token being revoked, while the password and a code are asked for (`AccountChange`).
    let confirming = $state<TokenRow | null>(null);

    /** Given the password and a code: its errors are the dialog's, to try again. */
    async function revoke(password: string, code: string): Promise<void> {
        const tok = confirming;
        if (!tok) return;
        await revokeToken(tok.id, password, code);
        if (made?.name === tok.name) made = null;
    }

</script>

<PrefSection id="api-tokens" title={t('API tokens')} description={tip("For scripts and tests, sent as Authorization: Bearer. A token reaches everything a browser signed in does but this page: it can't change the account, and doesn't unlock the secrets.")}>
    {#if account.authentication}
        <!-- Making one is a card of its own (E82a), apart from the list. -->
        <StatusLine role="group" aria-label={t('New token')} title={t('New token')} icon="lucide:key-square">
            <PrefFields>
                <TextField label={t('Name')} placeholder={t('What will use it')} bind:value={name} error={error || undefined} onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') make(); }} />
            </PrefFields>
            <FormActions><Button icon="lucide:plus" disabled={!name.trim()} onclick={make}>{t('Make Token')}</Button></FormActions>
        </StatusLine>
    {:else}
        <div class="tk-off">{t("Tokens are made only with sign-in on: with it off, anyone who reaches JIG could make one to use after it's turned on.")}</div>
    {/if}

    {#if made}
        <Callout variant="success" title={t('Made “{name}”', { name: made.name })} description={tip("Copy it now: this is the only time it's shown.")} />
        <div class="tk-made">
            <code class="tk-token">{made.token}</code>
            <Button size="xs" variant="outline" icon="lucide:copy" onclick={copy}>{t('Copy')}</Button>
            <Button size="xs" variant="ghost" onclick={() => (made = null)}>{t('Done')}</Button>
        </div>
    {/if}

    {#if signIns.tokens.length}
        <PrefTable {columns} rows={signIns.tokens.map(row)} row_key="id" hoverable={false}>
            {#snippet cell(col, r)}
                {@const tok = r as unknown as TokenRow}
                {#if col.key === 'name'}
                    <div class="tk-row-name">{tok.name}</div>
                {:else if col.key === 'made' || col.key === 'used'}
                    <div data-tooltip={exact(tok[col.key]) || undefined}>{tok[col.key] == null ? t('Never') : when(tok[col.key])}</div>
                {:else}
                    <div class="tk-actions">
                        <Button size="xs" variant="ghost" icon="lucide:trash-2" aria_label={t('Revoke {name}', { name: tok.name })} tooltip={tip('Revoke')} onclick={() => (revoking = tok)} />
                    </div>
                {/if}
            {/snippet}
        </PrefTable>
    {:else}
        <div class="tk-empty">{t('No tokens.')}</div>
    {/if}
</PrefSection>

<AccountChange change={asking ? 'token' : null} confirm={confirmed} onclose={() => (asking = '')} />
<AccountChange change={confirming ? 'revoke' : null} confirm={revoke} onclose={() => (confirming = null)} />

{#if revoking}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Revoke “{name}”?', { name: revoking.name })}
        description={tip("Whatever uses it is refused from now on, and what it has open closes. This can't be undone: a new token would have to be made and given to it.")}
        confirm_label={t('Revoke')}
        onconfirm={() => { confirming = revoking; revoking = null; }}
        oncancel={() => (revoking = null)}
        onclose={() => (revoking = null)}
    />
{/if}

<style>

    .tk-off {
        color:       var(--colour-text-secondary);
        line-height: 1.5;
    }

    .tk-made {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-xs);
    }

    .tk-token {
        font-family: var(--font-family-mono);
        word-break:  break-all;
        user-select: all;
    }

    .tk-row-name {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .tk-actions {
        display:         flex;
        justify-content: flex-end;
    }

    .tk-empty { color: var(--colour-text-secondary); }

</style>
