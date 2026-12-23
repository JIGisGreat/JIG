<!-- The Theme Editor's body (docs/editors/theme-editor.md#the-gallery): the design system's
     components, drawn in the theme edited and on the side shown, whatever the window's are (`style`,
     `themeStyle`). Nothing here does anything: it's for looking at. Each sample is marked with the
     sidebar's section that sets it (`data-group`; a kind of control's also `data-kind`,
     docs/library/themes.md#controls): clicking it picks that section, opened and scrolled to. -->
<script lang="ts">

    import Accordion from '#lib/components/Accordion.svelte';
    import Alert from '#lib/components/Alert.svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import Card from '#lib/components/Card.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import CounterInput from '#lib/components/CounterInput.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Pagination from '#lib/components/Pagination.svelte';
    import Meter from '#lib/components/Meter.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import ProgressRing from '#lib/components/ProgressRing.svelte';
    import RadioGroup from '#lib/components/RadioGroup.svelte';
    import RatingDisplay from '#lib/components/RatingDisplay.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import Slider from '#lib/components/Slider.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import GalleryMenus from './GalleryMenus.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Snippet } from 'svelte';

    interface Props {
        style: string;
        side:  'light' | 'dark';
        /** The gallery's element, for reading its colours back. */
        element?: HTMLElement;
        /** The sidebar's section picked (its group's id), what it sets outlined. */
        picked?:  string | null;
        onpick?:  (group: string) => void;
    }

    let { style, side, element = $bindable(), picked = null, onpick }: Props = $props();

    /** A click on a sample picks the section that sets it. */
    function pick(e: MouseEvent) {
        const group = (e.target as Element | null)?.closest<HTMLElement>('[data-group]')?.dataset.group;
        if (group) onpick?.(group);
    }

    // What the controls show, the gallery's own while it's open.
    let checked = $state(true);
    let on = $state(true);
    let level = $state(40);
    let amount = $state(0.6);
    let count = $state(3);
    let page = $state(2);
    let choice = $state('one');
    let view = $state('grid');
    let open = $state(true);

    const CHARTS = [1, 2, 3, 4, 5, 6, 7, 8];

</script>

<!-- A sample of what a section of the sidebar sets, by its group's id; a kind of control's. -->
{#snippet section(id: string, body: Snippet)}
    <div class="tg-kind" class:is-picked={picked === id} data-group={id}>{@render body()}</div>
{/snippet}
{#snippet kind(id: string, body: Snippet)}
    <div class="tg-kind" class:is-picked={picked === `kind-${id}`} data-group="kind-{id}" data-kind={id}>{@render body()}</div>
{/snippet}

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions: the sidebar's sections are the keyboard's way to a kind -->
<div class="tg" {style} data-side={side} bind:this={element} onclick={pick}>
    <section class="tg-card">
        {#snippet heading()}<h2 class="tg-heading">{t('Headings and text')}</h2>{/snippet}
        {@render section('fonts', heading)}
        {#snippet text()}
            <p class="tg-text">{t('Body text, as most of the window is written.')}</p>
            <p class="tg-quiet">{t('Quiet text: labels and what’s secondary.')}</p>
            <p class="tg-faint">{t('Faint text: hints and placeholders.')}</p>
            <p class="tg-text"><a href="#top" class="tg-link" onclick={(e) => e.preventDefault()}>{t('A link')}</a></p>
        {/snippet}
        {@render section('text', text)}
        {#snippet fonts()}
            <p class="tg-text"><code class="tg-code">{t('code')}</code></p>
            <blockquote class="tg-quote">{t('A quotation, in its own font.')}</blockquote>
        {/snippet}
        {@render section('fonts', fonts)}
    </section>

    <section class="tg-card">
        <h3 class="tg-title">{t('Buttons')}</h3>
        <div class="tg-row">
            {#snippet primary()}<Button size="sm">{t('Primary')}</Button><Button size="sm" disabled>{t('Disabled')}</Button>{/snippet}
            {@render kind('button-primary', primary)}
            {#snippet regular()}<Button size="sm" variant="outline">{t('Button')}</Button>{/snippet}
            {@render kind('button', regular)}
            {#snippet tool()}<Button size="sm" variant="ghost" icon="lucide:settings" tooltip={tip('A tool button')} /><Button size="sm" variant="ghost">{t('Tool')}</Button>{/snippet}
            {@render kind('button-tool', tool)}
            {#snippet danger()}<Button size="sm" variant="danger">{t('Danger')}</Button>{/snippet}
            {@render section('feedback', danger)}
        </div>
        {#snippet pages()}<Pagination compact total_pages={5} {page} onchange={(p) => (page = p)} />{/snippet}
        {@render kind('button', pages)}
    </section>

    <section class="tg-card">
        <h3 class="tg-title">{t('Fields')}</h3>
        {#snippet fields()}
            <TextField label={t('A field')} placeholder={t('Type here')} />
            <TextField compact label={t('A compact field')} placeholder={t('Type here')} />
            <TextField compact label={t('An invalid field')} value={t('Not like this')} error={t('What’s wrong with it')} />
        {/snippet}
        {@render kind('field', fields)}
        {#snippet numbers()}
            <div class="tg-row">
                <NumberField label={t('A number')} value={amount} min={0} max={1} slider onchange={(n) => (amount = n)} />
                <CounterInput label={t('A count')} value={count} min={0} onchange={(n) => (count = n ?? 0)} />
            </div>
            <NumberField compact label={t('A compact number')} value={amount} min={0} max={1} slider onchange={(n) => (amount = n)} />
        {/snippet}
        {@render kind('number', numbers)}
        {#snippet pulldowns()}
            <Select label={t('A choice')} value="one" options={[{ value: 'one', label: t('The first') }, { value: 'two', label: t('The second') }]} />
            <Select compact label={t('A compact choice')} value="one" options={[{ value: 'one', label: t('The first') }, { value: 'two', label: t('The second') }]} />
        {/snippet}
        {@render kind('pulldown', pulldowns)}
    </section>

    <section class="tg-card">
        <h3 class="tg-title">{t('Choices')}</h3>
        <div class="tg-row">
            {#snippet checks()}<Checkbox label={t('A checkbox')} {checked} onchange={(c) => (checked = c)} /><Checkbox compact label={t('Unchecked')} />{/snippet}
            {@render kind('checkbox', checks)}
            {#snippet switches()}<Switch label={t('A switch')} checked={on} onchange={(c) => (on = c)} /><Switch compact label={t('Off')} />{/snippet}
            {@render kind('switch', switches)}
        </div>
        {#snippet radios()}
            <RadioGroup direction="horizontal" aria_label={t('A choice of one')} items={[{ value: 'one', label: t('One') }, { value: 'two', label: t('Two') }]} value={choice} onchange={(v) => (choice = v)} />
            <RadioGroup compact direction="horizontal" aria_label={t('A compact choice of one')} items={[{ value: 'one', label: t('One') }, { value: 'two', label: t('Two') }]} value={choice} onchange={(v) => (choice = v)} />
        {/snippet}
        {@render kind('radio', radios)}
        {#snippet segments()}
            <div class="tg-row">
                <SegmentedControl aria_label={t('A view')} options={[{ value: 'grid', label: t('Grid') }, { value: 'list', label: t('List') }, { value: 'board', label: t('Board') }]} value={view} onchange={(v) => (view = v)} />
                <SegmentedControl compact aria_label={t('A compact view')} options={[{ value: 'grid', label: t('Grid') }, { value: 'list', label: t('List') }]} value={view} onchange={(v) => (view = v)} />
            </div>
        {/snippet}
        {@render kind('segmented', segments)}
        {#snippet sliders()}
            <Slider label={t('A slider')} show_value value={level} min={0} max={100} onchange={(v) => (level = v)} />
            <Slider compact label={t('A compact slider')} show_value value={level} min={0} max={100} onchange={(v) => (level = v)} />
        {/snippet}
        {@render kind('slider', sliders)}
    </section>

    <section class="tg-card">
        <h3 class="tg-title">{t('Progress and boxes')}</h3>
        {#snippet progress()}
            <ProgressBar value={60} label={t('Progress')} show_value />
            <div class="tg-row">
                <ProgressRing value={60} size={40} thickness={4} show_label />
                <div class="tg-grow"><Meter value={70} high={80} label={t('A meter')} /></div>
            </div>
        {/snippet}
        {@render kind('progress', progress)}
        {#snippet boxes()}
            <Accordion label={t('An accordion')} bind:open><p class="tg-text">{t('What’s in it, shown while it’s open.')}</p></Accordion>
            <Card compact blur={false} glow={false} gradient={false} title={t('A card')} icon="" size="var(--font-size-sm)"><p class="tg-text">{t('A card’s content.')}</p></Card>
        {/snippet}
        {@render kind('box', boxes)}
    </section>

    <section class="tg-card">
        <h3 class="tg-title">{t('Feedback')}</h3>
        {#snippet alerts()}
            <Alert variant="info" title={t('Information')} description={t('Something worth knowing.')} />
            <Alert variant="success" title={t('Success')} description={t('It finished.')} />
            <Alert variant="warning" title={t('Warning')} description={t('Something to look at.')} />
            <Alert variant="error" title={t('Error')} description={t('It didn’t work.')} />
        {/snippet}
        {@render section('feedback', alerts)}
        <div class="tg-row">
            {#snippet roles()}<Badge text={t('Primary')} colour="primary" /><Badge text={t('Accent')} colour="accent" />{/snippet}
            {@render section('primary', roles)}
            {#snippet neutral()}<Badge text={t('Neutral')} colour="neutral" />{/snippet}
            {@render kind('tag', neutral)}
            {#snippet status()}<Badge type="status" status="unknown" text={t('Undetermined')} />{/snippet}
            {@render section('feedback', status)}
        </div>
    </section>

    <GalleryMenus {kind} />

    <section class="tg-card">
        <h3 class="tg-title">{t('Surfaces')}</h3>
        {#snippet states()}
            <div class="tg-menu">
                <div class="tg-item">{t('An item')}</div>
                <div class="tg-item is-hover">{t('Pointed at')}</div>
                <div class="tg-item is-selected">{t('Selected')}</div>
                <div class="tg-item is-highlight">{t('Highlighted')}</div>
            </div>
            <div class="tg-row">
                <span class="tg-focus">{t('Focused')}</span>
            </div>
        {/snippet}
        {@render section('state', states)}
        {#snippet grounds()}<div class="tg-overlay"><span class="tg-dialog">{t('A dialog over its overlay')}</span></div>{/snippet}
        {@render section('background', grounds)}
    </section>

    <section class="tg-card">
        <h3 class="tg-title">{t('Charts and ratings')}</h3>
        {#snippet charts()}
            <div class="tg-bars">
                {#each CHARTS as n (n)}
                    <span class="tg-bar" style:--tg-bar="var(--colour-chart-{n})" style:block-size="{30 + ((n * 37) % 60)}%"></span>
                {/each}
            </div>
            <div class="tg-scale"></div>
            <RatingDisplay value={3.5} />
        {/snippet}
        {@render section('charts', charts)}
    </section>
</div>

<style>

    .tg {
        flex:                  1;
        min-height:            0;
        overflow-y:            auto;
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(min(20rem, 100%), 1fr));
        align-content:         start;
        gap:                   var(--space-md);
        padding:               var(--space-md);
        background:            var(--colour-bg-base);
        color:                 var(--colour-text-primary);
        font-family:           var(--font-family-body);
        font-size:             var(--font-size-md);
    }

    /* A card never grows past its column, which its widest content would make it do (and meet
       its neighbour): its columns are as wide as the widest of them needs. */
    .tg-card {
        min-width:      0;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        padding:        var(--space-md);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        background:     var(--colour-bg-surface);
        box-shadow:     var(--shadow-sm);
    }

    .tg-heading {
        margin:      0;
        font-family: var(--font-family-display);
        font-size:   var(--font-size-2xl);
    }

    .tg-title {
        margin:      0;
        font-family: var(--font-family-display);
        font-size:   var(--font-size-lg);
    }

    .tg-text, .tg-quiet, .tg-faint { margin: 0; }
    .tg-quiet { color: var(--colour-text-secondary); }
    .tg-faint { color: var(--colour-text-tertiary); }
    .tg-link { color: var(--colour-text-link); }
    .tg-link:hover { color: var(--colour-text-link-hover); }

    .tg-code {
        font-family:   var(--font-family-mono);
        padding:       0 var(--space-3xs);
        border-radius: var(--radius-xs);
        background:    var(--colour-bg-subtle);
    }

    .tg-quote {
        margin:             0;
        padding-inline-start: var(--space-sm);
        border-inline-start: var(--border-width-lg) solid var(--colour-border-strong);
        font-family:        var(--font-family-quote);
        color:              var(--colour-text-secondary);
    }

    /* What a section sets: outlined while pointed at, and while picked. */
    .tg-kind {
        display:        contents;
    }
    .tg-kind > :global(*) { cursor: pointer; }
    .tg-kind:hover > :global(*) {
        outline:        var(--border-width-sm) dashed var(--colour-border-focus);
        outline-offset: var(--border-width-md);
    }
    .tg-kind.is-picked > :global(*) {
        outline:        var(--border-width-md) solid var(--colour-border-focus);
        outline-offset: var(--border-width-md);
    }

    .tg-grow { flex: 1; min-width: 0; }

    .tg-row {
        display:     flex;
        flex-wrap:   wrap;
        align-items: center;
        gap:         var(--space-xs);
    }

    .tg-menu {
        padding:       var(--space-3xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-surface-raised);
        box-shadow:    var(--shadow-lg);
    }

    .tg-item {
        padding:       var(--space-3xs) var(--space-xs);
        border-radius: var(--radius-sm);
        font-size:     var(--font-size-sm);
    }

    .tg-item.is-hover     { background: var(--colour-state-hover); }
    .tg-item.is-selected  { background: var(--colour-state-selected); }
    .tg-item.is-highlight { background: var(--colour-state-highlight); }

    .tg-focus {
        padding:       var(--space-3xs) var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-focus);
        border-radius: var(--radius-sm);
        box-shadow:    var(--shadow-focus-ring);
        font-size:     var(--font-size-xs);
    }

    .tg-overlay {
        display:         flex;
        justify-content: center;
        padding:         var(--space-sm);
        border-radius:   var(--radius-md);
        background:      var(--colour-bg-overlay);
    }

    .tg-dialog {
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-surface-raised);
        box-shadow:    var(--shadow-md);
        font-size:     var(--font-size-xs);
    }

    .tg-bars {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-3xs);
        block-size:  4rem;
    }

    .tg-bar {
        flex:          1;
        border-start-start-radius: var(--radius-xs);
        border-start-end-radius:   var(--radius-xs);
        background:    var(--tg-bar);
    }

    .tg-scale {
        block-size:    0.75rem;
        border-radius: var(--radius-xs);
        background:    linear-gradient(to right, var(--colour-chart-low), var(--colour-chart-high));
    }

</style>
