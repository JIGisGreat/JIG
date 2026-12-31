<!-- Blender's status bar: the window's project, then hints for the editor under the pointer, on the left; the run in
     progress in the middle (the node running now over the whole run, with times and the
     queue); the engine's connection on the right. The middle opens the window's System Notifications
     (docs/editors/window/status-bar.md#system-notifications), with a mark for questions waiting for
     the user and a count of messages not seen there yet; dictation while it's on
     (docs/editors/window/status-bar.md#dictation), which a click stops, a voice note's button
     (docs/editors/file-browser/previews.md#voice-notes), which starts one, and stops and saves it
     while it records, a reply read aloud (docs/editors/chat/composer.md#reading-aloud) and a
     workflow's Play Media (docs/editors/window/status-bar.md#playing-media), which a click stops too. Right-click it for what it shows, as in Blender. -->
<script lang="ts">

    import Badge from '#lib/components/Badge.svelte';
    import { nodeLabel } from '#lib/graph/registry.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { approvals } from '#lib/editors/chat/chats.svelte.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { openContextMenu } from './context-menu.svelte.ts';
    import { EDITORS } from './editors.ts';
    import { interfacePrefs } from './interface.svelte.ts';
    import { engine, type QueueRun } from './engine.svelte.ts';
    import { dictation, toggleDictation } from './dictating.svelte.ts';
    import { reading, stopReading } from './reading.svelte.ts';
    import { playingMedia, stopMedia } from './playing-media.svelte.ts';
    import { stopVoiceNote, toggleVoiceNote, voiceNote } from './voice-note.svelte.ts';
    import { fmt_time } from '#lib/utils/fmt_time.ts';
    import { findArea, layout } from './layout.svelte.ts';
    import { notifications, toggleNotifications, unseenCount } from './notifications.svelte.ts';
    import { history } from './undo.svelte.ts';
    import { statusNote } from './status-note.svelte.ts';
    import { windowProject } from './project.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { seconds } from './when.ts';

    const hovered = $derived(findArea(layout.hovered));
    const project = $derived(interfacePrefs.status_project ? { shown: windowProject() } : null);
    const hints = $derived(hovered && interfacePrefs.status_hints ? EDITORS[hovered.type].hints() : []);

    const running = $derived(engine.queue.find((r) => r.status === 'running'));
    const waiting = $derived(engine.queue.filter((r) => r.status === 'queued').length);
    const last = $derived(
        [...engine.queue].reverse().find((r) => r.status !== 'running' && r.status !== 'queued')
    );

    // Elapsed time ticks while a run is going.
    let now = $state(Date.now());
    $effect(() => {
        if (!running) return;
        now = Date.now();
        const tick = setInterval(() => (now = Date.now()), 200);
        return () => clearInterval(tick);
    });

    const secs = (ms: number) => (ms < 60_000 ? seconds(ms / 1000, 1) : `${Math.floor(ms / 60_000)}:${String(Math.floor((ms % 60_000) / 1000)).padStart(2, '0')}`);

    const elapsed = $derived(running?.started_at ? now - running.started_at * 1000 : 0);
    const node_fraction = $derived(running?.current?.fraction ?? null);
    const overall = $derived(running ? running.progress * 100 : 0);

    const asking = $derived(approvals.list.length);
    const unseen = $derived(unseenCount());

    const notify_title = $derived(
        asking ? tip(['{n} waiting for your answer: open System Notifications', '{n} waiting for your answer: open System Notifications'], { n: asking })
        : unseen ? tip(['{n} new: open System Notifications', '{n} new: open System Notifications'], { n: unseen })
        : tip('System Notifications: the run, the queue and recent messages')
    );

    // A chat's turn by its chat, not its agent's behaviour, which is JIG's own workflow to most.
    const runName = (r: QueueRun) =>
        r.viewer ? t('Viewer of “{name}”', { name: r.workflow.name })
        : r.source?.kind === 'chat' && !r.source.widget ? t('The reply in “{title}”', { title: r.source.title })
        : t('“{name}”', { name: r.workflow.name });

    const last_text = $derived.by(() => {
        if (!last) return '';
        const what = runName(last);
        if (last.status === 'cancelled') return t('{what} was cancelled', { what });
        const ok = last.status === 'succeeded';
        if (last.duration_ms === null) return ok ? t('{what} finished', { what }) : t('{what} failed', { what });
        const time = secs(last.duration_ms);
        return ok ? t('{what} finished in {time}', { what, time }) : t('{what} failed in {time}', { what, time });
    });

    /** Blender's status bar menu: what it shows (also Preferences › Interface). */
    function contextmenu(e: MouseEvent) {
        if (e.shiftKey || e.ctrlKey || e.metaKey) return;
        e.preventDefault();
        const items: MenuButtonItem[] = [
            { id: 'notifications', label: t('System Notifications'), icon: 'lucide:bell', onclick: toggleNotifications },
            { id: 'project', label: t('Project'), checked: interfacePrefs.status_project, separator: true, onclick: () => (interfacePrefs.status_project = !interfacePrefs.status_project) },
            { id: 'hints', label: t('Shortcut Hints'), checked: interfacePrefs.status_hints, onclick: () => (interfacePrefs.status_hints = !interfacePrefs.status_hints) },
            { id: 'version', label: t('JIG Version'), checked: interfacePrefs.status_version, onclick: () => (interfacePrefs.status_version = !interfacePrefs.status_version) },
            { id: 'voice_note', label: t('Voice Notes'), checked: interfacePrefs.status_voice_note, onclick: () => (interfacePrefs.status_voice_note = !interfacePrefs.status_voice_note) }
        ];
        openContextMenu(e.clientX, e.clientY, items, t('Status Bar'));
    }

</script>

<!-- Not a live region as a whole: its hints change as the pointer crosses areas. Only what a run
     or the window says is announced, from the hidden status after the run's button. -->
<div class="sb" role="group" aria-label={t('Status bar')} oncontextmenu={contextmenu}>
    <div class="sb-hints">
        {#if project}
            <!-- What the folded project selector doesn't say (docs/library/projects.md#being-in-a-project). -->
            <div class="sb-project" class:is-none={!project.shown} data-tooltip={project.shown ? tip('The window’s project') : tip('Outside any project: everything is shown')}>
                <Icon icon="lucide:folder-kanban" size="0.85rem" colour="currentColor" />
                {#if project.shown}<div class="sb-project-name" translate="no">{project.shown.name}</div>{:else}{t('No Project')}{/if}
            </div>
        {/if}
        {#each hints as h (h.keys)}
            <div class="sb-hint"><kbd>{h.keys}</kbd> {h.action}</div>
        {/each}
    </div>

    <button type="button" class="sb-run sb-notify" class:is-open={notifications.open} aria-expanded={notifications.open}
        aria-label={t('System Notifications')} data-tooltip={notify_title} onclick={toggleNotifications}>
        {#if asking}
            <div class="sb-asking win-asking"><Icon icon="lucide:shield-question" size="0.9rem" colour="currentColor" /> {t(['{n} waiting', '{n} waiting'], { n: asking })}</div>
        {:else}
            <div class="sb-bell"><Icon icon="lucide:bell" size="0.9rem" colour="currentColor" />{#if unseen}<Badge type="count" colour="primary" compact count={unseen} />{/if}</div>
        {/if}
        {#if statusNote.text}
            <!-- A note the window made without a toast (a refused link, a copy, a run that wouldn't
                 start), over a run's progress too for the few seconds it's shown. -->
            <div class="sb-text" class:sb-text--failed={statusNote.error}>{statusNote.text}</div>
        {:else if history.working}
            <!-- An undo or redo taking a while (a big calendar's deletion), until it's done. -->
            <div class="sb-text sb-text--undo"><Spinner size="0.6rem" /> {history.working}</div>
        {:else if running}
            <div class="sb-text" data-tooltip={running.current?.message ?? undefined}>
                {runName(running)}
                {#if running.current}· {nodeLabel(running.current.node_type, running.current.label)}{/if}
                {#if running.current?.pass}· {running.current.message}{/if}
                · {t('{done}/{total}', { done: Math.min(running.done + 1, running.total), total: running.total })}
            </div>
            <div class="sb-bars">
                <ProgressBar
                    thickness="3px"
                    colour="var(--colour-primary)"
                    aria_label={t('Node progress')}
                    value={(node_fraction ?? 0) * 100}
                    indeterminate={!!running.current && node_fraction === null}
                />
                <ProgressBar thickness="3px" colour="var(--colour-feedback-success)" aria_label={t('Run progress')} value={overall} />
            </div>
            <div class="sb-time">{secs(elapsed)}</div>
        {:else if history.message}
            <!-- What an undo or redo did, for a moment
                 (docs/editors/window/saving-and-undo.md#undo). -->
            <div class="sb-text sb-text--undo">{history.message}</div>
        {:else if last_text}
            <div class="sb-text sb-text--{last?.status}">{last_text}</div>
        {/if}
        {#if waiting}
            <div class="sb-queue" data-tooltip={tip('Runs waiting in the queue')}><Icon icon="lucide:list-ordered" size="1em" colour="currentColor" /> {t(['{n} queued', '{n} queued'], { n: waiting })}</div>
        {/if}
    </button>
    <div class="sr-only" role="status">{statusNote.text || history.working || last_text}</div>

    <div class="sb-right">
    {#if dictation.on}
        <!-- Pressing it leaves the caret in the field dictated into. -->
        <button type="button" class="sb-dictation" class:is-listening={dictation.phase === 'listening'}
            data-tooltip={tip('Stop dictating (Ctrl+Shift+Space)')} disabled={dictation.phase !== 'listening'}
            onmousedown={(e) => e.preventDefault()} onclick={() => void toggleDictation()}>
            <Icon icon="lucide:mic" size="0.9rem" colour="currentColor" />
            {#if dictation.phase === 'listening'}{t('Dictating {time}', { time: fmt_time(dictation.seconds) })}{:else}{t('Hearing it again…')}{/if}
        </button>
    {/if}
    {#if voiceNote.phase !== 'off'}
        <button type="button" class="sb-dictation sb-voice-note" class:is-listening={voiceNote.phase === 'recording'}
            data-tooltip={tip('Stop and save the voice note')} disabled={voiceNote.phase !== 'recording'} onclick={stopVoiceNote}>
            <Icon icon="lucide:audio-lines" size="0.9rem" colour="currentColor" />
            {#if voiceNote.phase === 'recording'}{t('Voice note {time}', { time: fmt_time(voiceNote.seconds) })}{:else if voiceNote.phase === 'saving'}{t('Saving the voice note…')}{:else}{t('Starting the microphone…')}{/if}
        </button>
    {:else if interfacePrefs.status_voice_note}
        <!-- Where its pop-up shows, so it's found
             (docs/editors/file-browser/previews.md#voice-notes). -->
        <button type="button" class="sb-dictation sb-voice-note" aria-label={t('Record Voice Note')}
            data-tooltip={tip('Record a voice note into the Voice Notes folder, its words saved beside it')} onclick={() => void toggleVoiceNote()}>
            <Icon icon="lucide:audio-lines" size="0.9rem" colour="currentColor" />
        </button>
    {/if}
    {#if reading.phase !== 'off'}
        <button type="button" class="sb-dictation" data-tooltip={tip('Stop reading aloud')} onclick={stopReading}>
            <Icon icon="lucide:volume-2" size="0.9rem" colour="currentColor" />
            {#if reading.phase === 'speaking'}{t('Reading aloud')}{:else}{t('Getting the voice ready…')}{/if}
        </button>
    {/if}
    {#if playingMedia.phase !== 'off'}
        <button type="button" class="sb-dictation sb-media" data-tooltip={tip('Stop playing')} onclick={stopMedia}>
            <Icon icon="lucide:circle-play" size="0.9rem" colour="currentColor" />
            <span class="sb-media-name">{#if playingMedia.phase === 'playing'}{t('Playing “{name}”', { name: playingMedia.name })}{:else}{t('Getting “{name}” ready… {percent}%', { name: playingMedia.name, percent: Math.round(playingMedia.progress * 100) })}{/if}</span>
        </button>
    {/if}
    {#if engine.connected && engine.offline.length}
        <!-- Every server the syncs ask can't be reached (docs/editors/window/status-bar.md#offline). -->
        <div class="sb-offline" data-tooltip={tip('Can’t reach {servers}. Mail, calendars, contacts and tasks sync again on their own once they can.', { servers: engine.offline.join(', ') })}>
            <Icon icon="lucide:wifi-off" size="0.9rem" colour="currentColor" />
            {engine.offline.length === 1 ? t('Can’t reach {server}', { server: engine.offline[0] }) : t('You appear to be offline')}
        </div>
    {/if}
    <div class="sb-engine" data-tooltip={engine.connected ? tip('Connected to the engine') : tip('Not connected to the engine')}>
        <div class="sb-dot" class:is-on={engine.connected}></div>
        {#if !engine.connected}{t('Engine offline')}{:else
 if interfacePrefs.status_version}JIG {engine.version}{#if engine.build} ({engine.build}){/if}{/if}
    </div>
    </div>
</div>

<style>

    .sb {
        display:               grid;
        /* The run's text gives way before the buttons and the connection at the right do. */
        grid-template-columns: minmax(0, 1fr) minmax(0, auto) minmax(max-content, 1fr);
        align-items:           center;
        gap:                   var(--space-md);
        height:                1.5rem;
        padding:               0 var(--space-sm);
        color:                 var(--colour-text-secondary);
        font-size:             var(--font-size-xs);
        white-space:           nowrap;
    }

    /* Only whole hints: one that doesn't fit wraps onto a line that isn't shown, rather than
       being cut in the middle of its words. */
    .sb-hints {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        column-gap:  var(--space-md);
        row-gap:     1.5rem;
        height:      1.5rem;
        min-width:   0;
        overflow:    hidden;
    }

    .sb-hint { flex: none; }

    .sb-project {
        display:     flex;
        flex:        none;
        align-items: center;
        gap:         var(--space-3xs);
        max-width:   12rem;
        color:       var(--colour-text-primary);
    }

    .sb-project-name { overflow: hidden; text-overflow: ellipsis; }

    .sb-project.is-none { color: var(--colour-text-tertiary); }

    .sb-hint kbd {
        font-family: inherit;
        color:       var(--colour-text-primary);
    }

    .sb-text--undo { color: var(--colour-text-primary); }

    .sb-run {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        min-width:       0;
        height:          100%;
        padding:         0 var(--space-sm);
        border-radius:   var(--radius-sm);
        cursor:          pointer;
    }

    .sb-run:hover,
    .sb-run.is-open      { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .sb-run:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .sb-bell {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .sb-asking {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        padding:       0 var(--space-xs);
        border-radius: var(--radius-pill);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 18%, transparent);
        color:         var(--colour-text-primary);
        font-weight:   var(--font-weight-semibold);
    }

    .sb-text {
        overflow:      hidden;
        text-overflow: ellipsis;
        max-width:     28rem;
    }

    .sb-text--failed    { color: var(--colour-feedback-error-text); }
    .sb-text--succeeded { color: var(--colour-text-secondary); }

    .sb-bars {
        display:        flex;
        flex-direction: column;
        gap:            2px;
        width:          8rem;
    }

    .sb-time  { font-variant-numeric: tabular-nums; color: var(--colour-text-primary); }
    .sb-queue { display: flex; align-items: center; gap: var(--space-3xs); }

    .sb-right {
        display:         flex;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-md);
        min-width:       0;
    }

    .sb-offline {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        color:       var(--colour-feedback-warning);
        white-space: nowrap;
    }

    .sb-engine {
        display:         flex;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-2xs);
    }

    .sb-dictation {
        all:                  unset;
        display:              flex;
        align-items:          center;
        gap:                  var(--space-3xs);
        padding:              0 var(--space-xs);
        border-radius:        var(--radius-pill);
        color:                var(--colour-text-primary);
        font-variant-numeric: tabular-nums;
        cursor:               pointer;
    }

    .sb-dictation.is-listening { background: color-mix(in srgb, var(--colour-feedback-error) 22%, transparent); }
    .sb-dictation:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .sb-dictation:disabled      { cursor: default; color: var(--colour-text-secondary); }
    .sb-media { min-width: 0; }
    .sb-media-name { min-width: 0; max-width: 20rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .sb-voice-note:not(.is-listening):not(:disabled):hover { background: var(--colour-state-hover); }

    .sb-dot {
        width:         0.5rem;
        height:        0.5rem;
        border-radius: var(--radius-circle);
        background:    var(--colour-feedback-error);
    }

    .sb-dot.is-on { background: var(--colour-feedback-success); }

</style>
