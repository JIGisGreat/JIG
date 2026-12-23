<!-- The browsers signed in (docs/architecture/sign-in/sessions.md#sessions), the latest used
     first, each signed out on its own: this one's signs out here, and another's asks for the
     password and a code first. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import type { TableColumn } from '#lib/components/Table.svelte';
    import { signedOut } from '#lib/app/account/account.svelte.ts';
    import AccountChange from '#lib/app/account/AccountChange.svelte';
    import { message } from '#lib/app/errors.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import { exact, when } from '#lib/app/when.ts';
    import PrefSection from './PrefSection.svelte';
    import PrefTable from './PrefTable.svelte';
    import { endSession, signIns, type SessionRow } from './sign-ins.svelte.ts';

    const columns: TableColumn[] = $derived([
        { key: 'browser', label: t('Browser') },
        { key: 'address', label: t('Address'), width: '9rem' },
        { key: 'made', label: t('Signed In'), width: '10rem' },
        { key: 'used', label: t('Last Used'), width: '10rem' },
        { key: 'actions', label: '', width: '7rem', align: 'right' }
    ]);
    const row = (s: SessionRow) => ({ ...s }) as unknown as Record<string, unknown>;

    /** The engine's name for it; an empty user agent has none to give. */
    const named = (s: SessionRow) => (s.browser.trim() ? s.name : t('An unknown browser'));

    // Another browser, while the password and a code are asked for (`AccountChange`).
    let ending = $state<SessionRow | null>(null);

    async function end(s: SessionRow): Promise<void> {
        if (!s.current) {
            ending = s;
            return;
        }
        try {
            await endSession(s.id);
            signedOut();
        } catch (err) {
            report('error', rpt("Couldn't sign that browser out: {error}", { error: message(err) }));
        }
    }

    /** Given the password and a code: its errors are the dialog's, to try again. */
    async function confirmed(password: string, code: string): Promise<void> {
        if (ending) await endSession(ending.id, password, code);
    }

</script>

<PrefSection id="browsers" title={t('Browsers')} description={tip('Each browser signed in. One unused for 30 days is signed out; signing one out here closes what it has open.')}>
    {#if signIns.sessions.length}
        <PrefTable {columns} rows={signIns.sessions.map(row)} row_key="id" hoverable={false}>
            {#snippet cell(col, r)}
                {@const s = r as unknown as SessionRow}
                {#if col.key === 'browser'}
                    <div class="ss-browser" data-tooltip={s.browser || undefined}>{named(s)}</div>
                {:else if col.key === 'address'}
                    <div class="ss-address">{s.address || '—'}</div>
                {:else if col.key === 'made' || col.key === 'used'}
                    <div data-tooltip={exact(s[col.key])}>{when(s[col.key])}</div>
                {:else}
                    <div class="ss-actions">
                        {#if s.current}
                            <span class="ss-this">{t('This browser')}</span>
                        {/if}
                        <Button
                            size="xs"
                            variant="ghost"
                            icon="lucide:log-out"
                            aria_label={t('Sign out {browser}', { browser: named(s) })}
                            tooltip={s.current ? tip('Sign out here') : tip('Sign this browser out')}
                            onclick={() => end(s)}
                        />
                    </div>
                {/if}
            {/snippet}
        </PrefTable>
    {:else if signIns.error}
        <div class="ss-error" role="alert">{t("Couldn't list them: {error}", { error: signIns.error })}</div>
    {/if}
</PrefSection>

<AccountChange change={ending ? 'session' : null} confirm={confirmed} onclose={() => (ending = null)} />

<style>

    .ss-browser {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ss-address { font-family: var(--font-family-mono); }

    .ss-actions {
        display:         flex;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-3xs);
    }

    .ss-this { color: var(--colour-text-secondary); }

    .ss-error { color: var(--colour-feedback-error-text); }

</style>
