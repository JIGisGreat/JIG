<!-- A widget, drawn (docs/editors/layout-editor/README.md): its components in a column, on its own
     Background and Padding (it fills what shows it, which adds none of its own), and its data
     sources run as their update modes say while it's shown (when it's shown, or on a timer),
     dimmed with a spinner in its middle while they run. The
     same on a dashboard and in the Layout Editor's canvas, so what's built is what's placed. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { isGoing } from '#lib/editors/dashboard/dashboards.svelte.ts';
    import { widgetStyle } from './layout-style.ts';
    import { childrenOf, shownScopes, type WidgetInstance } from './layouts.svelte.ts';
    import { sourceKey } from './layout-types.ts';
    import WidgetNode from './WidgetNode.svelte';

    interface Props {
        inst:      WidgetInstance;
        edit?:     boolean;
        /** The components selected, in Edit mode. */
        marked?:   ReadonlySet<string>;
        /** A click in Edit mode, on a component or (null) the space around them. */
        onselect?: (id: string | null, e: MouseEvent) => void;
        /** A right-click on a component in Edit mode. */
        onmenu?:   (e: MouseEvent, id: string) => void;
        /** Its element, for measuring it (a dashboard fitting its height). */
        element?:  HTMLElement;
    }

    let { inst, edit = false, marked = new Set(), onselect, onmenu, element = $bindable() }: Props = $props();

    const def = $derived(inst.def);
    const roots = $derived(childrenOf(def?.components ?? [], null));

    // Each data source by its update mode, while shown. Only what decides when it runs is
    // read here, so editing a component doesn't run anything again.
    const modes = $derived((def?.sources ?? []).map((s) => `${s.id}|${s.update}|${s.every}|${sourceKey(s)}`).join(','));

    // Sources run when the widget is shown, once its definition is here. Editing a source after
    // (its update mode, timer or workflow) only sets its timers again: running it then is
    // Refresh's, as a workflow runs only when asked (f8c0). Showing another widget here (the
    // Layout Editor's browser) is showing it, so this is the instance it was for.
    let shownRun: WidgetInstance | null = null;

    $effect(() => {
        void modes;
        const sources = untrack(() => def?.sources ?? []);
        const first = shownRun !== inst && !!untrack(() => def);
        if (first) shownRun = inst;
        const timers: ReturnType<typeof setInterval>[] = [];
        for (const s of sources) {
            if (s.update === 'manual' || !sourceKey(s)) continue;
            if (first) untrack(() => void inst.run(s.id, false));
            if (s.update === 'timer') timers.push(setInterval(() => void inst.run(s.id, false), Math.max(10, s.every) * 1000));
        }
        return () => timers.forEach(clearInterval);
    });

    // A dashboard's Refresh All reaches it through its scope.
    $effect(() => {
        const scope = inst.scope;
        const f = (manual: boolean) => inst.refreshOwn(manual);
        const set = shownScopes.get(scope) ?? new Set();
        set.add(f);
        shownScopes.set(scope, set);
        return () => {
            set.delete(f);
            if (!set.size) shownScopes.delete(scope);
        };
    });

    const errors = $derived(
        (def?.sources ?? []).map((s) => ({ s, r: inst.result(s.id) })).filter((x) => x.r?.error)
    );
    // Sources the engine kept for the user's Run: a chat's widget an agent made runs, by itself
    // or pressed, only what the agent could unasked
    // (docs/editors/chat/widgets.md#what-a-widget-runs).
    const waiting = $derived(
        (def?.sources ?? []).map((s) => ({ s, r: inst.result(s.id) })).filter((x) => x.r?.status === 'waiting')
    );
    const busy = $derived((def?.sources ?? []).some((s) => isGoing(inst.result(s.id))));

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="wv" bind:this={element} class:is-edit={edit} style={def ? widgetStyle((id) => inst.surface(id)) : undefined} role="presentation" onclick={(e) => edit && onselect?.(null, e)}>
    {#if !def}
        <div class="wv-muted">{t('Loading…')}</div>
    {:else}
        {#each roots as c (c.id)}
            <WidgetNode {inst} {c} {edit} {marked} {onselect} {onmenu} />
        {:else}
            <div class="wv-muted">{edit ? t('Add components from the toolbar ({toolbar}) or {add}.', { toolbar: t('T', null, 'key'), add: t('Shift+A', null, 'key') }) : t('This widget has nothing in it yet.')}</div>
        {/each}
        {#each errors as { s, r } (s.id)}
            <div class="wv-note" data-tooltip={r?.error ?? ''}>{s.name}: {r?.error}</div>
        {/each}
        {#each waiting as { s, r } (s.id)}
            <div class="wv-wait">
                <span>{t('{source} runs “{workflow}” when you ask.', { source: s.name, workflow: r?.waits ?? '' })}</span>
                <Button size="xs" compact variant="outline" icon="lucide:play" tooltip={tip('Run “{workflow}” now', { workflow: r?.waits ?? '' })} onclick={() => void inst.run(s.id, true, false, true)}>{t('Run')}</Button>
            </div>
        {/each}
    {/if}
    {#if busy}
        <!-- Dimmed, a spinner in its middle. Clipped to the widget: a spinner turning at its edge
             was drawn past it at every quarter turn, and what shows the widget scrolled to it. -->
        <div class="wv-busy" role="img" aria-label={t('Running its data sources')}><Spinner size="1.75rem" /></div>
    {/if}
</div>

<style>

    .wv {
        position:       relative;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        flex:           1 0 auto;
        min-width:      0;
        min-height:     100%;
        border-radius:  inherit;
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    .wv-muted { color: var(--colour-text-tertiary); }

    .wv-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-error) 14%, transparent);
        overflow-wrap: anywhere;
    }

    .wv-wait {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-info) 12%, transparent);
        overflow-wrap: anywhere;
    }

    .wv-wait span { flex: 1; }

    .wv-busy {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        overflow:        hidden;
        border-radius:   inherit;
        background:      color-mix(in srgb, var(--colour-bg-base) 45%, transparent);
        pointer-events:  none;
    }

</style>
