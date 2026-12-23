<!-- A package that's a version of one imported before, in the Import dialog
     (docs/library/sharing/versions.md#updating): a newer one offers Update or Import Separately,
     saying what Update replaces unasked; the same or an older one says so; one signed by another
     key than the version imported is warned of as Known Hosts warns of a host's changed key, and
     can't update. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Badge from '#lib/components/Badge.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import { engineText } from './errors.ts';
    import type { UpdateOffer } from './sharing.svelte.ts';

    interface Props {
        update: UpdateOffer;
        /** Update what the earlier import brought, or import it as a file of its own. */
        mode:   'update' | 'import';
    }

    let { update, mode = $bindable() }: Props = $props();

    const COMPARED = {
        newer: { label: () => t('Newer'), colour: 'info' },
        same:  { label: () => t('Same version'), colour: 'neutral' },
        older: { label: () => t('Older'), colour: 'warning' }
    } as const;

    const why = $derived(update.why ? engineText(update.why, update.why_said) : '');
    const replaces = $derived(update.replaces?.length ?? 0);

</script>

{#if update.signer === 'changed'}
    <Callout variant="warning" title={t('“{name}” is signed by another key', { name: update.name })} description={t('{why}. It can’t update what the version imported brought.', { why })} />
{:else}
    <StatusLine
        compact
        title={update.allowed ? t('A newer version of “{name}”', { name: update.name }) : t('“{name}” was imported before', { name: update.name })}
        status={update.allowed ? 'success' : 'none'}
        icon="lucide:refresh-cw"
        said={t('An update')}
        details={[t('{version} imported', { version: update.installed }), t('{version} in this file', { version: update.version })]}
    >
        {#snippet badges()}
            <Badge text={COMPARED[update.compared].label()} colour={COMPARED[update.compared].colour} />
        {/snippet}
        <div class="iu">
            {#if update.allowed}
                <SegmentedControl
                    compact
                    options={[
                        { value: 'update', label: t('Update') },
                        { value: 'import', label: t('Import Separately') }
                    ]}
                    bind:value={mode}
                />
                <div class="iu-muted">
                    {#if mode === 'import'}
                        {t('Imported as a file of its own: what the earlier import brought is a clash like anything else here.')}
                    {:else if update.signer === 'added'}
                        {t(['Replaces {n} thing the earlier import brought that you haven’t changed; that import was unsigned, and this one is signed, so later versions must be signed by the same key. The choice below decides the rest.', 'Replaces {n} things the earlier import brought that you haven’t changed; that import was unsigned, and this one is signed, so later versions must be signed by the same key. The choice below decides the rest.'], { n: replaces })}
                    {:else}
                        {t(['Replaces {n} thing the earlier import brought that you haven’t changed; the choice below decides the rest.', 'Replaces {n} things the earlier import brought that you haven’t changed; the choice below decides the rest.'], { n: replaces })}
                    {/if}
                </div>
            {:else}
                <div class="iu-muted">{t('It can’t update it: {why}. Import imports it as any file.', { why })}</div>
            {/if}
        </div>
    </StatusLine>
{/if}

<style>

    .iu {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .iu-muted {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-sm);
    }

</style>
