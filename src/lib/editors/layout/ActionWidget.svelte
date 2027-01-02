<!-- A widget's controls that act or step (./action-controls.ts): the Button, Icon Button, Button
     Group and Split Button, each firing Press, the last two holding the label pressed; and the
     Stepper and Pagination, each holding a number and firing Change. A button's Colour goes over
     the design system's, as its Danger style colours one. A Button's or Icon Button's Link
     (./site-links.ts): on a published page it's a link drawn as the button; in the app a web
     address opens in a new tab as it's pressed, and a page of a site does nothing. A Theme Switch
     on a published page is a button the site's script switches sides with
     (engine/jig/sites/sides.js), there only on a site drawn on both; in the app it shows the
     Layout Editor the other side (./side-preview.svelte.ts). A Language Switcher is
     ./LanguageSwitch.svelte. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ButtonGroup from '#lib/components/ButtonGroup.svelte';
    import Pagination from '#lib/components/Pagination.svelte';
    import SplitButton from '#lib/components/SplitButton.svelte';
    import Stepper from '#lib/components/Stepper.svelte';
    import { fillColour } from './colours.ts';
    import LanguageSwitch from './LanguageSwitch.svelte';
    import { labelItems } from './display-items.ts';
    import { listOf, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';
    import { placeOf, publishing, siteLink } from './site-links.ts';
    import { sidePreview } from './side-preview.svelte.ts';

    interface Props {
        inst: WidgetInstance;
        c:    LayoutComponent;
        /** How it looks, on its surface (./layout-style.ts). */
        surface?: string;
    }

    let { inst, c, surface }: Props = $props();

    const p = (id: string) => inst.prop(c, id);
    const str = (id: string) => String(p(id) ?? '');
    const whole = (v: unknown, fallback: number) => {
        const n = Math.round(Number(v));
        return Number.isFinite(n) && n >= 1 ? n : fallback;
    };

    type Size = 'xs' | 'sm' | 'md' | 'lg';
    type Variant = 'solid' | 'outline' | 'ghost';
    const size = $derived((['xs', 'sm', 'md', 'lg'].includes(str('size')) ? str('size') : 'sm') as Size);
    const variant = $derived((['solid', 'outline', 'ghost'].includes(str('variant')) ? str('variant') : 'solid') as Variant);
    const fill = $derived(fillColour(str('colour')));
    const coloured = $derived(c.type !== 'splitbutton' && str('colour') !== 'primary');

    const items = $derived(c.type === 'buttongroup' || c.type === 'splitbutton' || c.type === 'stepper' ? labelItems(listOf(p(c.type === 'stepper' ? 'steps' : 'options'))) : []);

    /** Where its Link goes: on a published page a link; in the app, opened as it's pressed. */
    const place = $derived(placeOf(inst.scope));
    const linked = $derived(c.type === 'button' || c.type === 'iconbutton' ? siteLink(p('link'), place) : { href: '', external: false });
    const href = $derived(place && linked.href ? linked.href : undefined);

    function pressed() {
        inst.fire(c, 'press');
        if (!place && linked.external) window.open(linked.href, '_blank', 'noopener,noreferrer');
    }

    /** What was pressed is its value, then Press fires. */
    function press(label: string) {
        inst.setControl(c.id, label);
        inst.fire(c, 'press');
    }

    function pick(n: number) {
        inst.setControl(c.id, n);
        inst.fire(c, 'change');
    }

    const current = $derived(whole(inst.control(c.id), 1));
    const pages = $derived(whole(p('pages'), 1));

</script>

<div class="aw" class:is-coloured={coloured} style="--aw-fill: {fill.fill}; --aw-on: {fill.on};">
    {#if c.type === 'button'}
        <Button {size} compact={size === 'sm'} width="full" {surface} {variant} icon={str('icon') || undefined} {href} external={linked.external} onclick={pressed}>{str('label')}</Button>
    {:else if c.type === 'iconbutton'}
        <div class="aw-hug">
            <Button {size} compact={size === 'sm'} {surface} {variant} icon={str('icon') || 'lucide:circle-dashed'} tooltip={str('label') || t('Press')} {href} external={linked.external} onclick={pressed} />
        </div>
    {:else if c.type === 'themeswitch'}
        {#if !place}
            <div class="aw-hug">
                <Button {size} compact={size === 'sm'} {surface} {variant} icon="lucide:sun-moon" tooltip={str('label') || t('Light or dark')} onclick={() => (sidePreview.dark = !sidePreview.dark)} />
            </div>
        {:else if publishing.both}
            <div class="aw-hug" data-jig-sides>
                <Button {size} compact={size === 'sm'} {surface} {variant} icon="lucide:sun-moon" tooltip={str('label') || t('Light or dark')} />
            </div>
        {/if}
    {:else if c.type === 'languageswitch'}
        <LanguageSwitch {inst} {c} />
    {:else if c.type === 'buttongroup'}
        <div class="aw-hug">
            <ButtonGroup attached={p('attached') !== false}>
                {#each items as item, i (i)}
                    <Button {size} compact={size === 'sm'} {surface} {variant} icon={item.icon} onclick={() => press(item.label)}>{item.label}</Button>
                {/each}
            </ButtonGroup>
        </div>
    {:else if c.type === 'splitbutton'}
        <div class="aw-hug">
            <SplitButton
                compact
                label={str('label')}
                prefix_icon={str('icon') || undefined}
                {variant}
                items={items.map((item) => ({ label: item.label, icon: item.icon, onclick: () => press(item.label) }))}
                onclick={() => press(str('label'))}
            />
        </div>
    {:else if c.type === 'stepper'}
        <Stepper
            steps={items.map((item, i) => ({
                label: item.label,
                description: item.description,
                step_name: p('numbered') ? t('Step {n}', { n: i + 1 }) : undefined,
                status: i + 1 < current ? 'completed' : i + 1 === current ? 'current' : 'pending'
            }))}
            onpick={(i) => pick(i + 1)}
        />
    {:else if c.type === 'pagination'}
        <Pagination compact round={!!p('round')} total_pages={pages} page={Math.min(current, pages)} onchange={pick} />
    {/if}
</div>

<style>

    /* What it draws fills its box (./WidgetNode.svelte); those of a few buttons keep their own
       width inside it, at its start. */
    .aw {
        display:        flex;
        flex-direction: column;
        min-width:      0;
    }

    .aw > :global(*) { flex: 1 1 auto; }

    .aw-hug { display: flex; }

    .is-coloured :global(.btn-solid) {
        background-color: var(--aw-fill);
        border-color:     var(--aw-fill);
        --btn-text:       var(--aw-on);
        color:            var(--aw-on);
    }

    .is-coloured :global(.btn-solid:not(:disabled):hover) { background-color: var(--aw-fill); border-color: var(--aw-fill); filter: brightness(1.1); }
    .is-coloured :global(.btn-outline) { border-color: var(--aw-fill); --btn-text: var(--aw-fill); color: var(--aw-fill); }
    .is-coloured :global(.btn-ghost) { --btn-text: var(--aw-fill); color: var(--aw-fill); }

</style>
