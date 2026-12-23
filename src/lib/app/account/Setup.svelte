<!-- Setup (docs/architecture/sign-in/account.md#setup), on one page in steps: the setup code from
     the engine's log, the username and password, the authenticator (its QR code, its key as text
     and a code from the app to confirm it), then the recovery codes and key to save, shown once.
     -->
<script lang="ts">

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import PinInput from '#lib/components/PinInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { ApiError, message } from '../errors.ts';
    import AccountCard from './AccountCard.svelte';
    import AuthenticatorSeed from './AuthenticatorSeed.svelte';
    import RecoverySheet from './RecoverySheet.svelte';
    import { account, beginSetup, checkSetupCode, finishSetup, setupDone } from './account.svelte.ts';

    type Step = 'code' | 'account' | 'authenticator' | 'saved';
    let step = $state<Step>('code');
    let setup_code = $state('');
    let username = $state('');
    let password = $state('');
    let again = $state('');
    let seed = $state<{ link: string; key: string } | null>(null);
    let code = $state('');
    let saved = $state<{ recovery_codes: string[]; recovery_key: string | null } | null>(null);
    let kept = $state(false);
    let error = $state('');
    let busy = $state(false);
    // A new PinInput for each try, so its cells start empty.
    let tries = $state(0);
    let form: HTMLFormElement | undefined = $state();

    const titles: Record<Step, () => string> = {
        // After `jig reset-password --authenticator` only the authenticator is new.
        code: () => (account.authenticator_removed ? t('Set up a new authenticator') : t('Set up JIG')),
        account: () => t('Choose a username and password'),
        authenticator: () => t('Add JIG to your authenticator app'),
        saved: () => t('Save your recovery codes')
    };

    const mismatch = $derived(again !== '' && again !== password);

    $effect(() => {
        void step;
        void tries;
        tick().then(() => form?.querySelector<HTMLInputElement>('input')?.focus());
    });

    function go(to: Step): void {
        step = to;
        error = '';
        code = '';
        tries++;
    }

    async function attempt(run: () => Promise<void>): Promise<void> {
        if (busy) return;
        busy = true;
        error = '';
        try {
            await run();
        } catch (err) {
            error = message(err);
            code = '';
            if (step === 'code') setup_code = '';
            tries++;
            // A setup code replaced after too many wrong tries, or by a restart: asked again.
            if (err instanceof ApiError && err.code === 'wrong_setup_code' && step !== 'code') {
                const why = error;
                setup_code = '';
                go('code');
                error = why;
            }
        } finally {
            busy = false;
        }
    }

    function submit(e?: SubmitEvent): void {
        e?.preventDefault();
        if (step === 'code') {
            if (!setup_code.trim()) return;
            attempt(async () => {
                await checkSetupCode(setup_code);
                go('account');
            });
        } else if (step === 'account') {
            if (!username.trim() || !password || password !== again) return;
            attempt(async () => {
                seed = await beginSetup(setup_code, username, password);
                go('authenticator');
            });
        } else if (step === 'authenticator') {
            if (code.length < 6) return;
            attempt(async () => {
                saved = await finishSetup(setup_code, code);
                password = again = '';
                go('saved');
            });
        } else if (kept) {
            attempt(setupDone);
        }
    }

</script>

<AccountCard title={titles[step]()} wide={step === 'saved'}>
    <form class="su" bind:this={form} onsubmit={submit}>
        {#if error}
            <Callout variant="error" description={error} />
        {/if}
        {#if account.plain_http}
            <Callout variant="warning" description={t('This connection isn’t encrypted: the password and code you type cross the network readable. Reach JIG over HTTPS instead.')} />
        {/if}

        {#if step === 'code'}
            <div class="su-text">{@render coded(t.parts("JIG wrote a setup code of ten letters and digits to its log, so only someone who can read this machine's log can set it up. Use the last one written: it's in the console JIG was started from, in {file} in its logs folder, or in {command}.", { file: 'jig.log', command: 'docker compose logs jig' }))}</div>
            <TextField label={t('Setup code')} bind:value={setup_code} autocomplete="off" placeholder={t('XXXXX-XXXXX')} large disabled={busy} />
            <Button type="submit" width="full" loading={busy} disabled={!setup_code.trim()}>{t('Next')}</Button>

        {:else if step === 'account'}
            <div class="su-text">{@render coded(t.parts("You'll sign in with these and a code from an authenticator app. The password also unlocks the secrets JIG keeps, such as API keys, after each start. If the authenticator was removed with {command}, enter the account's own.", { command: 'jig reset-password --authenticator' }))}</div>
            <TextField label={t('Username')} bind:value={username} autocomplete="username" name="username" />
            <PasswordInput label={t('Password')} bind:value={password} placeholder="" autocomplete="new-password" helper={t('At least 8 characters')} name="new-password" />
            <PasswordInput label={t('Password again')} bind:value={again} placeholder="" autocomplete="new-password" error={mismatch ? t("The passwords aren't the same") : undefined} />
            <div class="su-actions">
                <Button variant="ghost" onclick={() => go('code')} disabled={busy}>{t('Back')}</Button>
                <Button type="submit" loading={busy} disabled={!username.trim() || password.length < 8 || password !== again}>{t('Next')}</Button>
            </div>

        {:else if step === 'authenticator' && seed}
            <div class="su-text">{t('Scan the code with an authenticator app (such as Aegis, 2FAS, Google Authenticator or 1Password), or type the key into it. Then enter the six-digit code it shows.')}</div>
            <AuthenticatorSeed {seed} />
            {#key tries}
                <div class="su-pin">
                    <PinInput bind:value={code} label={t('Code from the app')} disabled={busy} oncomplete={() => submit()} />
                </div>
            {/key}
            <div class="su-actions">
                <Button variant="ghost" onclick={() => go('account')} disabled={busy}>{t('Back')}</Button>
                <Button type="submit" loading={busy} disabled={code.length < 6}>{t('Next')}</Button>
            </div>

        {:else if step === 'saved' && saved}
            <RecoverySheet {username} codes={saved.recovery_codes} recovery_key={saved.recovery_key} />
            <Checkbox bind:checked={kept} label={t("I've saved them somewhere safe")} />
            <Button type="submit" width="full" loading={busy} disabled={!kept}>{t('Open JIG')}</Button>
        {/if}
    </form>
</AccountCard>

<!-- A sentence with its values in code: a file, a command. -->
{#snippet coded(parts: ReturnType<typeof t.parts>)}{#each parts as part, i (i)}{#if typeof part === 'string'}{part}{:else}<code>{part.value}</code>{/if}{/each}{/snippet}


<style>

    .su {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .su-text {
        color:       var(--colour-text-secondary);
        line-height: 1.5;
    }

    .su-pin {
        display:         flex;
        justify-content: center;
    }

    .su-actions {
        display:         flex;
        justify-content: space-between;
    }

</style>
