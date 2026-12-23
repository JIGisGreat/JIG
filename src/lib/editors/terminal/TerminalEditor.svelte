<!-- The Terminal (docs/editors/terminal.md): a shell on the engine's computer, in an area, or a
     container's console. The header browses the engine's sessions (New, Close), each with its
     working folder or its container; the body is the session. Sessions live in the engine, so they keep running while no area shows
     them, and several areas can show one. -->
<script lang="ts" module>

    /** Areas' terminal state being set up, so areas that share it set it up once. */
    const settingUp = new WeakMap<object, Promise<void>>();

</script>

<script lang="ts">

    import { engineText } from '#lib/app/errors.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import EditorBody, { sidebarItem } from '#lib/app/EditorBody.svelte';
    import SidebarToggle from '#lib/app/SidebarToggle.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
    import { byName, latest } from '#lib/app/browser-entries.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import TerminalView from './TerminalView.svelte';
    import {
        closeSession, findSession, hostFolder, loadTerminals, newConsole, newSession, terminals, terminalSpace,
        type Session, type TerminalControls
    } from './terminals.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = terminalSpace(area);

    const session = $derived(findSession(space.session));
    let controls = $state<TerminalControls | null>(null);

    // Showing a session that's gone (the engine restarted) or none: the first there is. None is
    // started, so a Terminal area opened with no session shows New Terminal and no shell runs
    // until it's asked for. Once, on setup.
    // Areas can share their state (a dashboard's area widget, shown in two places or inside
    // itself): the first one's start is theirs too.
    if (!settingUp.has(space)) {
        settingUp.set(space, loadTerminals().then(async () => {
            if (findSession(space.session) || !terminals.available) return;
            const first = terminals.list[0];
            if (first) space.session = first.id;
        }).finally(() => settingUp.delete(space)));
    }

    async function start(folder = '') {
        const s = await newSession(folder);
        if (s) space.session = s.id;
    }

    /** A new shell where the ended one was, in its place: a console in the same container, with
        the same command. */
    async function restart() {
        const old = session;
        if (!old) return;
        const s = old.container ? await newConsole(old.container.id, old.command ?? '') : await newSession(old.cwd);
        if (!s) return;
        space.session = s.id;
        await closeSession(old.id);
        space.session = s.id;
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    const session_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New'), icon: 'lucide:plus', disabled: !terminals.available, onclick: () => void start(hostFolder(session)) },
        { id: 'close', label: t('Close'), icon: 'lucide:x', disabled: !session, description: closeTip(session), onclick: () => session && void closeSession(session.id) },
        { id: 'copy', label: t('Copy'), icon: 'lucide:copy', keys: t('Ctrl+Shift+C', null, 'key'), separator: true, disabled: !controls?.hasSelection(), onclick: () => controls?.copy() },
        { id: 'paste', label: t('Paste'), icon: 'lucide:clipboard-paste', keys: t('Ctrl+Shift+V', null, 'key'), disabled: !session?.running, onclick: () => controls?.paste() },
        { id: 'select', label: t('Select All'), icon: 'lucide:text-select', disabled: !session, onclick: () => controls?.selectAll() },
        { id: 'clear', label: t('Clear'), icon: 'lucide:eraser', separator: true, disabled: !session, description: tip('Clear the screen and the scrollback'), onclick: () => controls?.clear() }
    ];

    const view_items = (): MenuButtonItem[] => [
        sidebarItem(area),
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    /** Closing a console closes its stream, which ends a shell at its prompt, and what still runs
        is ended (docs/editors/containers/logs-and-console.md#ending-what-runs). */
    const closeTip = (s: Session | undefined) => (s?.container ? tip('End the console and what it runs in the container') : tip('End the shell and what it runs'));

    // The session browser: Blender's ID selector for sessions, as a mega menu: New Terminal, then
    // the sessions, Recent the last started first; a console with its container's icon and name.
    function browse_menu(): BrowserMenu {
        const all = byName(terminals.list.map((s): BrowserEntry => ({
            id: s.id,
            label: s.name,
            icon: s.container ? 'lucide:container' : 'lucide:square-terminal',
            hint: s.running ? s.shell : t('ended'),
            description: s.container ? (s.cwd ? t('In container {name}, {folder}', { name: s.container.name, folder: s.cwd }) : t('In container {name}', { name: s.container.name })) : s.cwd,
            checked: s.id === space.session,
            onclick: () => { space.session = s.id; },
            context: () => [{ id: 'close', label: t('Close'), icon: 'lucide:x', description: closeTip(s), onclick: () => void closeSession(s.id) }]
        })));
        const byId = new Map(all.map((e) => [e.id, e]));
        return {
            create: terminals.available ? [{ id: 'new', label: t('New Terminal'), icon: 'lucide:plus', description: tip('A shell in the folder of the one shown'), onclick: () => void start(hostFolder(session)) }] : [],
            recent: latest(terminals.list, (s) => s.created).map((s) => byId.get(s.id)!),
            all,
            empty: t('No terminals')
        };
    }

    /** What the bar says when a session ends: a console's container may have stopped under it. */
    function ended(s: Session): string {
        const name = s.container?.name ?? '';
        if (s.container && s.stopped) return t('{name} stopped, and its console with it.', { name });
        if (s.container) return s.exit_code ? t('The console in {name} exited with code {code}.', { name, code: s.exit_code }) : t('The console in {name} exited.', { name });
        return s.exit_code ? t('The shell exited with code {code}.', { code: s.exit_code }) : t('The shell exited.');
    }

    function context(e: MouseEvent) {
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, session_items(), session?.name);
    }

</script>

<AreaHeader {area} menus={() => [{ id: 'terminal', label: t('Terminal'), items: session_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:square-terminal"
            noun={t('terminal')}
            heading={t('Terminals')}
            browser={browse_menu}
            name={session?.name}
            onnew={terminals.available ? () => void start() : undefined}
            onclose={() => session && void closeSession(session.id)}
            close_title={tip('Close the terminal (ends its shell)')}
        />
    {/snippet}
    {#snippet right()}
        {#if session}
            <Button size="xs" compact variant="ghost" icon="lucide:eraser" aria_label={t('Clear')} tooltip={tip('Clear the screen and the scrollback')} onclick={() => controls?.clear()} />
        {/if}
        <SidebarToggle {area} />
    {/snippet}
</AreaHeader>

<EditorBody {area}>
<div class="tm">
    {#if session && !session.running}
        <div class="tm-banner">
            <Icon icon="lucide:circle-stop" size="0.9rem" colour="currentColor" />
            <div>{ended(session)}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" onclick={() => void restart()}>{t('Restart')}</Button>
            <Button size="xs" compact variant="ghost" icon="lucide:x" onclick={() => void closeSession(session.id)}>{t('Close')}</Button>
        </div>
    {/if}
    <div class="tm-body">
        {#if session}
            {#key session.id}
                <TerminalView id={session.id} onready={(c) => (controls = c)} oncontextmenu={context} />
            {/key}
        {:else if terminals.loaded && !terminals.available}
            <div class="tm-empty">
                <Icon icon="lucide:shield-off" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{t('The Terminal is off.')}</div>
                <div class="tm-hint">{engineText(terminals.why ?? '', terminals.why_said, t.engine)}</div>
            </div>
        {:else if terminals.loaded}
            <div class="tm-empty">
                <Icon icon="lucide:square-terminal" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{t('No terminal open.')}</div>
                <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void start()}>{t('New Terminal')}</Button>
                <div class="tm-hint">{t('It starts in the files folder. A File Browser\'s Open Terminal Here starts one in a folder.')}</div>
            </div>
        {/if}
    </div>
</div>
</EditorBody>

<style>

    .tm {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
    }

    .tm-body {
        position:   relative;
        flex:       1;
        min-height: 0;
    }



    .tm-banner {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-3xs) var(--space-sm);
        background:  var(--colour-bg-subtle);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
    }

    .tm-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-2xl) auto;
        padding-inline: var(--space-md);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .tm-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
