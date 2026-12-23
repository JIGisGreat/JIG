<!-- The window's System Notifications (docs/editors/window/status-bar.md#system-notifications):
     opened from the middle of the status bar, a pop-up from the bottom with what's waiting for the
     user (agents' questions, answered here), the run in progress in more detail, the run queue, and
     the toasts shown lately, repeats folded into one row as Info folds them. Esc or a click outside
     closes it. -->
<script lang="ts">

    import { fly } from 'svelte/transition';
    import { cubicOut } from 'svelte/easing';
    import Badge from '#lib/components/Badge.svelte';
    import { nodeLabel } from '#lib/graph/registry.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import ApprovalCard from '#lib/editors/chat/ApprovalCard.svelte';
    import { approvals, goToApproval } from '#lib/editors/chat/chats.svelte.ts';
    import { clearToastHistory, toastHistory, type ToastType } from '#lib/state/toast.svelte.ts';
    import { foldRepeats } from '#lib/utils/fold_repeats.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { cancelQueued, engine, sourceText } from './engine.svelte.ts';
    import { closeNotifications, notifications } from './notifications.svelte.ts';
    import QueueList from './QueueList.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { seconds, timeOfDay } from './when.ts';

    const running = $derived(engine.queue.filter((r) => r.status === 'running'));
    /** Toasts one after another that say the same, folded into one row: the latest, and each
        time, newest first (docs/editors/window/status-bar.md#system-notifications, as
        docs/editors/info.md#repeats). */
    const recent = $derived.by(() => {
        const out = foldRepeats(toastHistory, (a, b) => a.type === b.type && a.message === b.message,
            (n) => n.id, (n) => n.time);
        for (const r of out) r.times.reverse();
        return out.reverse();
    });

    // Rows opened to each time. A glance: not kept.
    let expanded = $state<Record<string, boolean>>({});

    // Elapsed times tick while it's open and something runs.
    let now = $state(Date.now());
    $effect(() => {
        if (!notifications.open || !running.length) return;
        now = Date.now();
        const tick = setInterval(() => (now = Date.now()), 500);
        return () => clearInterval(tick);
    });

    const ICONS: Record<ToastType, string> = {
        success: 'lucide:check',
        error:   'lucide:circle-x',
        info:    'lucide:info',
        warning: 'lucide:triangle-alert',
    };

    const clock = (ms: number) => timeOfDay(new Date(ms));
    // Each time of a repeat, to the second: they often come within a minute.
    const clockSecs = (ms: number) => timeOfDay(new Date(ms), true);
    const secs = (ms: number) => (ms < 60_000 ? seconds(ms / 1000, 1) : `${Math.floor(ms / 60_000)}:${String(Math.floor((ms % 60_000) / 1000)).padStart(2, '0')}`);

    function keys(e: KeyboardEvent) {
        if (notifications.open && e.key === 'Escape') {
            e.preventDefault();
            closeNotifications();
        }
    }

    // A press outside closes it; the status bar's button toggles it itself.
    function outside(e: PointerEvent) {
        if (!notifications.open) return;
        const target = e.target as Element | null;
        if (target?.closest('.notifications-panel, .sb-notify, .toaster, .popup-menu, [role="menu"]')) return;
        closeNotifications();
    }

</script>

<svelte:window onkeydown={keys} onpointerdown={outside} />

{#if notifications.open}
    <div class="notifications-panel win-chrome" use:portal role="dialog" aria-label={t('System Notifications')} transition:fly={{ y: 12, duration: 180, easing: cubicOut }}>
        <div class="np-head">
            <Icon icon="lucide:bell" size="1rem" colour="var(--colour-text-secondary)" />
            <div class="np-title">{t('System Notifications')}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Close')} tooltip={tip('Close (Esc)')} onclick={closeNotifications} />
        </div>

        <div class="np-body">
            {#if approvals.list.length}
                <div class="np-section">
                    <div class="np-heading np-heading--asking">{t('Waiting for you')}</div>
                    {#each approvals.list as a (a.id)}
                        <ApprovalCard approval={a} source ongo={() => { void goToApproval(a); closeNotifications(); }} />
                    {/each}
                </div>
            {/if}

            {#if running.length}
                <div class="np-section">
                    <div class="np-heading">{t('Running')}</div>
                    {#each running as r (r.id)}
                        {@const fraction = r.current?.fraction ?? null}
                        <div class="np-run">
                            <div class="np-run-head">
                                <div class="np-run-name">{r.viewer ? t('Viewer of “{name}”', { name: r.workflow.name }) : t('“{name}”', { name: r.workflow.name })}</div>
                                <div class="np-run-time">{r.started_at ? secs(now - r.started_at * 1000) : ''}</div>
                                <Button size="xs" compact variant="ghost" icon="lucide:square" aria_label={t('Stop the run')} tooltip={tip('Stop the run')} onclick={() => cancelQueued(r.id)} />
                            </div>
                            {#if sourceText(r.source)}<div class="np-dim">{t('From {source}', { source: sourceText(r.source) })}</div>{/if}
                            <div class="np-run-now">
                                {#if r.waiting_for === 'approval'}
                                    {t('Waiting for your approval')}
                                {:else if r.waiting_for && r.waiting_for !== 'time'}
                                    {@const other = engine.queue.find((x) => x.id === r.waiting_for)?.workflow.name}
                                    {other ? t('Waiting for “{name}”', { name: other }) : t('Waiting for another run')}
                                {:else if r.current}
                                    {nodeLabel(r.current.node_type, r.current.label)}{#if r.current.message} · {r.current.message}{/if}
                                {:else}
                                    {t('Starting')}
                                {/if}
                            </div>
                            <ProgressBar thickness="3px" colour="var(--colour-primary)" aria_label={t('Node progress')}
                                value={(fraction ?? 0) * 100} indeterminate={!!r.current && fraction === null && !r.waiting_for} />
                            <ProgressBar thickness="3px" colour="var(--colour-feedback-success)" aria_label={t('Run progress')}
                                value={r.progress * 100} />
                            <div class="np-dim">
                                {r.cached
                                    ? t(['{done} of {n} node done, {cached} cached', '{done} of {n} nodes done, {cached} cached'], { done: r.done, n: r.total, cached: r.cached })
                                    : t(['{done} of {n} node done', '{done} of {n} nodes done'], { done: r.done, n: r.total })}
                            </div>
                        </div>
                    {/each}
                </div>
            {/if}

            <div class="np-section">
                <QueueList />
            </div>

            <div class="np-section">
                <div class="np-heading-row">
                    <div class="np-heading">{t('Recent')}</div>
                    <Button size="xs" compact variant="ghost" icon="lucide:eraser" disabled={!recent.length} onclick={clearToastHistory}>{t('Clear')}</Button>
                </div>
                {#each recent as row (row.key)}
                    {@const note = row.item}
                    {@const open = expanded[row.key]}
                    <div class="np-note np-note--{note.type}">
                        <div class="np-note-icon"><Icon icon={ICONS[note.type]} size="0.9rem" colour="currentColor" /></div>
                        <div class="np-note-text">
                            {#if row.times.length > 1}<span class="np-count"><Badge type="count" count={row.times.length} compact /></span>{/if}
                            {note.message}
                            {#if open}
                                <div class="np-times">
                                    {#each row.times as time, i (i)}<div>{clockSecs(time)}</div>{/each}
                                </div>
                            {/if}
                        </div>
                        <div class="np-note-time">{clock(note.time)}</div>
                        {#if row.times.length > 1}
                            <Button size="xs" compact variant="ghost" icon={open ? 'lucide:chevron-up' : 'lucide:chevron-down'}
                                aria_label={open ? t('Hide each time') : t('Show each time')} tooltip={tip('Each time')}
                                onclick={() => (expanded[row.key] = !open)} />
                        {/if}
                    </div>
                {:else}
                    <div class="np-dim np-empty">{t('Nothing yet. Messages shown at the bottom of the window are kept here.')}</div>

                {/each}
            </div>
        </div>
    </div>
{/if}

<style>

    /* Above the status bar, centred under where it was opened from. */
    .notifications-panel {
        position:       fixed;
        left:           50%; /* physical: centred */
        bottom:         calc(1.5rem + var(--space-2xs));
        transform:      translateX(-50%);
        z-index:        var(--z-overlay);
        display:        flex;
        flex-direction: column;
        width:          min(36rem, calc(100vw - 2rem));
        max-height:     min(75vh, 48rem);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        box-shadow:     var(--shadow-lg);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    .np-head {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding-block:       var(--space-xs);
        padding-inline:       var(--space-sm) var(--space-xs);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    .np-title {
        flex:        1;
        font-weight: var(--font-weight-semibold);
        font-size:   var(--font-size-sm);
    }

    .np-body {
        display:        flex;
        flex-direction: column;
        overflow-y:     auto;
        min-height:     0;
    }

    .np-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-sm);
    }

    .np-section + .np-section { border-top: var(--border-width-sm) solid var(--colour-border-default); }

    .np-heading { font-weight: var(--font-weight-semibold); }
    .np-heading--asking { color: var(--colour-feedback-warning-text); }

    .np-heading-row {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
    }

    .np-dim { color: var(--colour-text-tertiary); }
    .np-empty { padding: var(--space-2xs) 0; }

    .np-run {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        padding:        var(--space-xs);
        border-radius:  var(--radius-md);
        background:     var(--colour-bg-base);
    }

    .np-run-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .np-run-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
    }

    .np-run-time { font-variant-numeric: tabular-nums; color: var(--colour-text-secondary); }
    .np-run-now  { color: var(--colour-text-secondary); overflow-wrap: anywhere; }

    .np-note {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-xs);
        padding:     var(--space-3xs) 0;
    }

    .np-note-icon { padding-top: 1px; color: var(--colour-text-tertiary); }
    .np-note--success .np-note-icon { color: var(--colour-feedback-success); }
    .np-note--error   .np-note-icon { color: var(--colour-feedback-error); }
    .np-note--warning .np-note-icon { color: var(--colour-feedback-warning); }
    .np-note--info    .np-note-icon { color: var(--colour-feedback-info); }

    .np-note-text {
        flex:          1;
        min-width:     0;
        overflow-wrap: anywhere;
    }

    .np-count { margin-inline-end: var(--space-2xs); }

    .np-times {
        margin-top:           var(--space-2xs);
        padding-inline-start:         var(--space-xs);
        border-inline-start:          2px solid var(--colour-border-default);
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .np-note-time {
        flex-shrink:          0;
        font-variant-numeric: tabular-nums;
        color:                var(--colour-text-tertiary);
    }

</style>
