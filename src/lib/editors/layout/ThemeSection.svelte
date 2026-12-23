<!-- The Layout tab's Theme, for a layout that isn't a widget
     (docs/editors/layout-editor/pages.md#its-theme): the theme it's drawn in, with Open, which
     shows it in the Theme Editor, and its side, Light or Dark, whatever the window's; each change
     an undo step. A Document Template may have none, and takes its page's; a Web Template or a
     Page too, and takes its site's, on the canvas as when it's published. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import { findTheme, themes } from '#lib/editors/theme/themes.svelte.ts';
    import { showTheme } from '#lib/editors/theme/theme-view.svelte.ts';
    import { DEFAULT_THEME_KEY } from './page-look.ts';
    import { updateLayout, type LayoutInfo } from './layouts.svelte.ts';

    interface Props {
        widget: LayoutInfo;
    }

    let { widget }: Props = $props();

    /** A template with none takes its page's (a Document Template) or its site's (a Web Template),
        and so does a Page; anything else with none is JIG Default. */
    const template = $derived(widget.type === 'page_template' || widget.type === 'web_template' || widget.type === 'page');
    const shown = $derived(widget.theme ?? (template ? '' : DEFAULT_THEME_KEY));

    const options = $derived([
        ...(template ? [{ value: '', label: widget.type === 'page_template' ? t('The Page’s') : t('The Site’s') }] : []),
        ...themes.list.map((x) => ({ value: x.key, label: x.name })),
        // One deleted keeps its place in the list until it's changed: it's drawn as JIG Default.
        ...(widget.theme && !findTheme(widget.theme) ? [{ value: widget.theme, label: t('Missing') }] : [])
    ]);

    const SIDES = $derived([{ value: 'light', label: t('Light') }, { value: 'dark', label: t('Dark') }]);

    function choose(key: string) {
        // JIG Default is what none draws, so it's kept as none, unless a template's none is its page's.
        const theme = !key || (key === DEFAULT_THEME_KEY && !template) ? null : key;
        if (theme !== (widget.theme ?? null)) void updateLayout(widget, { theme }, t('Change Theme'));
    }

</script>

<div class="th-section">{t('Theme')}</div>
<div class="th-muted">{t('What it’s drawn in, here, presenting and rendered, whatever the window’s theme.')}</div>
<div class="th-row">
    <Select compact label={t('Theme')} {options} value={shown} onchange={(o) => o && choose(o.value)} />
    <Button size="sm" variant="ghost" icon="lucide:external-link" aria_label={t('Open')} tooltip={tip('Open the theme in the Theme Editor')} disabled={!shown || !findTheme(shown)} onclick={() => void showTheme(findTheme(shown)?.key ?? shown)} />
</div>
{#if shown}
    <Select compact label={t('Side')} options={SIDES} value={widget.side ?? 'light'} onchange={(o) => o && o.value !== (widget.side ?? 'light') && void updateLayout(widget, { side: o.value }, t('Change Side'))} />
{/if}

<style>

    .th-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .th-muted { color: var(--colour-text-tertiary); }

    .th-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .th-row > :global(:first-child) { flex: 1; min-width: 0; }

</style>
