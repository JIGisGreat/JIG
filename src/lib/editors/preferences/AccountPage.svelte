<!-- Preferences › Account (docs/architecture/sign-in/README.md), a tab each: who's signed in,
     signing out and the browsers signed in; the secrets' lock and the key file's trade; the
     password, the authenticator and recovery; the API tokens; and the limits on what goes out.
     Each part is a card, what it does in a row at the right of its body. The account is the
     user's alone: none of it has a node. -->
<script lang="ts">

    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import FormActions from '#lib/components/FormActions.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import AccountChange, { type Change } from '#lib/app/account/AccountChange.svelte';
    import { account, loadAccount, signOut, Unlocking } from '#lib/app/account/account.svelte.ts';
    import { message } from '#lib/app/errors.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import LimitsSection from './LimitsSection.svelte';
    import SessionsSection from './SessionsSection.svelte';
    import TokensSection from './TokensSection.svelte';
    import { loadSignIns } from './sign-ins.svelte.ts';

    let change = $state<Change | null>(null);
    // Whether Sign Out Everywhere is asked about (Other Browsers is an account change, `change`).
    let everywhere = $state(false);
    // Whether Sign Out Everywhere revokes the API tokens too.
    let revoke_tokens = $state(false);
    const unlocking = new Unlocking();

    // With sign-in off from the first start there's no account: nothing to change or seal with.
    const has_account = $derived(!account.setup);

    onMount(() => {
        void loadAccount();
        void loadSignIns();
    });

    async function sign_out(all: boolean): Promise<void> {
        try {
            await signOut(all);
        } catch (err) {
            report('error', rpt("Couldn't sign out: {error}", { error: message(err) }));
        }
    }

    const KEY_FILE_SET = () => tip("JIG_KEY_FILE names a file holding the recovery key, and JIG unlocks the secrets from it at each start, before automations run. The trade: anyone who can read that file can read the secrets. Keep it apart from the config folder and its backups, as a Docker secret is.");
    const KEY_FILE_NONE = () => tip("The secrets stay locked after a start until someone signs in. JIG_KEY_FILE, set in the system's environment, can name a file holding the recovery key to unlock them at start, for automations that need them; anyone who can read that file can read the secrets.");

    const CHANGES: { id: Change; label: string; title: string; icon: string; what: string }[] = $derived([
        { id: 'password', label: t('Change Password…'), title: t('Password'), icon: 'lucide:rectangle-ellipsis', what: tip('Signs in and unlocks the secrets after each start. Changing it signs every other browser out; the secrets stay as they are.') },
        { id: 'authenticator', label: t('New Authenticator…'), title: t('Authenticator'), icon: 'lucide:smartphone', what: tip("The app whose six-digit code signs in with the password. A new one replaces it, for a new phone or one that's lost, and makes new recovery codes. It can't be turned off: that's by design, so a password alone never signs in.") },
        { id: 'codes', label: t('New Recovery Codes…'), title: t('Recovery codes'), icon: 'lucide:list-ordered', what: tip("Ten codes, each working once in place of the authenticator's. New ones replace those left.") }
    ]);

</script>

<PrefTab id="signed-in">
<PrefSection id="account" title={t('Account')} description={tip("The one account that signs in to JIG, from any browser, this machine's too.")}>
    {#if !account.authentication}
        <Callout
            variant="warning"
            description={has_account
                ? tip('Sign-in is turned off (JIG_AUTHENTICATION=0): every browser that reaches JIG gets in. The account is kept for when it is turned on again.')
                : tip("Sign-in is turned off (JIG_AUTHENTICATION=0) and there's no account: every browser that reaches JIG gets in, and the secrets are kept plain.")}
        />
    {/if}
    {#if account.untrusted_proxy}
        <Callout
            variant="warning"
            description={tip("{peer} sent a proxy's X-Forwarded-For, which JIG doesn't believe from it, so every visitor through it counts as {peer}, and one visitor's wrong sign-ins can block them all, you too. If it's your proxy, add {peer} to {variable} in the system's environment and restart JIG.", { peer: account.untrusted_proxy, variable: 'JIG_TRUSTED_PROXIES' })}
        />
    {/if}
    {#if has_account}
        <StatusLine
            role="group"
            aria-label={t('Account')}
            title={account.username ?? '…'}
            icon="lucide:circle-user"
            status={account.authentication ? 'success' : 'none'}
            said={account.authentication ? t('Signed in') : t('Sign-in is off')}
            details={[account.authentication ? tip('Signed in here') : tip('Sign-in is off')]}
        >
            {#if account.authentication}
                <FormActions align="start">
                    <Button variant="outline" icon="lucide:log-out" onclick={() => sign_out(false)}>{t('Sign Out')}</Button>
                    <Button variant="outline" icon="lucide:monitor-smartphone" onclick={() => (change = 'others')}>{t('Sign Out Other Browsers…')}</Button>
                    <Button variant="outline" icon="lucide:monitor-x" onclick={() => { revoke_tokens = false; everywhere = true; }}>{t('Sign Out Everywhere…')}</Button>
                </FormActions>
            {/if}
        </StatusLine>
    {/if}
</PrefSection>
{#if has_account && account.authentication}
    <SessionsSection />
{/if}
</PrefTab>

{#if has_account}
    <PrefTab id="secrets">
    <PrefSection id="secrets" title={t('Secrets')} description={tip('The secret variables Preferences saves, such as API keys, are sealed with a key the password unlocks after each start (Environment marks which).')}>
        <div class="ap-lines">
            <StatusLine
                role="group"
                aria-label={t('Secrets')}
                title={t('Secrets')}
                icon={account.locked ? 'lucide:lock' : 'lucide:lock-open'}
                status={account.locked ? 'warning' : 'success'}
                said={account.locked ? t('Locked') : t('Unlocked')}
                details={[account.locked ? tip('Locked since JIG started') : tip('Unlocked until JIG stops')]}
            >
                {#if account.locked}
                    <div>{t("Runs that need one fail until they're unlocked.")}</div>
                    <form class="ap-unlock" onsubmit={unlocking.submit}>
                        <PrefFields>
                            <PasswordInput label={t('Password')} bind:value={unlocking.password} placeholder="" error={unlocking.error || undefined} />
                        </PrefFields>
                        <FormActions><Button type="submit" icon="lucide:lock-open" loading={unlocking.busy} disabled={!unlocking.password}>{t('Unlock')}</Button></FormActions>
                    </form>
                {:else}
                    <div>{t("Signing out doesn't lock them.")}</div>
                {/if}
            </StatusLine>

            <StatusLine
                role="group"
                aria-label={t('Key file')}
                title={t('Key file')}
                icon="lucide:file-key"
                status={account.key_file ? 'success' : 'none'}
                said={account.key_file ? t('Set') : t('None')}
                details={[account.key_file ? tip('Unlocks the secrets at each start') : tip('None')]}
            >
                <div>{account.key_file ? KEY_FILE_SET() : KEY_FILE_NONE()}</div>
            </StatusLine>

            <StatusLine role="group" aria-label={t('Recovery key')} title={t('Recovery key')} icon="lucide:key-round">
                <div>{t("Keeps the secrets through a forgotten password: jig reset-password asks for it. A new one replaces it; the old one, a key file's too, stops opening them.")}</div>
                <FormActions><Button variant="outline" onclick={() => (change = 'key')}>{t('New Recovery Key…')}</Button></FormActions>
            </StatusLine>
        </div>
    </PrefSection>
    </PrefTab>

    <PrefTab id="password">

    <PrefSection id="signing-in" title={t('Signing in')} description={tip('Each change asks for the password and a code again, from the authenticator or a recovery code.')}>
        <div class="ap-lines">
            {#each CHANGES as c (c.id)}
                <StatusLine role="group" aria-label={c.title} title={c.title} icon={c.icon}>
                    <div>{c.what}</div>
                    <FormActions><Button variant="outline" onclick={() => (change = c.id)}>{c.label}</Button></FormActions>
                </StatusLine>
            {/each}
        </div>
    </PrefSection>
    </PrefTab>

    <PrefTab id="api-tokens"><TokensSection /></PrefTab>
{:else}
    <!-- Sign-in off from the first start: nothing to seal, change or make tokens with. -->
    {#each ['secrets', 'password', 'api-tokens'] as id (id)}
        <PrefTab {id}><div class="ap-none">{t("There's no account: sign-in has been off since JIG first started.")}</div></PrefTab>
    {/each}
{/if}

<!-- With or without an account: raising asks for the password and a code, or with sign-in off a
     confirmation (docs/architecture/safeguards/what-goes-out.md#the-limits). -->
<PrefTab id="limits"><LimitsSection /></PrefTab>

<!-- Closed, the tokens are listed again: a new password may have revoked them. -->
<AccountChange {change} confirm={(password, code) => signOut(true, true, password, code)} onclose={() => { change = null; void loadSignIns(); }} />

{#if everywhere}
    <ConfirmDialog
        open
        variant="danger"
        title={t('Sign out everywhere?')}
        description={tip('Every browser signed in to JIG is signed out, this one too, and each must sign in again with the password and a code. API tokens keep working unless they\'re revoked too.')}
        confirm_label={t('Sign Out Everywhere')}
        onconfirm={() => { everywhere = false; if (revoke_tokens) change = 'everywhere'; else void sign_out(true); }}
        oncancel={() => (everywhere = false)}
        onclose={() => (everywhere = false)}
    >
        <Checkbox bind:checked={revoke_tokens} label={t('Revoke the API tokens too')} />
    </ConfirmDialog>
{/if}

<style>

    .ap-lines {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .ap-none { color: var(--colour-text-tertiary); }

    .ap-unlock {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        color:          var(--colour-text-primary);
    }

</style>
