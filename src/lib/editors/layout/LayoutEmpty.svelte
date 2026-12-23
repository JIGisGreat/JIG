<!-- What the Layout Editor's canvas shows when it has no layout to draw: the layouts to choose
     from, and New Widget, New Layout, New Document Template, New Page and New Web Template. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { layoutIcon, layouts } from './layouts.svelte.ts';
    import type { LayoutType } from './layout-types.ts';

    interface Props {
        /** The layout asked for is gone. */
        gone: boolean;
        onshow: (key: string) => void;
        onadd: (type: LayoutType) => void;
    }

    let { gone, onshow, onadd }: Props = $props();

</script>

<div class="we-empty">
    <Icon icon="lucide:app-window" size="2rem" colour="var(--colour-text-tertiary)" />
    <div>{gone ? t('That layout is gone.') : t('Choose a layout to edit.')}</div>
    {#if layouts.list.length}
        <div class="we-choose">
            {#each layouts.list as w (w.id)}
                <Button size="sm" variant="ghost" icon={layoutIcon(w)} onclick={() => onshow(w.key)}>{w.name}</Button>
            {/each}
        </div>
    {:else if layouts.loaded}
        <div class="we-hint">{t('A widget is a small interface of your own for a dashboard: text, stats, tables and controls, showing and running workflows.')}</div>
    {/if}
    <div class="we-choose">
        <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => onadd('widget')}>{t('New Widget')}</Button>
        <Button size="sm" variant="outline" icon="lucide:presentation" onclick={() => onadd('layout')}>{t('New Layout')}</Button>
        <Button size="sm" variant="outline" icon="lucide:panels-top-left" onclick={() => onadd('page_template')}>{t('New Document Template')}</Button>
        <Button size="sm" variant="outline" icon="lucide:file" onclick={() => onadd('page')}>{t('New Page')}</Button>
        <Button size="sm" variant="outline" icon="lucide:layout-template" onclick={() => onadd('web_template')}>{t('New Web Template')}</Button>
    </div>
</div>

<style>

    .we-empty {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        max-width:       28rem;
        margin:          0 auto;
        padding:         var(--space-md);
        text-align:      center;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

    .we-hint { color: var(--colour-text-tertiary); }

    .we-choose {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: center;
        gap:             var(--space-2xs);
    }

</style>
