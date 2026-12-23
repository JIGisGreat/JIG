<!-- One run's output in the Run tab (docs/editors/containers/logs-and-console.md#the-run-tab), as
     Info draws a container's (`../info/ContainerLog.svelte`): its lines in the colours it wrote
     them in, stderr's marked quietly with the muted `err`, in a box of its own that follows its end
     while it's scrolled there. Only the lines in view are drawn (`VirtualList`). -->
<script lang="ts">

    import VirtualList from '#lib/components/VirtualList.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { FollowEnd } from '../info/follow-end.svelte.ts';
    import type { ContainerRun } from './container-runs.svelte.ts';

    interface Props {
        run: ContainerRun;
    }

    let { run }: Props = $props();

    const rows = $derived(run.drawn());

    const end = new FollowEnd();
    $effect(() => {
        void rows.length;
        void rows.at(-1);
        end.changed();
    });
    $effect(() => end.observe());

</script>

{#if rows.length}
    <div class="ro nowheel" bind:this={end.list} onscroll={end.scrolled} role="log" aria-label={t('Output')}>
        <div bind:this={end.drawn}>
            <VirtualList items={rows} key={(l) => l.key} estimate={16}>
                {#snippet children(line)}
                    <div class="ro-row">
                        <div class="ro-stream">
                            {#if line.stream === 'stderr'}
                                <div class="ro-err" role="img" aria-label={t('stderr')} data-tooltip={t('Written to standard error')}>{t('err', null, 'stderr')}</div>
                            {/if}
                        </div>
                        <div class="ro-text" translate="no">{#if line.spans}{#each line.spans as s, i (i)}<span class="ro-run" class:is-bold={s.bold} class:is-dim={s.dim} class:is-italic={s.italic} class:is-underline={s.underline} style:color={s.colour}>{s.text}</span>{/each}{:else}{line.text}{/if}</div>
                    </div>
                {/snippet}
            </VirtualList>
        </div>
    </div>
{:else if run.step !== 'running'}
    <div class="ro-none">{t('It wrote nothing.')}</div>
{/if}

<style>

    /* No scroll anchoring, as Info's: the spacers change as rows are measured. */
    .ro {
        max-height:      16rem;
        overflow-y:      auto;
        overflow-anchor: none;
        padding:         var(--space-3xs) 0;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-sm);
        background:      var(--colour-bg-base);
        font-size:       var(--font-size-xs);
        line-height:     var(--font-leading-tight);
        width:           100%;
    }

    .ro-row {
        display:               grid;
        grid-template-columns: 1.75em 1fr;
        gap:                   var(--space-2xs);
        padding-inline:        0 var(--space-xs);
    }

    /* stderr's mark: a word in the tertiary ink, not the error colour. */
    .ro-err {
        color:       var(--colour-text-tertiary);
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-2xs);
        text-align:  end;
    }

    .ro-text {
        min-width:     0;
        font-family:   var(--font-family-mono);
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
    }

    /* A run of the colours it wrote: bare spans get the base layer's font, so it's inherited. */
    .ro-run {
        font-family: inherit;
        font-size:   inherit;
        line-height: inherit;
    }

    .ro-run.is-bold      { font-weight: var(--font-weight-semibold); }
    .ro-run.is-dim       { opacity: 0.7; }
    .ro-run.is-italic    { font-style: italic; }
    .ro-run.is-underline { text-decoration: underline; }

    .ro-none { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
