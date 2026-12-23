<!-- Edit as Markdown's question (docs/editors/document-viewer.md#edit-as-markdown): what Markdown
     would leave out of a document, said before it's converted. Mounted once in the window, as
     it's asked from a Document Viewer or a File Browser (`edit-markdown.svelte.ts`). -->
<script lang="ts">

    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { baseName } from '../files/files.svelte.ts';
    import { leftOutLabel, markdownOf } from './as-markdown.ts';
    import { answerMarkdown, markdownAsk } from './edit-markdown.svelte.ts';

</script>

{#if markdownAsk.path}
    {@const path = markdownAsk.path}
    <ConfirmDialog
        open
        title={t('Edit “{name}” as Markdown?', { name: baseName(path) })}
        description={tip("It's converted to {markdown} beside it and opened in the Text Editor. Markdown keeps its headings, lists, quotes, tables, links and pictures, but not:", { markdown: baseName(markdownOf(path)) })}
        confirm_label={t('Edit as Markdown')}
        onconfirm={() => answerMarkdown(true)}
        oncancel={() => answerMarkdown(false)}
        onclose={() => answerMarkdown(false)}
    >
        <div class="eam-left" role="list">
            {#each markdownAsk.left as l (l.what)}
                <div class="eam-item" role="listitem">{leftOutLabel(l)}</div>
            {/each}
        </div>
    </ConfirmDialog>
{/if}

<style>

    .eam-left {
        display:              flex;
        flex-direction:       column;
        gap:                  var(--space-3xs);
        padding-inline-start: var(--space-md);
    }

    .eam-item { display: list-item; list-style: disc; }

</style>
