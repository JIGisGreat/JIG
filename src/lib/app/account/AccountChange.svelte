<!-- A change to the account from Preferences › Account
     (docs/architecture/sign-in/account.md#recovery): a new password, a new authenticator, new
     recovery codes, a new recovery key, a new API token, higher limits on what goes out, Sign Out
     Other Browsers, signing out another browser, revoking a token and Sign Out Everywhere with the
     tokens revoked too. Each asks for the password and a code
     again, from the authenticator or a recovery code; a new authenticator is then added to the app
     and confirmed with its code, and what's new is shown once (a token by its section, `confirm`). -->
<script lang="ts" module>

    export type Change = 'password' | 'authenticator' | 'codes' | 'key' | 'token' | 'limits' | 'others' | 'session' | 'revoke' | 'everywhere';

    /** The changes whose work is the caller's (`confirm`), once the password and code are given. */
    const CALLERS: Change[] = ['token', 'limits', 'session', 'revoke', 'everywhere'];

</script>

<script lang="ts">

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import PinInput from '#lib/components/PinInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { toast } from '#lib/state/toast.svelte.ts';
    import AuthenticatorSeed from './AuthenticatorSeed.svelte';
    import RecoverySheet from './RecoverySheet.svelte';
    import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
    import { message } from '../errors.ts';
    import {
        account, beginAuthenticator, changePassword, confirmAuthenticator, newRecoveryCodes, newRecoveryKey, signOutOthers
    } from './account.svelte.ts';

    interface Props {
        /** The change asked for; null while closed. */
        change:  Change | null;
        /** What's done once the password and code are given, for the caller's changes (`CALLERS`). */
        confirm?: (password: string, code: string) => Promise<void>;
        onclose: () => void;
    }

    let { change, confirm, onclose }: Props = $props();

    const TITLES: Record<Change, () => string> = {
        password: () => t('Change Password'),
        authenticator: () => t('New Authenticator'),
        codes: () => t('New Recovery Codes'),
        key: () => t('New Recovery Key'),
        token: () => t('Make Token'),
        limits: () => t('Raise Limits'),
        others: () => t('Sign Out Other Browsers'),
        session: () => t('Sign Out Browser'),
        revoke: () => t('Revoke Token'),
        everywhere: () => t('Sign Out Everywhere')
    };

    const LEADS: Record<Change, () => string> = {
        password: () => t('The new password signs in and unlocks the secrets from now on. Every other browser is signed out.'),
        authenticator: () => t("Confirm it's you, then add the new authenticator to your app. The old one works until the new one is confirmed, and new recovery codes replace the old."),
        codes: () => t('Ten new recovery codes replace those left, which stop working.'),
        key: () => t('A new recovery key replaces the old one, and the secrets are sealed again with a new key, so the old one opens nothing.'),
        token: () => t("A token reaches JIG until it's revoked, whoever has it, so making one asks for the password and a code."),
        limits: () => t('Higher limits let runs and agents send out more, faster, so raising them asks for the password and a code. The change is written to the security log.'),
        others: () => t("Every browser signed in to JIG but this one is signed out, and each must sign in again with the password and a code. API tokens keep working unless they're revoked too."),
        session: () => t('That browser is signed out, and must sign in again with the password and a code. Signing out another browser asks for them too, so a browser left signed in can’t sign you out.'),
        revoke: () => t('Whatever uses the token is refused from now on. Revoking one asks for the password and a code, so a browser left signed in can’t stop your scripts.'),
        everywhere: () => t('Every browser is signed out, this one too, and every API token is revoked. Revoking them asks for the password and a code.')
    };

    type Step = 'confirm' | 'seed' | 'done';
    let step = $state<Step>('confirm');
    let password = $state('');
    let code = $state('');
    let recovery = $state(false);
    let new_password = $state('');
    let again = $state('');
    let revoke_tokens = $state(false);
    let seed = $state<{ link: string; key: string } | null>(null);
    let shown = $state<{ codes: string[]; key: string | null } | null>(null);
    let kept = $state(false);
    let error = $state('');
    let busy = $state(false);
    // A new PinInput for each try, so its cells start empty.
    let tries = $state(0);
    let form: HTMLFormElement | undefined = $state();

    // Each opening starts afresh.
    $effect(() => {
        if (!change) return;
        step = 'confirm';
        password = code = new_password = again = error = '';
        recovery = kept = revoke_tokens = false;
        seed = shown = null;
    });

    $effect(() => {
        void step;
        void tries;
        if (change) tick().then(() => form?.querySelector<HTMLInputElement>('input')?.focus());
    });

    const code_ready = $derived(recovery ? code.trim().length >= 10 : code.length === 6);
    const ready = $derived(
        step === 'seed'
            ? code.length === 6
            : !!password && code_ready && (change !== 'password' || (new_password.length >= 8 && new_password === again))
    );

    async function submit(e?: SubmitEvent): Promise<void> {
        e?.preventDefault();
        if (!change || busy || !ready) return;
        busy = true;
        error = '';
        try {
            if (step === 'seed') {
                shown = { codes: (await confirmAuthenticator(code)).recovery_codes, key: null };
                step = 'done';
            } else if (change === 'password') {
                await changePassword(password, code, new_password, revoke_tokens);
                toast.success(revoke_tokens
                    ? rpt('Changed the password: every other browser signs in again, and the API tokens are revoked')
                    : rpt('Changed the password: every other browser signs in again'));
                onclose();
            } else if (change === 'others') {
                await signOutOthers(password, code, revoke_tokens);
                toast.success(revoke_tokens ? rpt('Signed out every other browser, and revoked the API tokens') : rpt('Signed out every other browser'));
                onclose();
            } else if (CALLERS.includes(change)) {
                await confirm?.(password, code);
                onclose();
            } else if (change === 'authenticator') {
                seed = await beginAuthenticator(password, code);
                step = 'seed';
            } else if (change === 'codes') {
                shown = { codes: (await newRecoveryCodes(password, code)).recovery_codes, key: null };
                step = 'done';
            } else {
                shown = { codes: [], key: (await newRecoveryKey(password, code)).recovery_key };
                step = 'done';
            }
        } catch (err) {
            error = message(err);
            if (step === 'confirm') password = '';
        } finally {
            code = '';
            tries++;
            busy = false;
        }
    }

</script>

<Modal open={!!change} title={change ? TITLES[change]() : ''} size="md" closable={!busy && (step !== 'done' || kept)} {onclose}>
    {#if change}
        <form class="ac" bind:this={form} onsubmit={submit}>
            {#if error}
                <Callout variant="error" description={error} />
            {/if}

            {#if step === 'confirm'}
                <div class="ac-text">{LEADS[change]()}</div>
                <PasswordInput label={t('Password')} bind:value={password} placeholder="" autocomplete="current-password" />
                {#if recovery}
                    <TextField label={t('Recovery code')} bind:value={code} autocomplete="off" />
                {:else}
                    {#key tries}
                        <div class="ac-pin">
                            <PinInput bind:value={code} label={t('Code from the authenticator')} disabled={busy} oncomplete={() => submit()} />
                        </div>
                    {/key}
                {/if}
                <div class="ac-pin">
                    <Button size="sm" variant="ghost" onclick={() => { recovery = !recovery; code = ''; }}>
                        {recovery ? t('Use the authenticator') : t('Use a recovery code')}
                    </Button>
                </div>
                {#if change === 'password'}
                    <PasswordInput label={t('New password')} bind:value={new_password} placeholder="" autocomplete="new-password" helper={t('At least 8 characters')} />
                    <PasswordInput
                        label={t('New password again')}
                        bind:value={again}
                        placeholder=""
                        autocomplete="new-password"
                        error={again && again !== new_password ? t("The passwords aren't the same") : undefined}
                    />
                    <Checkbox bind:checked={revoke_tokens} label={t('Revoke the API tokens too')} />
                {:else if change === 'others'}
                    <Checkbox bind:checked={revoke_tokens} label={t('Revoke the API tokens too')} />
                {/if}
                <div class="ac-actions">
                    <Button variant="ghost" onclick={onclose} disabled={busy}>{t('Cancel')}</Button>
                    <Button type="submit" loading={busy} disabled={!ready}>{change === 'authenticator' ? t('Next') : TITLES[change]()}</Button>
                </div>

            {:else if step === 'seed' && seed}
                <div class="ac-text">{t('Scan the code with your authenticator app, or type the key into it. Then enter the six-digit code it shows.')}</div>
                <AuthenticatorSeed {seed} />
                {#key tries}
                    <div class="ac-pin">
                        <PinInput bind:value={code} label={t('Code from the app')} disabled={busy} oncomplete={() => submit()} />
                    </div>
                {/key}
                <div class="ac-actions">
                    <Button variant="ghost" onclick={onclose} disabled={busy}>{t('Cancel')}</Button>
                    <Button type="submit" loading={busy} disabled={!ready}>{t('Confirm')}</Button>
                </div>

            {:else if step === 'done' && shown}
                <RecoverySheet username={account.username ?? ''} codes={shown.codes} recovery_key={shown.key} />
                {#if shown.key && account.key_file}
                    <Callout
                        variant="warning"
                        description={t("{variable}'s file still holds the old key, which no longer opens the secrets: put this one in it, or they stay locked after the next start until you sign in.", { variable: 'JIG_KEY_FILE' })}
                    />
                {/if}
                <Checkbox bind:checked={kept} label={shown.codes.length ? t("I've saved them somewhere safe") : t("I've saved it somewhere safe")} />
                <div class="ac-actions">
                    <span></span>
                    <Button disabled={!kept} onclick={onclose}>{t('Done')}</Button>

                </div>
            {/if}
        </form>
    {/if}
</Modal>

<style>

    .ac {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .ac-text {
        color:       var(--colour-text-secondary);
        line-height: 1.5;
    }

    .ac-pin {
        display:         flex;
        justify-content: center;
    }

    .ac-actions {
        display:         flex;
        justify-content: space-between;
    }

</style>
