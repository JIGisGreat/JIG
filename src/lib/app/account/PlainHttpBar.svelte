<!-- The bar over the window while it's reached from another machine over plain HTTP
     (docs/architecture/safeguards/automated-attacks.md#https): what's typed and shown crosses the
     network readable. Later hides it until the page loads again. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { account } from './account.svelte.ts';

</script>

<div class="hb win-chrome win-bar" role="region" aria-label={t('Not encrypted')}>
    <Icon icon="lucide:shield-alert" size="1em" colour="var(--colour-feedback-warning)" />
    <div class="hb-text">{t('This connection isn’t encrypted: what you type and what JIG shows cross the network readable. Reach JIG over HTTPS, through a reverse proxy.')}</div>
    <div class="hb-gap"></div>
    <Button compact variant="ghost" tooltip={tip('Hide this until the page loads again')} onclick={() => (account.http_later = true)}>{t('Later')}</Button>
</div>

<style>

    .hb-gap { flex: 1; }

</style>
