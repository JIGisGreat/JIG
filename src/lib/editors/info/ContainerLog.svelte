<!-- A container's output in Info (docs/editors/info.md#a-containers-output): its lines, newest at
     the bottom, followed as the log is, narrowed by the area's streams filter and search, in the
     colours it wrote them in, stderr's marked quietly (many programs log everything there, so it
     isn't drawn as errors); and what's become of it (stopped, removed, out of reach) said in
     place. -->
<script lang="ts">

    import VirtualList from '#lib/components/VirtualList.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { matches } from '#lib/utils/search.ts';
    import { clockTime } from './clock.ts';
    import type { ContainerOutput } from './container-log.svelte.ts';
    import { FollowEnd } from './follow-end.svelte.ts';
    import { infoSpace } from './sources.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:   AreaLeaf;
        output: ContainerOutput;
    }

    let { area, output }: Props = $props();

    // The area never changes: Area.svelte remakes its editor per area.
    // svelte-ignore state_referenced_locally
    const space = infoSpace(area);

    const rows = $derived(
        output.lines.filter((l) => (space.stream === 'all' || l.stream === space.stream) && (!space.query || matches(space.query, l.text)))
    );

    const name = $derived(output.name || space.source_name);

    const said = $derived.by(() => {
        switch (output.state) {
            case 'reading': return t('Reading {name}’s output…', { name });
            case 'stopped': return t('{name} has stopped. Its output is followed again when it starts.', { name });
            case 'gone':    return t('{name} was removed. What it wrote until then is kept here.', { name });
            case 'lost':    return t('Docker or Podman can’t be reached. Trying again…');
            case 'unavailable': return output.error ?? t('{name}’s output can’t be read.', { name });
            default:        return null;
        }
    });

    const end = new FollowEnd();
    $effect(() => {
        void rows.length;
        void rows.at(-1);
        end.changed();
    });
    $effect(() => end.observe());

</script>

<div class="cl nowheel" bind:this={end.list} onscroll={end.scrolled} role="log" aria-live="polite" aria-label={t('{name}’s output', { name })}>
    {#if output.truncated && rows.length}
        <div class="cl-note">{t('Only the last 512 KB or so is kept: older lines were let go.')}</div>
    {/if}
    {#if rows.length}
    <div bind:this={end.drawn}>
    <VirtualList items={rows} key={(l) => l.key} estimate={20}>
        {#snippet children(line)}
        <div class="cl-row">
            <div class="cl-time">{clockTime(line.time)}</div>
            <div class="cl-stream">
                {#if line.stream === 'stderr'}
                    <div class="cl-err" role="img" aria-label={t('stderr')} data-tooltip={t('Written to standard error')}>{t('err', null, 'stderr')}</div>
                {/if}
            </div>
            <!-- On one line: the text keeps its spaces (pre-wrap). -->
            <div class="cl-text" translate="no">{#if line.spans}{#each line.spans as s, i (i)}<span class="cl-run" class:is-bold={s.bold} class:is-dim={s.dim} class:is-italic={s.italic} class:is-underline={s.underline} style:color={s.colour}>{s.text}</span>{/each}{:else}{line.text}{/if}</div>
        </div>
        {/snippet}
    </VirtualList>
    </div>
    {:else if output.lines.length}
        <div class="cl-empty">{t('Nothing matches.')}</div>
    {:else if output.state === 'running'}
        <div class="cl-empty">{t('{name} hasn’t written anything yet.', { name })}</div>
    {/if}
    {#if said}
        <div class="cl-state cl-state--{output.state}" role="status">{said}</div>
    {/if}
</div>

<style>

    /* No scroll anchoring, as the log's: the spacers change as rows are measured. */
    .cl {
        flex:            1;
        min-height:      0;
        overflow-y:      auto;
        overflow-anchor: none;
        padding:         var(--space-2xs) 0;
        font-size:       var(--font-size-xs);
        line-height:     var(--font-leading-tight);
    }

    .cl-row {
        display:               grid;
        grid-template-columns: auto 1.75em 1fr;
        gap:                   var(--space-xs);
        padding:               0 var(--space-sm);
    }

    .cl-row:hover { background: var(--colour-state-hover); }

    .cl-time {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    /* stderr's mark: a word in the time's ink, not the error colour. */
    .cl-err {
        color:       var(--colour-text-tertiary);
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-2xs);
    }

    .cl-text {
        min-width:     0;
        font-family:   var(--font-family-mono);
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
    }

    /* A run of the colours it wrote: bare spans get the base layer's font, so it's inherited. */
    .cl-run {
        font-family: inherit;
        font-size:   inherit;
        line-height: inherit;
    }

    .cl-run.is-bold      { font-weight: var(--font-weight-semibold); }
    .cl-run.is-dim       { opacity: 0.7; }
    .cl-run.is-italic    { font-style: italic; }
    .cl-run.is-underline { text-decoration: underline; }

    .cl-note,
    .cl-empty,
    .cl-state {
        padding: var(--space-2xs) var(--space-sm);
        color:   var(--colour-text-secondary);
    }

    .cl-state--gone,
    .cl-state--unavailable { color: var(--colour-feedback-warning-text); }

</style>
