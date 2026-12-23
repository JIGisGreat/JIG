<!-- The sign-in page (docs/architecture/sign-in/signing-in.md#signing-in): the username and
     password, then the authenticator's code in PinInput, or a recovery code instead, all three sent
     together, so a wrong one isn't told apart. -->
<script lang="ts">

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import PinInput from '#lib/components/PinInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { toast } from '#lib/state/toast.svelte.ts';
    import AccountCard from './AccountCard.svelte';
    import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
    import { ApiError, message } from '../errors.ts';
    import { seconds } from '../when.ts';
    import { account, signIn } from './account.svelte.ts';

    let step = $state<'password' | 'code'>('password');
    let recovery = $state(false);
    let username = $state('');
    let password = $state('');
    let code = $state('');
    let error = $state('');
    let busy = $state(false);
    // A new PinInput for each try, so its cells start empty.
    let tries = $state(0);
    let form: HTMLFormElement | undefined = $state();
    // After too many wrong tries the engine refuses for a while without checking (429): what was
    // typed is kept, and Next and Sign In count down until it's over.
    let wait_until = $state(0);
    let now = $state(Date.now());
    const left = $derived(Math.max(0, Math.ceil((wait_until - now) / 1000)));

    $effect(() => {
        if (!wait_until) return;
        const timer = setInterval(() => {
            now = Date.now();
            if (now >= wait_until) {
                wait_until = 0;
                error = '';
            }
        }, 250);
        return () => clearInterval(timer);
    });

    /** The first field of the step shown, focused as it appears. */
    async function focus(): Promise<void> {
        await tick();
        const fields = [...(form?.querySelectorAll<HTMLInputElement>('input') ?? [])];
        (fields.find((f) => !f.value) ?? fields[0])?.focus();
    }

    $effect(() => {
        void step;
        void recovery;
        void tries;
        focus();
    });

    async function submit(e?: SubmitEvent): Promise<void> {
        e?.preventDefault();
        if (busy || left) return;
        if (step === 'password') {
            if (!username.trim() || !password) return;
            step = 'code';
            error = '';
            return;
        }
        if (!code.trim()) return;
        busy = true;
        try {
            const done = await signIn(username, password, code);
            const left = done.recovery_codes_left;
            if (left !== null) {
                toast.warning(left < 3
                    ? rpt(['{n} recovery code left: make new ones in Preferences › Account', '{n} recovery codes left: make new ones in Preferences › Account'], { n: left })
                    : rpt(['{n} recovery code left', '{n} recovery codes left'], { n: left }), 10000);
            }
        } catch (err) {
            error = message(err);
            const after = err instanceof ApiError && err.status === 429 ? Number(err.info.retry_after) : 0;
            if (after > 0) {
                // Refused unchecked: nothing typed was wrong, so it's kept for when the wait ends.
                now = Date.now();
                wait_until = now + after * 1000;
                // The engine's "try again in 3 seconds" would stand still: the button counts down.
                if (err instanceof ApiError && err.code === 'too_many_tries') error = t('Too many wrong tries.');
                return;
            }
            // Any of the three may be wrong, so all are asked again but the name.
            password = '';
            code = '';
            step = 'password';
            tries++;
        } finally {
            busy = false;
        }
    }

    /** What a button says while the wait counts down: seconds under two minutes, else the wait alone. */
    const waiting = (n: number) => (n < 120 ? t('Try again in {time}', { time: seconds(n) }) : t('Wait before trying again'));

    function other_code(): void {
        recovery = !recovery;
        code = '';
        error = '';
    }

    function back(): void {
        step = 'password';
        code = '';
    }

</script>

<AccountCard title={t('Sign in')} lead={step === 'code' ? (recovery ? t('Enter one of your recovery codes.') : t('Enter the code from your authenticator app.')) : undefined}>
    <form class="si" bind:this={form} onsubmit={submit}>
        {#if error}
            <Callout variant="error" description={error} />
        {/if}
        {#if account.plain_http}
            <Callout variant="warning" description={t('This connection isn’t encrypted: the password and code you type cross the network readable. Reach JIG over HTTPS instead.')} />
        {/if}
        {#if step === 'password'}
            <TextField label={t('Username')} bind:value={username} autocomplete="username" name="username" />
            <PasswordInput label={t('Password')} bind:value={password} placeholder="" name="password" />
            <Button type="submit" width="full" disabled={!username.trim() || !password || left > 0}>{left ? waiting(left) : t('Next')}</Button>
        {:else}
            {#if recovery}
                <TextField label={t('Recovery code')} bind:value={code} autocomplete="off" placeholder={t('XXXXX-XXXXX')} />
                <Button type="submit" width="full" loading={busy} disabled={!code.trim() || left > 0}>{left ? waiting(left) : t('Sign In')}</Button>
            {:else}
                {#key tries}
                    <div class="si-pin">
                        <PinInput bind:value={code} label={t('Code')} disabled={busy} oncomplete={() => submit()} />
                    </div>
                {/key}
                <Button type="submit" width="full" loading={busy} disabled={code.length < 6 || left > 0}>{left ? waiting(left) : t('Sign In')}</Button>
            {/if}
            <div class="si-links">
                <Button variant="ghost" size="sm" onclick={back} disabled={busy}>{t('Back')}</Button>
                <Button variant="ghost" size="sm" onclick={other_code} disabled={busy}>
                    {recovery ? t('Use the authenticator') : t('Use a recovery code')}

                </Button>
            </div>
        {/if}
    </form>
</AccountCard>

<style>

    .si {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .si-pin {
        display:         flex;
        justify-content: center;
    }

    .si-links {
        display:         flex;
        justify-content: space-between;
    }

</style>
