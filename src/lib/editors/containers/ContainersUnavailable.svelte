<!-- Why the Containers editor can't list anything (docs/editors/containers/access.md#access,
     #finding-the-socket), in place of its list: turned off by the loopback rule or JIG_CONTAINERS,
     on Windows, no socket found (each place tried, and what was there), one JIG may not open, or an
     engine that doesn't answer; then how to give one, with the docs a click away. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { engineText } from '#lib/app/errors.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { showDoc } from '../docs/docs.svelte.ts';
    import { foundLabel, sourceLabel } from './container-words.ts';
    import type { ContainerStatus } from './containers.svelte.ts';

    interface Props {
        status:  ContainerStatus;
        onretry: () => void;
    }

    let { status, onretry }: Props = $props();

    const why = $derived(status.why ? engineText(status.why, status.why_said, t.engine) : '');
    const missing = $derived(status.enabled && status.tried.length > 0 && !status.tried.some((p) => p.found === 'ok' || p.found === 'denied'));
    const denied = $derived(status.tried.some((p) => p.found === 'denied'));

</script>

<div class="cu" role="region" aria-label={t('Containers can’t be reached')}>
    <Icon icon="lucide:container" size="2.5rem" colour="var(--colour-text-tertiary)" />
    <div class="cu-title">{status.enabled ? t('JIG can’t reach Docker or Podman') : t('Containers are off')}</div>
    {#if why}<div class="cu-why" translate="no">{why}</div>{/if}

    {#if status.tried.length}
        <div class="cu-tried" role="table" aria-label={t('Where JIG looked')}>
            <div class="cu-head" role="row"><div role="columnheader">{t('Where JIG looked')}</div><div role="columnheader">{t('What was there')}</div></div>
            {#each status.tried as p (p.path)}
                <div class="cu-place" role="row">
                    <div role="cell"><code translate="no">{p.path}</code> <span class="cu-muted">{sourceLabel(p.source)}</span></div>
                    <div role="cell" class:is-ok={p.found === 'ok'} class:is-bad={p.found === 'denied' || p.found === 'unsupported'}>{foundLabel(p.found)}</div>
                </div>
            {/each}
        </div>
    {/if}

    <div class="cu-how">
        {#if !status.enabled}
            {t('The Docker socket is root on the host, so JIG reaches it only while it listens on this machine alone, or when the engine is started with JIG_CONTAINERS=1.')}
        {:else if denied}
            {t('Add the user JIG runs as to the socket’s group (docker), or use rootless Podman, whose socket is the user’s own.')}
        {:else if missing}
            {t('Start Docker or Podman, or give JIG a socket: set DOCKER_HOST to unix:// and its path in Preferences › Environment, or in Docker mount /var/run/docker.sock into JIG’s container (compose.yaml has the line) and recreate it with docker compose up -d --force-recreate, as a restart keeps the old one.')}
        {/if}
    </div>

    <div class="cu-buttons">
        <Button variant="outline" icon="lucide:refresh-cw" onclick={onretry}>{t('Try Again')}</Button>
        <Button variant="ghost" icon="lucide:book-open" tooltip={tip('How JIG finds the socket, and why it’s kept to this machine')} onclick={() => void showDoc('docs/editors/containers/access.md#access')}>{t('Read the Docs')}</Button>
    </div>
</div>

<style>

    .cu {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-sm);
        max-width:      40rem;
        margin:         0 auto;
        padding:        var(--space-xl) var(--space-lg);
        text-align:     center;
    }

    .cu-title {
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
    }

    .cu-why,
    .cu-how { color: var(--colour-text-secondary); }

    .cu-tried {
        display:       grid;
        grid-template-columns: minmax(0, 1fr) auto;
        gap:           var(--space-2xs) var(--space-lg);
        width:         100%;
        padding:       var(--space-sm);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        font-size:     var(--font-size-sm);
        text-align:    start;
    }

    .cu-head,
    .cu-place { display: contents; }

    .cu-head > div {
        color:       var(--colour-text-tertiary);
        font-size:   var(--font-size-xs);
    }

    .cu-muted { color: var(--colour-text-tertiary); }
    .is-ok { color: var(--colour-feedback-success); }
    .is-bad { color: var(--colour-feedback-error); }

    code {
        font-family: var(--font-family-mono);
        overflow-wrap: anywhere;
    }

    .cu-buttons {
        display: flex;
        gap:     var(--space-sm);
    }

</style>
