<!-- The Layout tab's Page Size (docs/editors/layout-editor/pages.md#placing-on-a-page), for a
     layout that isn't a widget: one of the sizes offered, Custom, typed in pixels, or None, a
     layout that flows, each change an undo step (a number dragged or typed is one once it settles).
     -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import { MAX_PAGE, PAGE_SIZES, sizeId } from './page-geometry.ts';
    import { setPageSize } from './place-edits.ts';
    import type { LayoutInfo } from './layouts.svelte.ts';

    interface Props {
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    const names: Record<string, () => string> = {
        'a4': () => t('A4'),
        'a4-landscape': () => t('A4 Landscape'),
        'letter': () => t('Letter'),
        'letter-landscape': () => t('Letter Landscape'),
        'slides-16-9': () => t('Slides 16:9'),
        'slides-4-3': () => t('Slides 4:3')
    };

    const options = $derived([
        // A Document Template is always a page of a size, as the pages based on it are.
        ...(widget.type === 'page_template' ? [] : [{ value: 'none', label: t('None: it flows') }]),
        ...PAGE_SIZES.map((p) => ({ value: p.id, label: t('{name} ({w} × {h})', { name: names[p.id](), w: p.size.w, h: p.size.h }) })),
        { value: 'custom', label: t('Custom') }
    ]);

    function choose(id: string) {
        if (id === sizeId(widget.page)) return;
        if (id === 'custom') setPageSize(widget, widget.page ?? { w: 800, h: 600 });
        else setPageSize(widget, PAGE_SIZES.find((p) => p.id === id)?.size ?? null);
    }

    function set(k: 'w' | 'h', v: number) {
        if (!widget.page) return;
        const n = Math.max(1, Math.min(MAX_PAGE, Math.round(v)));
        if (n !== widget.page[k]) setPageSize(widget, { ...widget.page, [k]: n }, true);
    }

</script>

<div class="ps-section">{t('Page Size')}</div>
<div class="ps-muted">{widget.type === 'page_template' ? t('In pixels, 96 to the inch: the size of the pages based on it.') : t('In pixels, 96 to the inch. Without a size, it flows, and nothing on it has a place.')}</div>
<Select compact label={t('Size')} {options} value={sizeId(widget.page)} onchange={(o) => o && choose(o.value)} />
{#if widget.page}
    <div class="ps-size">
        <NumberField compact integer label={t('Width')} min={1} max={MAX_PAGE} soft_max={2000} value={widget.page.w} onchange={(v) => set('w', v)} />
        <NumberField compact integer label={t('Height')} min={1} max={MAX_PAGE} soft_max={2000} value={widget.page.h} onchange={(v) => set('h', v)} />
    </div>
{/if}

<style>

    .ps-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .ps-muted { color: var(--colour-text-tertiary); }

    .ps-size {
        display:               grid;
        grid-template-columns: 1fr 1fr;
        gap:                   var(--space-2xs);
    }

</style>
