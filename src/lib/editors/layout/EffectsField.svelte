<!-- A page's, a template's or a container's background effects
     (docs/editors/layout-editor/layout.md#background-effects): the window's own stack of them
     (`app/EffectStack.svelte`), each change a step of the layout's. A Page in a Web Template that
     sets none of its own draws its templates', the innermost that sets any, named as the level
     under it, as an area's background follows Preferences'. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import EffectStack from '#lib/app/EffectStack.svelte';
    import { asLayers, type EffectLayer } from '#lib/app/effect-layers.ts';
    import { pageTemplate } from '#lib/editors/sites/page-template.ts';
    import { findLayout, type Binding, type LayoutInfo } from './layouts.svelte.ts';
    import { chainOf } from './template-chain.ts';

    interface Props {
        widget:   LayoutInfo;
        label:    string;
        /** Its binding: a stack, or none set. */
        binding:  Binding | undefined;
        /** A component's, rather than the layout's own. */
        own?:     boolean;
        onchange: (b: Binding | undefined) => unknown;
    }

    let { widget, label, binding, own = false, onchange }: Props = $props();

    const value = $derived(binding?.kind === 'static' && binding.value != null ? asLayers(binding.value) : undefined);
    // A Page's own, over those of the innermost of its Web Templates that sets any.
    const template = $derived(own ? undefined : pageTemplate(widget));
    const under = $derived.by((): EffectLayer[] => {
        const set = template ? chainOf(template.key, findLayout).map((x) => findLayout(x.key)?.surface?.effects).find((b) => b) : undefined;
        return set?.kind === 'static' ? asLayers(set.value) : [];
    });

    function changed(next: EffectLayer[] | undefined) {
        onchange(next === undefined ? undefined : { kind: 'static', value: next });
    }

</script>

<div class="ef">
    <div class="ef-head">{label}</div>
    <EffectStack {value} {under} inherit={template ? t('Template') : undefined} what={own ? t('this component') : t('the page')} onchange={changed} />
</div>

<style>

    .ef {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ef-head {
        color:     var(--colour-text-secondary);
        font-size: var(--control-compact-font-size);
    }

</style>
