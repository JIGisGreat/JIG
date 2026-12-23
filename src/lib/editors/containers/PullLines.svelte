<!-- The images being pulled (docs/editors/containers/managing.md#pulling-an-image), over the
     images: each a line with its step, bytes done of those known and a bar, as a model's download
     shows, and Stop; one that ended stays a moment, saying so, or why it failed. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';
    import Button from '#lib/components/Button.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import { stopPull } from './container-actions.ts';
    import { containers, type Pull } from './containers.svelte.ts';

    const pulls = $derived(Object.values(containers.pulls));

    const going = (p: Pull) => p.step === 'download' || p.step === 'extract';

    function said(p: Pull): string {
        if (p.step === 'done') return t('Pulled');
        if (p.step === 'stopped') return t('Stopped');
        if (p.step === 'failed') return p.error ?? t('Failed');
        const step = p.step === 'extract' ? t('Extracting') : t('Downloading');
        return p.total ? t('{step}: {done} of {total}', { step, done: bytes(p.done), total: bytes(p.total) }) : step;
    }

    const status = (p: Pull) => (going(p) ? 'busy' : p.step === 'done' ? 'success' : p.step === 'failed' ? 'error' : 'none');

</script>

{#if pulls.length}
    <div class="pl" role="region" aria-label={t('Pulls')}>
        {#each pulls as p (p.image)}
            <StatusLine compact title={p.image} status={status(p)} said={said(p)} details={[{ text: said(p) }]}>
                {#snippet actions()}
                    {#if going(p)}
                        <Button size="xs" variant="ghost" icon="lucide:square" tooltip={tip('Stop pulling: the layers it has are kept')} onclick={() => void stopPull(p.image)}>{t('Stop')}</Button>
                    {/if}
                {/snippet}
                {#if going(p)}
                    <ProgressBar value={p.total ? (p.done / p.total) * 100 : 0} indeterminate={!p.total} thickness="0.25rem" aria_label={t('Pulling {image}', { image: p.image })} />
                {/if}
            </StatusLine>
        {/each}
    </div>
{/if}

<style>

    .pl {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-xs) 0;
    }

</style>
