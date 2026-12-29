<!-- The sidebar's Widget tab (docs/editors/dashboard/dashboards.md#layout): the selected workflow
     form's title, whether it shows its inputs and keeps its results, and when it runs by itself, with Open in Node Editor
     and Remove. Its values are typed in the form itself. For an area widget, its title and editor.
     For a widget, its title, Open in Layout Editor and its parameters' values here. Then each one's
     wiring (PlacementWires.svelte). -->
<script lang="ts">
    import { missingText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import { EDITOR_LIST, EDITORS } from '#lib/app/editors.ts';
    import type { EditorType } from '#lib/app/layout.svelte.ts';
    import { AREA_SOURCE, widgetEditor } from './area-widgets.svelte.ts';
    import { interfaceInput } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import PlacementWires from './PlacementWires.svelte';
    import type { Socket } from './placement-sockets.ts';
    import { findLayout, showLayout, LAYOUT_PREFIX } from '#lib/editors/layout/layouts.svelte.ts';
    import {
        MIN_EVERY, removePlacement, updatePlacement, type DashboardInfo, type Placement, type UpdateMode
    } from './dashboards.svelte.ts';

    interface Props {
        dashboard: DashboardInfo;
        placement: Placement;
        /** Select another placement, a wire's other end. */
        select:    (id: string) => void;
    }

    let { dashboard, placement, select }: Props = $props();

    // svelte-ignore state_referenced_locally
    const editor = placement.source === AREA_SOURCE ? widgetEditor(dashboard.id, placement) : null;
    // A retired editor this one shows is listed too, so the field still names it.
    const EDITOR_OPTIONS = $derived([...EDITOR_LIST, ...(editor && EDITORS[editor.type]?.retired ? [EDITORS[editor.type]] : [])].map((e) => ({ value: e.type, label: e.label, icon: e.icon })));

    /** Every area showing the widget follows, since they share its editor. Back is forgotten,
        as choosing an editor by hand does. */
    function set_type(type: EditorType) {
        if (!editor || editor.type === type) return;
        editor.type = type;
    }

    const UPDATES = $derived([
        { value: 'manual', label: t('When Run is pressed') },
        { value: 'load', label: t('When it’s shown') },
        { value: 'timer', label: t('On a timer, while shown') }
    ]);

    const change = (c: Partial<Placement>, name: string) => void updatePlacement(dashboard, placement.id, c, name);

    // ── A widget's parameters ────────────────────────────────────────────────

    const isWidget = $derived(placement.source.startsWith(LAYOUT_PREFIX));
    const widget = $derived(isWidget ? findLayout(placement.source) : undefined);

    // Typing changes a value on every key: keep it here, and save once it settles.
    let draft = $state<Record<string, unknown> | null>(null);
    let typing: ReturnType<typeof setTimeout> | undefined;
    const values = $derived(draft ?? placement.values);

    function set_param(id: string, v: unknown) {
        draft = { ...($state.snapshot(values) as Record<string, unknown>), [id]: v };
        clearTimeout(typing);
        typing = setTimeout(save_params, 600);
    }

    function save_params() {
        typing = undefined;
        const next = draft;
        if (!next) return;
        void updatePlacement(dashboard, placement.id, { values: next }, t('Change Widget Parameters')).finally(() => {
            if (draft === next) draft = null;
        });
    }

    $effect(() => () => {
        if (typing) {
            clearTimeout(typing);
            save_params();
        }
    });
    const stop = (e: KeyboardEvent) => e.stopPropagation();

    function commit_title(input: HTMLInputElement) {
        if (input.value !== placement.title) change({ title: input.value.trim() }, t('Rename Widget'));
    }

    // A dragged number changes on every move: save once it settles.
    let every = $state<number | null>(null);
    let timer: ReturnType<typeof setTimeout> | undefined;
    function set_every(v: number) {
        every = Math.max(MIN_EVERY, Math.round(v));
        clearTimeout(timer);
        timer = setTimeout(() => {
            const n = every;
            if (n !== null && n !== placement.every) change({ every: n }, t('Change Timer'));
            every = null;
        }, 500);
    }

</script>

<div class="pp">
    <TextField
        compact
        label={t('Title')}
        placeholder={editor ? EDITORS[editor.type]?.label : isWidget ? (widget?.name ?? t('Widget')) : (placement.target?.name ?? t('Workflow'))}
        value={placement.title}
        onblur={(e) => commit_title(e.currentTarget as HTMLInputElement)}
        onkeydown={(e) => { stop(e); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
    />

    {#if !editor}
        <div data-tooltip={tip('Its title and Run or Refresh outside Edit mode; hidden, it sits on the dashboard as an editor does, and its right-click still runs it')}>
            <Switch compact label={t('Show header')} checked={placement.header !== false} onchange={(v) => change({ header: v }, v ? t('Show Header') : t('Hide Header'))} />
        </div>
    {/if}

    {#if editor}
        <Select
            compact
            label={t('Editor')}
            tooltip={tip("What the widget's area shows; its header's editor-type menu changes it too")}
            options={EDITOR_OPTIONS}
            value={editor.type}
            onchange={(o) => o && set_type(o.value as EditorType)}
        />
        <div class="pp-note">{t("An empty title shows the editor alone, with its own header; in Edit mode the widget's header is there to move it by.")}</div>
    {:else if isWidget}
        <div class="pp-row">
            <div class="pp-what">
                <div class="pp-label">{t('Widget')}</div>
                <div class="pp-name">{widget?.name ?? placement.source}</div>
                {#if !widget}<div class="pp-warn">{t('The widget is missing')}</div>{/if}
            </div>
            <Button size="xs" compact variant="ghost" icon="lucide:external-link" disabled={!widget} tooltip={tip('Open the widget in the Layout Editor')} onclick={() => void showLayout(placement.source)}>{t('Open')}</Button>
        </div>
        {#if widget && !widget.parameters.length}
            <div class="pp-note">{t('It has no parameters to set here.')}</div>
        {/if}
    {:else}
    <div class="pp-row">
        <div class="pp-what">
            <div class="pp-label">{t('Runs')}</div>
            <div class="pp-name">{placement.target?.name ?? placement.source}</div>
            {#if placement.target?.missing}<div class="pp-warn">{missingText(placement.target)}</div>{/if}
        </div>
        <Button
            size="xs" compact variant="ghost" icon="lucide:external-link"
            disabled={!placement.target?.workflow}
            tooltip={tip('Open the workflow in a node editor')}
            onclick={() => placement.target?.workflow && void showWorkflow(placement.target.workflow.id)}
        >{t('Open')}</Button>
    </div>

    <Switch compact label={t('Show inputs')} checked={placement.inputs} onchange={(v) => change({ inputs: v }, v ? t('Show Inputs') : t('Hide Inputs'))} />

    <div data-tooltip={tip('Its last results are saved, so they’re still there after a reload or a restart; off, they last the session. Turning it off drops what it kept')}>
        <Switch compact label={t('Keep results')} checked={placement.keep_results === true} onchange={(v) => change({ keep_results: v }, v ? t('Keep Results') : t('Stop Keeping Results'))} />
    </div>

    <Select
        compact
        label={t('Runs')}
        tooltip={tip('Runs by itself are background runs: they wait for yours')}
        options={UPDATES}
        value={placement.update}
        onchange={(o) => o && o.value !== placement.update && change({ update: o.value as UpdateMode }, t('Change When It Runs'))}
    />
    {#if placement.update === 'timer'}
        <NumberField compact integer label={t('Every (seconds)')} min={MIN_EVERY} soft_max={3600} step={10} value={every ?? placement.every} onchange={set_every} />
    {/if}
    {/if}

    {#snippet param(i: Socket)}
        <SocketWidget socket={interfaceInput({ id: i.id, name: i.name, type: i.type, default: i.default, description: i.description }, { fields: widget?.parameters.find((p) => p.id === i.id)?.fields })} value={values[i.id] ?? i.default} onchange={(v) => set_param(i.id, v)} />
    {/snippet}
    <PlacementWires
        {dashboard}
        {placement}
        {select}
        ownValue={isWidget ? param : undefined}
        ownNote={editor ? t('The editor’s own') : t('Typed in the form')}
    />

    <div class="pp-actions">
        <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => void removePlacement(dashboard, placement.id)}>{t('Remove')}</Button>
    </div>
</div>

<style>

    .pp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .pp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .pp-what { flex: 1; min-width: 0; }

    .pp-label { color: var(--colour-text-secondary); }

    .pp-name {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
    }

    .pp-note { color: var(--colour-text-tertiary); }

    .pp-warn { color: var(--colour-feedback-warning); }

    .pp-actions {
        display:         flex;
        justify-content: flex-end;
    }

</style>
