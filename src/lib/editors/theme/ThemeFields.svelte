<!-- The Theme Editor's sidebar (docs/editors/theme-editor.md#the-sidebar): what a theme sets, in
     sections that close, kept open per area and drawn only while open: the palettes, the colours on
     the side shown, each kind of control's colours and roundness, and the tokens. A section picked
     in the gallery is scrolled to. A built-in theme's are read only, with Duplicate to make one to
     change. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Select from '#lib/components/Select.svelte';
    import { paletteName } from '#lib/app/appearance.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import ColourValue from './ColourValue.svelte';
    import TokenValue from './TokenValue.svelte';
    import { tick } from 'svelte';
    import { COLOUR_GROUPS, CONTROL_GROUPS, ROLES, TOKEN_GROUPS, type FieldGroup } from './theme-fields.ts';
    import { DEFAULT_PALETTES, SHADES, paletteShade } from './theme-keys.ts';
    import type { ThemeView } from './theme-view.svelte.ts';

    interface Props {
        view:    ThemeView;
        onduplicate: () => void;
    }

    let { view, onduplicate }: Props = $props();

    const name = (p: string) => (p === 'neutral' ? t('Neutral') : paletteName(p));
    const palettes = $derived(SHADES.map((p) => ({ value: p, label: name(p), icon: 'lucide:circle', icon_colour: paletteShade(p, 500) })));

    const open = (id: string) => view.space.open.includes(id);
    function toggle(id: string, now: boolean) {
        view.space.open = now ? [...view.space.open.filter((x) => x !== id), id] : view.space.open.filter((x) => x !== id);
    }

    /** How many of a group's keys the theme sets, for its title: a kind's roundness is a token. */
    function count(group: FieldGroup, section: 'light' | 'dark' | 'tokens'): number {
        return group.fields.filter((f) => view.value(f.token ? 'tokens' : section, f.key) !== undefined).length;
    }

    let element = $state<HTMLElement>();

    /** The sidebar's own scroller: scrollIntoView would scroll the area too, its header with it. */
    function scroller(from: HTMLElement): HTMLElement | null {
        for (let el = from.parentElement; el; el = el.parentElement)
            if (/(auto|scroll)/.test(getComputedStyle(el).overflowY)) return el;
        return null;
    }

    // A section picked in the gallery: scrolled to once it has opened.
    $effect(() => {
        const id = view.picked?.group;
        if (!id || !element) return;
        const root = element;
        void tick().then(() => {
            const group = root.querySelector<HTMLElement>(`[data-group="${id}"]`);
            const box = group && scroller(group);
            if (!group || !box) return;
            const top = box.scrollTop + group.getBoundingClientRect().top - box.getBoundingClientRect().top;
            box.scrollTo({ top, behavior: 'smooth' });
        });
    });

    const titled = (title: string, n: number) => (n ? `${title} (${n})` : title);
    const side_word = $derived(view.side === 'light' ? t('light side') : t('dark side'));

</script>

<div class="tf" bind:this={element}>
    {#if view.theme?.built_in}
        <div class="tf-note">
            <span>{t('JIG’s own themes are read only.')}</span>
            <Button size="xs" compact variant="outline" icon="lucide:copy" tooltip={tip('A copy to change, shown here')} onclick={onduplicate}>{t('Duplicate')}</Button>
        </div>
    {/if}

    <CollapsibleSection compact title={titled(t('Palettes'), ROLES.filter((r) => view.value('palettes', r.key) !== undefined).length)}
        description={tip('The palette each role’s shades are drawn from: a colour given as a role’s shade follows it.')}
        open={open('palettes')} ontoggle={(o) => toggle('palettes', o)}>
        <div class="tf-fields">
            {#each ROLES as role (role.key)}
                {@const set = view.value('palettes', role.key) as string | undefined}
                <div class="tf-palette" class:is-set={set !== undefined} data-key={role.key}>
                    <span class="tf-label">{role.label()}</span>
                    <div class="tf-select">
                        <Select compact aria_label={t('{what}: palette', { what: role.label() })} disabled={view.readonly}
                            options={palettes} value={set ?? DEFAULT_PALETTES[role.key]}
                            onchange={(o) => o && view.set('palettes', role.key, o.value, role.label())} />
                    </div>
                    <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" disabled={view.readonly || set === undefined}
                        aria_label={t('Reset {what}', { what: role.label() })} tooltip={tip('Back to JIG Default’s')}
                        onclick={() => void view.reset('palettes', role.key, role.label())} />
                </div>
            {/each}
        </div>
    </CollapsibleSection>

    {#each COLOUR_GROUPS as group (group.id)}
        <div data-group={group.id}>
            <CollapsibleSection compact title={titled(group.title(), count(group, view.side))}
                description={tip('On the {side}; the header switches sides.', { side: side_word })}
                open={open(group.id)} ontoggle={(o) => toggle(group.id, o)}>
                {#if open(group.id)}
                    <div class="tf-fields">
                        {#each group.fields as field (field.key)}
                            <ColourValue {view} {field} />
                        {/each}
                    </div>
                {/if}
            </CollapsibleSection>
        </div>
    {/each}

    {#each CONTROL_GROUPS as group (group.id)}
        <div data-group={group.id}>
            <CollapsibleSection compact title={titled(group.title(), count(group, view.side))}
                description={tip('A kind of control’s colours, on the {side}, and its roundness; click one in the gallery to come here.', { side: side_word })}
                open={open(group.id)} ontoggle={(o) => toggle(group.id, o)}>
                {#if open(group.id)}
                    <div class="tf-fields">
                        {#each group.fields as field (field.key)}
                            {#if field.token}
                                <TokenValue {view} {field} />
                            {:else}
                                <ColourValue {view} {field} />
                            {/if}
                        {/each}
                    </div>
                {/if}
            </CollapsibleSection>
        </div>
    {/each}

    {#each TOKEN_GROUPS as group (group.id)}
        <div data-group={group.id}>
            <CollapsibleSection compact title={titled(group.title(), count(group, 'tokens'))}
                description={tip('The same on both sides.')}
                open={open(group.id)} ontoggle={(o) => toggle(group.id, o)}>
                {#if open(group.id)}
                    <div class="tf-fields">
                        {#each group.fields as field (field.key)}
                            <TokenValue {view} {field} />
                        {/each}
                    </div>
                {/if}
            </CollapsibleSection>
        </div>
    {/each}
</div>

<style>

    .tf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .tf-note {
        display:        flex;
        align-items:    center;
        flex-wrap:      wrap;
        gap:            var(--space-2xs);
        padding:        var(--space-2xs);
        border-radius:  var(--radius-sm);
        background:     var(--colour-feedback-info-subtle);
        color:          var(--colour-feedback-info-text);
        font-size:      var(--font-size-xs);
    }

    .tf-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .tf-palette {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .tf-label {
        flex:      0 0 6rem;
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    .tf-palette.is-set .tf-label {
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .tf-select {
        flex:      1;
        min-width: 0;
    }

</style>
