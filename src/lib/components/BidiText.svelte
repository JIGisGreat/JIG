<!-- Text with its bidirectional controls shown rather than obeyed (`utils/bidi.ts`): each one a
     mark in the error colour naming its code, as the Text Editor marks a control character, so
     text a model or a file wrote reads in the order it's stored. For an approval's arguments and
     what a chat shows as plain text; `Markdown` marks its own. -->
<script lang="ts">

    import { bidiParts } from '#lib/utils/bidi.ts';
    import { tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        text: string;
    }

    let { text }: Props = $props();

    const parts = $derived(bidiParts(text));

</script>

{#each parts as part, i (i)}{#if typeof part === 'string'}{part}{:else}<span class="bidi-mark" role="img" aria-label={tip('Control character {code}', { code: part.code })} data-tooltip={tip('Control character {code}', { code: part.code })}>•</span>{/if}{/each}

<style>

    .bidi-mark {
        color:       var(--colour-feedback-error);
        font-weight: var(--font-weight-bold);
        cursor:      help;
    }

</style>
