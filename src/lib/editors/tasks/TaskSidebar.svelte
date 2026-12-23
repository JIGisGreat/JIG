<!-- The Tasks editor's sidebar (N, docs/editors/tasks.md#sidebar): the selected task's fields, its
     links (each opening in a suitable editor), the workflow that does it with its input values, and
     its history: who changed what, the user, an agent or a workflow. Every change is saved at once,
     as an undo step. The Task editor's sidebar too, without the notes and history its body shows. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { writes } from '#lib/app/engine.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import DatePicker from '#lib/components/DatePicker.svelte';
    import { iso_day, parse_day, time_of, with_time } from '#lib/utils/calendar.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TimePicker from '#lib/components/TimePicker.svelte';
    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import IconField from '#lib/app/IconField.svelte';
    import { exact, relative } from '#lib/app/when.ts';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import WorkflowTarget from '#lib/graph/WorkflowTarget.svelte';
    import { agents, findAgent, loadAgents } from '#lib/editors/chat/agents.svelte.ts';
    import { refreshSaved, workflows } from '#lib/graph/workflow.svelte.ts';
    import { linkLabel, openLink as openTarget } from './task-links.ts';
    import {
        changeText, findList, findTask, listIcon, PRIORITIES, runTask, setTaskIcon, statusesFor, tasks, updateTask, type Task, type TaskChanges, type TaskLink
    } from './tasks.svelte.ts';
    import { TASK_ICONS } from './TaskIconDialog.svelte';

    interface Props {
        task:     Task | undefined;
        /** Show another task (a link to it). */
        onselect: (id: string) => void;
        /** The notes and history too: not in the Task editor, whose body shows them. */
        full?:    boolean;
    }

    let { task: tk, onselect, full = true }: Props = $props();

    // In a list its server lets only be read, only what stays in JIG can change
    // (docs/communication/calendar.md#tasks-over-caldav).
    const locked = $derived(!!tk && !!findList(tk.list)?.read_only);

    void loadAgents();

    const save = (changes: TaskChanges, name: string) => tk && void updateTask(tk.id, changes, name);

    // ── Notes: saved as they're typed ────────────────────────────────────────

    // A pause in typing saves them, and so does leaving the field, choosing another task or
    // closing the area, so what was typed is never lost with the field (QA-38). What's shown
    // follows the task except while they're being typed, as a save's answer would put back older
    // text under the caret.
    let notes = $state('');
    let typing: { id: string; notes: string } | null = null;
    let typingTimer: ReturnType<typeof setTimeout> | undefined;

    $effect(() => {
        const shown = tk?.notes ?? '';
        const id = tk?.id;
        untrack(() => {
            if (typing && typing.id !== id) sendNotes();
            if (!typing) notes = shown;
        });
    });

    // Notes waiting to be sent count as a write under way, so the header says Saving…, not Saved.
    let counted = false;
    function waiting(on: boolean) {
        if (on === counted) return;
        counted = on;
        writes.tasks ??= { pending: 0, failed: false };
        writes.tasks.pending += on ? 1 : -1;
    }

    function typed(e: Event) {
        if (!tk) return;
        waiting(true);
        typing = { id: tk.id, notes: text(e) };
        clearTimeout(typingTimer);
        typingTimer = setTimeout(sendNotes, 600);
    }

    function sendNotes() {
        clearTimeout(typingTimer);
        const sent = typing;
        typing = null;
        if (!sent) return waiting(false);
        if (sent.notes !== findTask(sent.id)?.notes) void updateTask(sent.id, { notes: sent.notes }, t('Change Notes'));
        waiting(false);
    }

    // The area closing sends what's pending first.
    $effect(() => sendNotes);
    $effect(() => {
        window.addEventListener('pagehide', sendNotes);
        return () => window.removeEventListener('pagehide', sendNotes);
    });

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && (e.currentTarget as HTMLElement).tagName === 'INPUT') (e.currentTarget as HTMLInputElement).blur();
    };

    const status_options = $derived(statusesFor(tk ? [tk] : []).map((s) => ({ value: s.id, label: s.label })));
    const priority_options = $derived([{ value: '', label: t('None') }, ...PRIORITIES.map((p) => ({ value: p.value, label: p.label }))]);
    const list_options = $derived(tasks.lists.map((l) => ({ value: l.id, label: l.name, icon: listIcon(l), icon_colour: iconColour(l.icon_colour) })));
    const assignee_options = $derived([
        { value: 'user', label: t('You') },
        { value: '', label: t('Nobody') },
        ...agents.list.map((a) => ({ value: a.key, label: a.name, description: tip('An agent: Run sends it the task') })),
        // An agent that's gone stays choosable.
        ...(tk?.assignee?.startsWith('agent:') && !findAgent(tk.assignee) ? [{ value: tk.assignee, label: t('An agent that’s gone'), description: tk.assignee }] : [])
    ]);
    const assigned = $derived(tk?.assignee?.startsWith('agent:') ? findAgent(tk.assignee) : undefined);

    // ── Due ──────────────────────────────────────────────────────────────────

    const due_date = $derived(tk?.due?.slice(0, 10) ?? '');
    const due_time = $derived(time_of(tk?.due));

    // A time without a day is today's.
    function setDue(date: string, time: string) {
        const due = time ? with_time(date, time) : date || null;
        if (due !== (tk?.due ?? null)) save({ due }, due ? t('Change Due Date') : t('Clear Due Date'));
    }

    // ── Links ────────────────────────────────────────────────────────────────

    const LINK_ICONS: Record<TaskLink['kind'], string> = {
        workflow: 'lucide:workflow', run: 'lucide:play', chat: 'lucide:message-square', file: 'lucide:file', task: 'lucide:square-check', url: 'lucide:link'
    };

    const openLink = (l: TaskLink) => openTarget(l, onselect);

    function addLink(l: TaskLink) {
        if (!tk) return;
        save({ links: [...($state.snapshot(tk.links) as TaskLink[]), l] }, t('Add Link'));
    }

    function removeLink(i: number) {
        if (!tk) return;
        const links = $state.snapshot(tk.links) as TaskLink[];
        links.splice(i, 1);
        save({ links }, t('Remove Link'));
    }

    let adding_url = $state(false);
    let url_field: HTMLDivElement | undefined = $state();

    $effect(() => {
        if (adding_url && url_field) url_field.querySelector('input')?.focus();
    });

    function link_items(): MenuButtonItem[] {
        const others = tasks.lists.flatMap((l) => l.tasks).filter((x) => x.id !== tk?.id);
        return [
            {
                id: 'workflow', label: t('Workflow'), icon: 'lucide:workflow',
                disabled: !workflows.saved.length,
                children: workflows.saved.map((w) => ({ id: w.id, label: w.name, onclick: () => addLink({ kind: 'workflow', target: `lib:${w.id}:root` }) }))
            },
            {
                id: 'task', label: t('Task'), icon: 'lucide:square-check',
                disabled: !others.length,
                children: others.slice(0, 200).map((x) => ({ id: x.id, label: x.title, onclick: () => addLink({ kind: 'task', target: x.id }) }))
            },
            {
                id: 'file', label: t('File…'), icon: 'lucide:file',
                onclick: () => chooseFile({ title: t('Link a File'), action: t('Link'), mode: 'open', onpick: (path) => addLink({ kind: 'file', target: path }) })
            },
            { id: 'url', label: t('Web Address…'), icon: 'lucide:link', onclick: () => (adding_url = true) }
        ];
    }

    function url_keys(e: KeyboardEvent) {
        e.stopPropagation();
        const input = e.currentTarget as HTMLInputElement;
        if (e.key === 'Escape') adding_url = false;
        if (e.key !== 'Enter') return;
        const url = input.value.trim();
        adding_url = false;
        if (url) addLink({ kind: 'url', target: /^[a-z][a-z0-9+.-]*:/i.test(url) ? url : `https://${url}` });
    }

    $effect(() => {
        if (!workflows.saved.length) void refreshSaved();
    });

    // ── The workflow that does it ────────────────────────────────────────────

    const fields = $derived(tasks.events.map((f) => ({ value: f.id, label: f.name })));

    async function open() {
        const wf = tk?.target?.workflow;
        if (wf) await showWorkflow(wf.id);
    }

</script>

<div class="tsb nowheel" role="complementary" aria-label={t('Task')}>
    {#if !tk}
        <div class="tsb-muted">{t('Select a task to see and change it.')}</div>
    {:else}
        {#key tk.id}
            <div data-field="title"><TextField compact label={t('Title')} value={tk.title} disabled={locked} onchange={(e) => text(e).trim() && save({ title: text(e) }, t('Rename Task'))} onkeydown={stop} /></div>
            {#if full}
                <TextArea compact label={t('Notes')} placeholder={t('Markdown')} disabled={locked} height="6rem" resize="vertical" bind:value={notes} oninput={typed} onchange={sendNotes} onkeydown={stop} />
            {/if}
        {/key}
        {#if tk.not_synced}
            <div class="tsb-muted tsb-hint" data-tooltip={tip('Changed here and not yet sent to its server; it’s tried again until it goes')}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /> {t('Not Synced')}</div>
        {/if}
        {#if locked}
            <div class="tsb-muted tsb-hint"><Icon icon="lucide:lock" size="0.8rem" colour="currentColor" /> {t('Its server lets this list only be read: its assignee, icon, links and workflow are JIG’s to change.')}</div>
        {/if}
        <div data-field="status"><Select compact label={t('Status')} options={status_options} value={tk.status} disabled={locked} onchange={(o) => o && o.value !== tk.status && save({ status: o.value as Task['status'] }, t('Change Status'))} /></div>
        <div data-field="assignee"><Select compact label={t('Assignee')} options={assignee_options} value={tk.assignee ?? ''} onchange={(o) => o && save({ assignee: o.value || null }, t('Assign Task'))} /></div>
        <div data-field="list"><Select compact label={t('List')} options={list_options} value={tk.list} disabled={locked} onchange={(o) => o && o.value !== tk.list && save({ list: o.value }, t('Move Task'))} /></div>
        <!-- Keyed on the task, not its due date: both follow `value`, and a change landing while
             the time was typed drew them again, dropping what was typed and keeping the old field
             beside the new while its list faded (B73). A value set in one stays until the next
             task's differs, so another task kept a time typed in the last (B76). -->
        {#key tk.id}
            <div class="tsb-row">
                <div class="tsb-grow" data-field="due">
                    <DatePicker compact label={t('Due')} placeholder={t('None')} value={parse_day(due_date)} disabled={locked} onselect={(d) => setDue(d ? iso_day(d) : '', due_time)} />
                </div>
                <div class="tsb-time">
                    <TimePicker compact aria_label={t('Due time')} value={due_time} disabled={locked} onchange={(v) => setDue(due_date, v)} onkeydown={(e) => e.stopPropagation()} />
                </div>
                <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Clear the due date')} disabled={!tk.due || locked} onclick={() => setDue('', '')} />
            </div>
        {/key}
        <div data-field="priority"><Select compact label={t('Priority')} options={priority_options} value={tk.priority ?? ''} disabled={locked} onchange={(o) => o && save({ priority: (o.value || null) as Task['priority'] }, t('Change Priority'))} /></div>
        {#key tk.id}
            <div data-field="tags"><TagInput compact window_undo label={t('Tags')} value={[...tk.tags]} disabled={locked} onchange={(tags) => save({ tags }, t('Change Tags'))} /></div>
        {/key}
        <div data-field="icon"><IconField compact label={t('Icon')} title={t('Icon for “{name}”', { name: tk.title })} icon={tk.icon ?? ''} colour={tk.icon_colour ?? ''} icons={TASK_ICONS} none={t('No Icon')}
            onchange={(icon, colour) => tk && void setTaskIcon(tk.id, icon, colour)} /></div>

        <div class="tsb-section">
            <div class="tsb-head tsb-head-row">
                <div>{t('Links')}</div>
                <MenuButton size="xs" compact icon="lucide:plus" label={t('Add')} heading={t('Add Link')} items={link_items} />
            </div>
            {#each tk.links as l, i (`${l.kind}:${l.target}:${i}`)}
                <div class="tsb-link">
                    <button type="button" class="tsb-link-open" data-tooltip={l.target} onclick={() => openLink(l)} disabled={l.kind === 'run'}>
                        <Icon icon={LINK_ICONS[l.kind]} size="0.85rem" colour="currentColor" />
                        <div class="tsb-link-label">{linkLabel(l)}</div>
                    </button>
                    <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove the link')} onclick={() => removeLink(i)} />
                </div>
            {:else}
                {#if !adding_url}<div class="tsb-muted">{t('Workflows, files, tasks and web pages it refers to.')}</div>{/if}
            {/each}
            {#if adding_url}
                <div class="tsb-url" bind:this={url_field}>
                    <TextField compact aria_label={t('Web address')} placeholder={t('https://… ({key} to add)', { key: t('Enter', null, 'key') })} onkeydown={url_keys} onblur={() => (adding_url = false)} />
                </div>
            {/if}
        </div>

        <div class="tsb-section">
            <div class="tsb-head tsb-head-row">
                <div>{t('Done By')}</div>
                <Button size="xs" compact variant="ghost" icon="lucide:play"
                    disabled={tk.run?.workflow ? !!tk.target?.missing : !assigned}
                    tooltip={tk.run?.workflow ? tip('Run the workflow, with the inputs below') : assigned ? tip('Send the task to {agent}; its reply goes to a chat', { agent: assigned.name }) : tip('Choose a workflow, or assign the task to an agent')}
                    onclick={() => tk && void runTask(tk.id)}>{t('Run')}</Button>
            </div>
            <WorkflowTarget
                owner={tk.id}
                key={tk.run?.workflow}
                target={tk.target}
                bindings={tk.inputs}
                {fields}
                from_hint={tip('Take it from the task (its id, title, notes or due date)')}
                onkey={(key) => save({ run: { workflow: key }, inputs: {} }, t('Change Workflow'))}
                oninputs={(id, inputs) => updateTask(id, { inputs }, t('Change Input'))}
                onopen={() => void open()}
            />
            {#if tk.run?.workflow}
                <Button size="xs" compact variant="ghost" icon="lucide:unlink" onclick={() => save({ run: null, inputs: {} }, t('Remove Workflow'))}>{t('Remove')}</Button>
            {:else if assigned}
                <div class="tsb-muted">{t('With no workflow, Run asks {agent} to do the task, and its reply goes to a chat named after it.', { agent: assigned.name })}</div>
            {/if}
        </div>

        {#if full}
        <div class="tsb-section">
            <div class="tsb-head">{t('History')}</div>
            {#each tk.history as h, i (`${h.at}-${i}`)}
                <div class="tsb-change">
                    <div class="tsb-change-text">{changeText(h)}</div>
                    <div class="tsb-muted" data-tooltip={exact(h.at)}>{t('{who} · {when}', { who: h.by?.text === 'you' ? t('You') : (h.by?.text ?? 'JIG'), when: relative(h.at) })}</div>
                </div>
            {/each}
        </div>
        {/if}
    {/if}
</div>

<style>

    .tsb {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tsb-muted { color: var(--colour-text-tertiary); }

    .tsb-hint {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        font-size:   var(--font-size-sm);
    }

    .tsb-row {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-2xs);
    }

    /* The date keeps room for its label and value; too narrow for both, the time goes under it. */
    .tsb-grow { flex: 1 1 9rem; min-width: 0; }
    .tsb-time { width: 6rem; flex-shrink: 0; }

    .tsb-section {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        margin-top:     var(--space-xs);
    }

    .tsb-head {
        padding-bottom: var(--space-2xs);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
        color:          var(--colour-text-secondary);
        font-weight:    var(--font-weight-semibold);
    }

    .tsb-head-row {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
    }

    .tsb-link {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .tsb-link-open {
        all:         unset;
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        flex:        1;
        min-width:   0;
        padding:     2px var(--space-2xs);
        border-radius: var(--radius-sm);
        color:       var(--colour-text-primary);
        cursor:      pointer;
    }

    .tsb-link-open:hover:not(:disabled) { background: var(--colour-state-hover); }
    .tsb-link-open:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .tsb-link-open:disabled { cursor: default; color: var(--colour-text-secondary); }

    .tsb-link-label {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .tsb-change {
        display:        flex;
        flex-direction: column;
        padding-block:  2px;
    }

    .tsb-change-text { color: var(--colour-text-primary); }

</style>
