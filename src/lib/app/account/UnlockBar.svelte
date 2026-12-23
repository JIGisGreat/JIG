<!-- The bar over the window while the secrets are locked
     (docs/architecture/sign-in/secrets.md#secrets): a browser still signed in from before a restart
     gives the password alone, since its session passed the code already. Later hides it until the
     engine starts again. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PasswordInput from '#lib/components/PasswordInput.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { account, Unlocking } from './account.svelte.ts';

    const form = new Unlocking();

</script>

<form class="ub win-chrome win-bar" role="region" aria-label={t('Secrets locked')} onsubmit={form.submit}>
    <Icon icon="lucide:lock" size="1em" colour="var(--colour-feedback-warning)" />
    <div class="ub-text">{t('Secrets are locked: enter your password to unlock them.')}</div>
    <div class="ub-field">
        <PasswordInput compact aria_label={t('Password')} placeholder={t('Password')} bind:value={form.password} error={form.error || undefined} disabled={form.busy} />
    </div>
    <Button compact type="submit" loading={form.busy} disabled={!form.password}>{t('Unlock')}</Button>
    {#if form.error}<div class="ub-error" role="alert">{form.error}</div>{/if}
    <div class="ub-gap"></div>
    <Button compact variant="ghost" tooltip={tip('Hide this until JIG starts again; runs that need a secret fail until then')} onclick={() => (account.later = true)}>{t('Later')}</Button>

</form>

<style>

    .ub-field { width: 14rem; }

    .ub-error { color: var(--colour-feedback-error); }

    .ub-gap { flex: 1; }

</style>
