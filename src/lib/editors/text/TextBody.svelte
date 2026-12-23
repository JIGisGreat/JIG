<!-- The Text Editor's body: the open text in a CodeEditor, highlighted by the file's kind, a
     Markdown text in the area's mode (`modes.ts`): Source, Live Preview, or Reading, rendered by
     `Markdown`; a Fountain script highlighted (`fountain-source.ts`), laid out as a script
     (`fountain-live.ts`) or in Reading its pages (`ScreenplayPages`), its names and headings
     completed (`fountain-complete.ts`); and a banner when the
     file was changed or deleted elsewhere. With no text open, New and Open. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CodeEditor from '#lib/components/CodeEditor.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import ScreenplayPages from './ScreenplayPages.svelte';
    import { viewFor } from '#lib/app/interface.svelte.ts';
    import { picturesBeside } from '#lib/app/picture-urls.ts';
    import { parent } from '../files/files.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import type { Extension } from '@codemirror/state';
    import { isFountain, shownMode } from './modes.ts';
    import type { Text } from './texts.svelte.ts';
    import type { TextOutline } from './text-outline.svelte.ts';

    interface Props {
        area:   AreaLeaf;
        text:   Text | undefined;
        /** The area's outline, which follows the view and goes to its entries. */
        outline: TextOutline;
        onsave: () => void;
        onnew:  () => void;
        onopen: () => void;
    }

    let { area, text, outline, onsave, onnew, onopen }: Props = $props();

    const view = $derived(viewFor(area));
    const mode = $derived(shownMode(area, text?.name));
    /** Pictures shown from the engine, a relative one from the text's folder. */
    const pictures = $derived(picturesBeside(text?.path ? parent(text.path) : null));

    /** A Fountain script's Source and Live Preview, loaded with the first one shown. */
    const fountain = $derived(isFountain(text?.name));
    let fountain_modes: { source: Extension; live: Extension; complete: Extension } | null = $state.raw(null);
    $effect(() => {
        if (fountain && !fountain_modes) {
            void Promise.all([import('./fountain-source.ts'), import('./fountain-live.ts'), import('./fountain-complete.ts')]).then(([s, l, c]) => (fountain_modes = { source: s.fountainSource(), live: l.fountainLive(), complete: c.fountainCompletion() }));
        }
    });

    /** What the CodeEditor's given: the outline's following, and a script's modes and its
        completion (`fountain-complete.ts`). */
    const script_extensions = $derived.by((): Extension => {
        const m = fountain_modes;
        return fountain && m ? [mode === 'live' ? m.live : m.source, m.complete] : [];
    });
    const extensions = $derived([outline.extension, script_extensions]);

    $effect(() => outline.shown(mode));

    let pages: ScreenplayPages | undefined = $state();
    $effect(() => {
        outline.script = pages ?? null;
    });

    // Reading shows the text at once, then follows what another area types once typing pauses:
    // drawing a long text again on every key made typing lag (half a second a key in 440 KB).
    let reading = $state('');
    let read_key: string | null = null;
    // Before what's drawn, so Reading's first draw has the text.
    $effect.pre(() => {
        if (!text || mode !== 'reading') {
            read_key = null;
            return;
        }
        const source = text.content;
        if (read_key !== text.key) {
            read_key = text.key;
            reading = source;
            return;
        }
        const timer = setTimeout(() => (reading = source), 200);
        return () => clearTimeout(timer);
    });

</script>

<div class="te-main">
    {#if text}
        {#if text.deleted}
            <div class="te-banner">
                <Icon icon="lucide:triangle-alert" size="0.9rem" colour="currentColor" />
                <div>{t('The file was deleted or moved by {who}. Save to write it again.', { who: text.deleted })}</div>
                <Button size="xs" compact variant="ghost" onclick={onsave}>{t('Save')}</Button>
            </div>
        {:else if text.changedElsewhere}
            <div class="te-banner">
                <Icon icon="lucide:triangle-alert" size="0.9rem" colour="currentColor" />
                <div>{t('The file was changed by {who}. Saving replaces that version.', { who: text.changedElsewhere })}</div>
                <Button size="xs" compact variant="ghost" onclick={() => void text.reload()}>{t('Reload')}</Button>
            </div>
        {/if}
        <div class="te-code">
            <!-- Kept while Reading, hidden, so going back keeps the cursor and the undo history. -->
            <div class="te-source" class:is-hidden={mode === 'reading'}>
                {#key text.key}
                    <CodeEditor
                        bind:value={text.content}
                        language={text.name}
                        live={mode === 'live'}
                        resolve={pictures}
                        {extensions}
                        wrap={!!view.wrap}
                        line_numbers={!!view.line_numbers}
                        aria_label={text.name}
                        {onsave}
                    />
                {/key}
            </div>
            {#if mode === 'reading'}
                <div class="te-reading" class:is-script={fountain} role="region" aria-label={t('Reading')} {@attach outline.reading}>
                    {#if fountain}
                        <ScreenplayPages bind:this={pages} source={reading} numbered={!!view.scene_numbers} />
                    {:else}
                        <div class="te-page">
                            <Markdown source={reading} resolve={pictures} />
                        </div>
                    {/if}
                </div>
            {/if}
        </div>
    {:else}
        <div class="te-empty">
            <Icon icon="lucide:file-text" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{t('No text open.')}</div>
            <div class="te-buttons">
                <Button size="sm" variant="outline" icon="lucide:file-plus" onclick={onnew}>{t('New')}</Button>
                <Button size="sm" variant="outline" icon="lucide:folder-open" onclick={onopen}>{t('Open…')}</Button>
            </div>
            <div class="te-hint">{t('Or double-click a text file in a File Browser, or drop one here.')}</div>
        </div>
    {/if}
</div>

<style>

    .te-main {
        /* A Markdown page's column and room, Reading's and Live Preview's alike
           (`components/markdown-live.ts` reads them). */
        --page-width:       48rem;
        --page-pad-block:   var(--space-md);
        --page-pad-inline:  var(--space-lg);

        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .te-code {
        position: relative;
        display:  flex;
        flex:     1;
        min-height: 0;
    }

    /* The CodeEditor fills its positioned container. */
    .te-source,
    .te-reading {
        position:  relative;
        flex:      1;
        min-width: 0;
    }

    .te-source.is-hidden { display: none; }

    .te-reading {
        overflow-y: auto;
        padding:    var(--page-pad-block) var(--page-pad-inline);
    }

    /* A script's sheets on the PDF viewer's ground. */
    .te-reading.is-script { background: var(--colour-bg-subtle); }

    /* A line as long as reads well, as Obsidian's readable line length. */
    .te-page {
        max-inline-size: var(--page-width);
        margin-inline:   auto;
    }

    .te-banner {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-3xs) var(--space-sm);
        background:  var(--colour-feedback-warning-subtle);
        color:       var(--colour-feedback-warning-text);
        font-size:   var(--font-size-xs);
    }

    .te-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        margin:         var(--space-2xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
    }

    .te-buttons {
        display: flex;
        gap:     var(--space-xs);
    }

    .te-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
