<!-- The sidebar's Component tab (docs/editors/layout-editor/the-editor.md): the selected
     component's properties, each with its binding, and for a control, what each of its events
     runs. On a fixed-size page itself, its Place (./PlaceSection.svelte). Then its Layout
     (./layout.ts), open or folded as it was for the last one, with what
     only what holds it takes (a Grid's spans), what's left to the theme (a Colour's Normal too)
     named by what the theme gives it (./theme-values.ts), read from the canvas once per change. In a Page, a note when
     it does nothing once published (./page-marks.ts). -->
<script lang="ts" module>

    let layout_open = $state(true);

</script>
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { describe, type PropDesc } from './components.ts';
    import { shows, withinOf } from './layout.ts';
    import BindingField from './BindingField.svelte';
    import NestedPanel from './NestedPanel.svelte';
    import PlaceSection from './PlaceSection.svelte';
    import SlotSection from './SlotSection.svelte';
    import { setAction, setProp, type LayoutComponent, type LayoutInfo } from './layouts.svelte.ts';
    import { componentMark, STILL_ICON, stillOf } from './page-marks.ts';
    import { inRepeat } from './tree.ts';
    import { pageLook } from './page-look.ts';
    import { drawnLook } from '../sites/page-template.ts';
    import { themeSwatch, themeValues, withTheme, type ThemeValues } from './theme-values.ts';
    import { rootChanged } from '#lib/utils/root_changes.svelte.ts';

    interface Props {
        widget: LayoutInfo;
        c:      LayoutComponent;
        /** Shows the Data tab, to add a data source. */
        ondata: () => void;
        /** The selected components, by id. */
        chosen?: string[];
    }

    let { widget, c, ondata, chosen = [] }: Props = $props();

    const d = $derived(describe(c.type));

    /** Inside a Repeat that repeats its own components: it can show the item's fields. */
    const repeated = $derived(inRepeat(widget.components, c));
    const within = $derived(withinOf(c.parent ? widget.components.find((x) => x.id === c.parent)?.type : undefined));
    const sited = $derived(widget.type === 'page' || widget.type === 'web_template');
    const shown = $derived(d.props.filter((p) => shows(p, c.props, d.props, within) && !(p.off_site && sited)));
    const layout = $derived(shown.filter((p) => p.layout));
    /** In a Page, why it does nothing once it's published (./page-marks.ts). */
    const mark = $derived(componentMark(widget, c, stillOf(widget)));

    // ── The theme's values ───────────────────────────────────────────────────

    let root = $state<HTMLElement>();
    let themed = $state.raw<ThemeValues>({});

    /** Read from where this area's canvas draws it, once it's drawn; nothing while it isn't. */
    function readTheme() {
        const box = root?.closest('[data-area]')?.querySelector<HTMLElement>(`.we-canvas [data-wc="${CSS.escape(c.id)}"]`);
        themed = box ? themeValues(box, shown) : {};
    }

    $effect(() => {
        // Again as it, its theme or the window's look changes.
        JSON.stringify(c.props);
        pageLook(drawnLook(widget));
        rootChanged();
        const frame = requestAnimationFrame(readTheme);
        return () => cancelAnimationFrame(frame);
    });

    function toggle(event: string, source: string, on: boolean) {
        const now = c.on[event]?.run ?? [];
        const next = on ? [...now.filter((s) => s !== source), source] : now.filter((s) => s !== source);
        void setAction(widget, c.id, event, widget.sources.map((s) => s.id).filter((id) => next.includes(id)));
    }

</script>

<div class="cp" bind:this={root} onpointerenter={readTheme} role="presentation">
    <div class="cp-head">
        <Icon icon={d.icon} size="0.9rem" colour="var(--colour-text-secondary)" />
        <div class="cp-name">{d.label}</div>
    </div>
    {#if d.description}<div class="cp-muted">{d.description}.</div>{/if}
    {#if mark}
        <div class="cp-mark"><Icon icon={STILL_ICON} size="0.8rem" colour="currentColor" /><div>{mark}</div></div>
    {/if}

    {#snippet field(p: PropDesc)}
        <BindingField
            {widget}
            id={p.id}
            label={p.name}
            type={p.type}
            binding={c.props[p.id]}
            default={p.default}
            options={withTheme(p, themed)}
            theme={themeSwatch(themed[p.id])}
            multiline={p.multiline}
            min={p.min}
            max={p.max}
            subtype={p.subtype}
            picture={p.picture}
            edit={p.edit}
            description={p.description}
            item={repeated}
            onchange={(b) => setProp(widget, c.id, p.id, b, t('Change {property}', { property: p.name }))}
        />
    {/snippet}

    {#if d.shows}
        <NestedPanel {widget} {c} item={repeated} />
    {/if}

    {#each shown.filter((p) => !p.layout) as p (p.id)}
        {@render field(p)}
    {/each}

    {#if d.value}
        <div class="cp-muted">{t('What it holds can feed a data source’s input, or another component: choose Control where it’s used.')}</div>
    {/if}

    {#each d.events ?? [] as ev (ev.id)}
        <div class="cp-section">{t('On {event}, run', { event: ev.name })}</div>
        {#each widget.sources as s (s.id)}
            <Checkbox compact label={s.name} checked={(c.on[ev.id]?.run ?? []).includes(s.id)} onchange={(v) => toggle(ev.id, s.id, v)} />
        {:else}
            <div class="cp-muted">
                {#each t.parts('Nothing to run yet: a data source runs a workflow. {add}.', { add: t('Add one in the Data tab') }) as part, i (i)}{#if typeof part === 'string'}{part}{:else}<button type="button" class="cp-link" onclick={ondata}>{part.value}</button>{/if}{/each}
            </div>
        {/each}
    {/each}

    {#if widget.page && !c.parent}
        <PlaceSection {widget} {c} />
    {/if}
    {#if (widget.type === 'page' || widget.type === 'web_template') && !c.parent}
        <SlotSection {widget} {c} {chosen} />
    {/if}

    {#if layout.length}
        <CollapsibleSection compact title={t('Layout')} open={layout_open} ontoggle={(o) => (layout_open = o)}>
            <div class="cp cp-layout">
                {#each layout as p (p.id)}
                    {@render field(p)}
                {/each}
            </div>
        </CollapsibleSection>
    {/if}
</div>

<style>

    .cp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .cp-layout { padding-bottom: var(--space-xs); }

    .cp-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .cp-name { font-weight: var(--font-weight-semibold); }

    .cp-muted { color: var(--colour-text-tertiary); }

    .cp-mark {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-2xs);
        color:       var(--colour-text-secondary);
    }

    .cp-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .cp-link {
        all:             unset;
        color:           var(--colour-accent);
        text-decoration: underline;
        cursor:          pointer;
    }

    .cp-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

</style>
