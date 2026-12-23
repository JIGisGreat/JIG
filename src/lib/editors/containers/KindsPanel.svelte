<!-- The Containers editor's kinds (T, docs/editors/containers/editor.md), as the Database
     editor's tables are listed: Containers, Images, Networks and Volumes, each with its icon and
     how many there are once it's been listed, the one shown marked. Choosing one shows it in the
     body, as View and the keys 1 to 4 do. Above them, the host's details: which engine answers,
     on which socket. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import StatusLine from '#lib/components/StatusLine.svelte';
    import { KIND_ICONS, kindLabel, sourceLabel } from './container-words.ts';
    import { KINDS, containers, type Kind } from './containers.svelte.ts';
    import type { ContainersView } from './containers-view.svelte.ts';

    interface Props {
        cv: ContainersView;
    }

    let { cv }: Props = $props();

    const status = $derived(containers.status);
    const engineName = $derived(status?.kind === 'podman' ? t('Podman {version}', { version: status.version ?? '' }) : t('Docker {version}', { version: status?.version ?? '' }));

    function keydown(e: KeyboardEvent, k: Kind) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            cv.setKind(k);
        }
    }

</script>

<div class="kp">
{#if status?.available}
    <div class="kp-host">
        <StatusLine compact title={engineName} status="success" said={t('Reached')}
            details={[{ text: status.socket ?? '', mono: true, tooltip: sourceLabel(status.source ?? '') }, { text: t('API {version}', { version: status.api_version ?? '' }), tooltip: tip('The Engine API version it speaks') }]} />
    </div>
{:else if status}
    <div class="kp-host"><StatusLine compact title={t('Not reached')} status="warning" said={t('Not reached')} /></div>
{/if}
<div class="kp-list" role="listbox" aria-label={t('Kinds')}>
    {#each KINDS as k, i (k)}
        {@const list = cv.lists[k]}
        <div class="kp-row" class:is-selected={cv.space.kind === k} role="option" aria-selected={cv.space.kind === k} tabindex="0"
            data-tooltip={tip('{kind} ({key})', { kind: kindLabel(k), key: String(i + 1) })}
            onclick={() => cv.setKind(k)} onkeydown={(e) => keydown(e, k)}>
            <Icon icon={KIND_ICONS[k]} size="0.9rem" colour="currentColor" />
            <div class="kp-name">{kindLabel(k)}</div>
            {#if list.loaded && cv.available}<div class="kp-count">{(list.counts.all ?? list.total).toLocaleString(locale())}</div>{/if}
        </div>
    {/each}
</div>
</div>

<style>

    .kp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .kp-host { min-width: 0; }

    .kp-list {
        display:        flex;
        flex-direction: column;
        gap:            1px;
    }

    .kp-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    var(--control-compact-height);
        padding:       0 var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-secondary);
        cursor:        pointer;
        outline:       none;
    }

    .kp-row:hover { background: var(--colour-state-hover); }
    .kp-row:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .kp-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .kp-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .kp-count {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

</style>
