<!-- A workflow form
     (docs/editors/layout-editor/layout-document.md#the-simplest-widget-a-workflow-form): a
     workflow's Group Input values as fields, drawn with the same widgets as its sockets (a menu's
     options, a number's limits, from what each input reaches inside, the target's `hints`), and its
     results as Preview nodes show them. What's typed is kept with the placement once it settles, as
     one change, or for the session when the dashboard keeps its author's state
     (author-state.svelte.ts). It runs by itself as its update mode says: when the dashboard is
     shown, or on a timer while it's shown. -->
<script lang="ts">
    import { missingText } from '#lib/app/errors.ts';
    import { exact, when } from '#lib/app/when.ts';

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { untrack } from 'svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { interfaceInput } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import ValueView from '#lib/graph/ValueView.svelte';
    import {
        queuedBehind, resultOf, runForm, updatePlacement, type DashboardInfo, type Placement
    } from './dashboards.svelte.ts';
    import { typedOver, typing, wiredInputs } from './carrying.svelte.ts';
    import { typedValues, typeValues, viewerValues } from './author-state.svelte.ts';
    import { targetOf } from '#lib/editors/layout/source-targets.svelte.ts';

    interface Props {
        dashboard: DashboardInfo;
        placement: Placement;
    }

    let { dashboard, placement }: Props = $props();

    // Get Dashboard's, until the workflow is saved and it's asked for again (source-targets).
    const target = $derived(targetOf(placement.source, undefined, placement.target));
    const result = $derived(resultOf(dashboard, placement));

    // ── Values ───────────────────────────────────────────────────────────────

    // Typing changes a value on every key: keep it here, and save once it settles.
    // What wires give its inputs shows over them (carrying.svelte.ts).
    let draft = $state<Record<string, unknown> | null>(null);
    let timer: ReturnType<typeof setTimeout> | undefined;
    const session = $derived(viewerValues(dashboard.id, placement.id));
    const own = $derived(draft ?? session ?? placement.values);
    const typedNow = () => draft ?? session;
    const wired = $derived(wiredInputs(dashboard.id, placement.id));
    const values = $derived({ ...own, ...wired });

    // A run an event starts has what's typed.
    $effect(() => {
        const key = `${dashboard.id}/${placement.id}`;
        const typed = () => {
            const now = typedNow();
            return now ? ($state.snapshot(now) as Record<string, unknown>) : undefined;
        };
        typing.set(key, typed);
        return () => {
            if (typing.get(key) === typed) typing.delete(key);
        };
    });

    function set(id: string, value: unknown) {
        typedOver(dashboard.id, placement.id, id);
        const next = { ...($state.snapshot(own) as Record<string, unknown>), [id]: value };
        if (dashboard.keep_author) return typeValues(dashboard.id, placement.id, next);
        draft = next;
        clearTimeout(timer);
        timer = setTimeout(save, 600);
    }

    function save() {
        timer = undefined;
        const next = draft;
        if (!next) return;
        void updatePlacement(dashboard, placement.id, { values: next }, t('Change Form Values')).finally(() => {
            if (draft === next) draft = null;
        });
        delete typedValues[`${dashboard.id}/${placement.id}`];
    }

    $effect(() => () => {
        if (timer) {
            clearTimeout(timer);
            save();
        }
    });

    // ── Running ──────────────────────────────────────────────────────────────

    export function run(manual = true) {
        const now = typedNow();
        const typed = now ? ($state.snapshot(now) as Record<string, unknown>) : {};
        void runForm(dashboard, placement, { inputs: { ...typed, ...$state.snapshot(wired) }, manual });
    }

    // By its update mode, while it's shown.
    $effect(() => {
        const mode = placement.update;
        const every = placement.every;
        void placement.source;
        if (mode === 'manual' || target?.missing || !target) return;
        untrack(() => run(false));
        if (mode !== 'timer') return;
        const every_timer = setInterval(() => run(false), Math.max(10, every) * 1000);
        return () => clearInterval(every_timer);
    });

    const behind = $derived(queuedBehind(result));
    // Each socket once: a workflow saved with an id twice would be two rows with the same key.
    const once = <T extends { id: string }>(list: T[] | undefined): T[] => (list ?? []).filter((s, i, all) => all.findIndex((x) => x.id === s.id) === i);
    const outputs = $derived(once(target?.outputs));
    const inputs = $derived(once(target?.inputs));

</script>

<div class="wf">
    {#if !target}
        <div class="wf-muted">{t('Loading…')}</div>
    {:else if target.missing}
        <div class="wf-note">{t('It can’t run: {why}.', { why: missingText(target) })}</div>
    {:else}
        {#if placement.inputs && inputs.length}
            <div class="wf-fields">
                {#each inputs as s (s.id)}
                    {@const socket = interfaceInput(s, target.hints?.[s.id])}
                    <div class="wf-field" data-tooltip={s.description || undefined}>
                        <SocketWidget {socket} value={values[s.id] ?? socket.input?.default} onchange={(v) => set(s.id, v)} />
                    </div>
                {/each}
            </div>
        {/if}

        {#if result?.status === 'queued' || result?.status === 'running'}
            <div class="wf-status">
                <Spinner size="0.75rem" />
                {result.status === 'running' ? t('Running…') : behind ? t('Queued ({n} ahead)', { n: behind }) : t('Queued…')}
            </div>
        {/if}
        {#if result?.error}
            <div class="wf-note wf-note--error">{result.error}</div>
        {/if}

        {#if result?.outputs}
            <div class="wf-outputs">
                {#each outputs as s (s.id)}
                    {@const v = result.outputs[s.id]}
                    <div class="wf-output">
                        {#if outputs.length > 1}<div class="wf-label">{s.name}</div>{/if}
                        {#if s.type === 'string' && typeof v === 'string'}
                            <Markdown compact source={v} />
                        {:else}
                            <ValueView value={v} type={s.type} />
                        {/if}
                    </div>
                {/each}
                {#if !outputs.length}
                    <div class="wf-muted">{t('Done. It has no outputs to show.')}</div>
                {/if}
                {#if result.kept}
                    <div class="wf-muted" data-tooltip={exact(result.at / 1000)}>{t('From {time}', { time: when(result.at / 1000) })}</div>
                {/if}
            </div>
        {:else if !result}
            <div class="wf-muted">{placement.update === 'manual' ? t('Run it to see its results.') : t('Waiting for its first run…')}</div>
        {/if}
    {/if}
</div>

<style>

    .wf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        min-height:     0;
        font-size:      var(--font-size-xs);
    }

    .wf-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .wf-field { min-width: 0; }

    .wf-status {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        color:       var(--colour-text-secondary);
    }

    .wf-outputs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        min-width:      0;
    }

    .wf-output {
        min-width:  0;
        overflow-wrap: anywhere;
    }

    .wf-label {
        color:         var(--colour-text-secondary);
        font-weight:   var(--font-weight-semibold);
        margin-bottom: var(--space-3xs);
    }

    .wf-muted { color: var(--colour-text-tertiary); }

    .wf-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        color:         var(--colour-text-primary);
    }

    .wf-note--error { background: color-mix(in srgb, var(--colour-feedback-error) 14%, transparent); }

</style>
