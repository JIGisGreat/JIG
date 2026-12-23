<!-- A message's versions, `‹ 2 / 3 ›` (docs/editors/chat/chat-editor.md#branches): an edit or a
     regenerated reply is one beside the old, and the arrows show another, with what followed it
     when it was last shown (`showVersion`, an undo step). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { showVersion, type ChatMessage } from './chats.svelte.ts';
    import type { OpenChat } from './open-chat.svelte.ts';

    interface Props {
        open:    OpenChat;
        message: ChatMessage;
        busy:    boolean;
    }

    let { open, message, busy }: Props = $props();

    const versions = $derived(message.versions ?? []);
    const at = $derived(versions.indexOf(message.branch ?? ''));

</script>

{#if versions.length > 1 && at >= 0}
    <div class="ce-versions">
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-left" aria_label={t('Previous version')} tooltip={tip('Previous version')}
            disabled={busy || at === 0} onclick={() => void showVersion(open, versions[at - 1])} />
        <div class="ce-versions-count">{t('{n} / {all}', { n: at + 1, all: versions.length })}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:chevron-right" aria_label={t('Next version')} tooltip={tip('Next version')}
            disabled={busy || at === versions.length - 1} onclick={() => void showVersion(open, versions[at + 1])} />
    </div>
{/if}

<style>

    .ce-versions {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
    }

    .ce-versions-count {
        color:                var(--colour-text-secondary);
        font-size:            var(--font-size-xs);
        font-variant-numeric: tabular-nums;
    }

</style>
