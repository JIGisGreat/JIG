<!-- The first-start notice (docs/architecture/safeguards/image-safety-check.md#the-notice): what
     JIG is for, shown the first time the editor opens, before setup or sign-in, until I Understand
     is pressed, which the engine keeps. A notice, not a condition: nothing is agreed to. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import AccountCard from './AccountCard.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { message } from '../errors.ts';
    import { understandNotice } from './account.svelte.ts';

    let busy = $state(false);
    let error = $state('');

    async function understood(): Promise<void> {
        busy = true;
        error = '';
        try {
            await understandNotice();
        } catch (err) {
            error = message(err);
        } finally {
            busy = false;
        }
    }

</script>

<AccountCard title={t('Before you start')} wide>
    <div class="fs">
        <div class="fs-text">{t('JIG is a workbench for your own work: building workflows, running them, and handing jobs to agents. It runs on your machine, under your control. JIG sends nothing anywhere on its own. It reaches the internet only for what you ask of it, such as an account you connect, a model you download or a workflow you run.')}</div>
        <div class="fs-text">{t('We made it to be useful, and we ask that you use it in that spirit:')}</div>
        <ul class="fs-list">
            <li class="fs-item">{t('Use it within the law where you live.')}</li>
            <li class="fs-item">{t("Don't use it to harm, harass, deceive or impersonate people.")}</li>
            <li class="fs-item">{t("Don't use it to attack other people's computers or services, or to send them mail or requests they didn't ask for.")}</li>
        </ul>
        <div class="fs-text">{t('What you make with JIG, and what you have your agents do, is yours and your responsibility.')}</div>
        {#if error}
            <Callout variant="error" description={error} />
        {/if}
        <Button width="full" loading={busy} onclick={understood}>{t('I Understand')}</Button>
    </div>
</AccountCard>

<style>

    .fs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .fs-text {
        line-height: 1.5;
    }

    /* The base layer's list styles (`base/lists.css`) undone: the bullets are drawn here. */
    .fs-list {
        display:              flex;
        flex-direction:       column;
        gap:                  var(--space-xs);
        margin:               0;
        padding-inline-start: var(--space-lg);
        list-style:           none;
        font-family:          inherit;
        font-size:            inherit;
        color:                inherit;
    }

    .fs-item {
        position:             relative;
        margin:               0;
        padding:              0;
        font-family:          inherit;
        font-size:            inherit;
        color:                inherit;
        line-height:          1.5;
    }

    .fs-item::before {
        content:            '•';
        position:           absolute;
        inset-inline-start: calc(-1 * var(--space-md));
        color:              var(--colour-text-secondary);
    }

</style>
