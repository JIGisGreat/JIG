<!-- The user's answer to a widget, as the conversation shows it
     (docs/editors/chat/widgets.md#answering): the widget above shows what was sent, so here it's a
     line naming it, with its versions. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import MessageVersions from './MessageVersions.svelte';
    import { chatWidgetLayout } from './chat-widgets.svelte.ts';
    import type { OpenChat } from './open-chat.svelte.ts';
    import type { ChatMessage } from './types.ts';

    interface Props {
        open:    OpenChat;
        message: ChatMessage;
        busy:    boolean;
    }

    let { open, message, busy }: Props = $props();

    const name = $derived.by(() => {
        const a = message.answer;
        const item = open.messages.find((m) => m.id === a?.message)?.widgets?.find((w) => w.id === a?.widget);
        return (a && item && chatWidgetLayout(open.id, a.message, item)?.name) || t('Widget');
    });

</script>

<div class="al-msg">
    <div class="al">
        <Icon icon="lucide:corner-left-up" size="0.8rem" colour="var(--colour-text-tertiary)" />
        <span translate="no">{t('Answered “{widget}”', { widget: name })}</span>
    </div>
    <MessageVersions {open} {message} {busy} />
</div>

<style>

    .al-msg {
        display:        flex;
        flex-direction: column;
        align-items:    flex-end;
        gap:            var(--space-3xs);
    }

    .al {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
    }

</style>
