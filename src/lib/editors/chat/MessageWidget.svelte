<!-- A widget a message shows (docs/editors/chat/widgets.md), under the reply's text: drawn as
     on a dashboard, at its width in a dashboard's cells (no wider than the message) and as tall as
     what it shows. Its controls and runs are the message's, for the session. An event it marks
     answers the agent (docs/editors/chat/widgets.md#answering); answered, it shows what was sent,
     greyed and locked, until Edit opens it to send again as a new version. Its right-click and
     corner menu keep one an agent made as a widget of the user's
     (docs/editors/chat/widgets.md#keeping-one). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { layouts, loadLayouts } from '#lib/editors/layout/layouts.svelte.ts';
    import WidgetView from '#lib/editors/layout/WidgetView.svelte';
    import { answerFrom, chatWidgetInstance, chatWidgetLayout, controlsOf, outputsOf, restoreControls, widgetWidth } from './chat-widgets.svelte.ts';
    import { answerWidget } from './chats.svelte.ts';
    import type { OpenChat } from './open-chat.svelte.ts';
    import type { ChatMessage, ChatWidget } from './types.ts';
    import { chatWidgetItems } from './widget-menu.ts';

    interface Props {
        open:    OpenChat;
        message: string;
        item:    ChatWidget;
        /** The user's latest answer to it on the branch shown. */
        answer?: ChatMessage;
        /** A turn is running: an answer would be refused. */
        busy:    boolean;
    }

    let { open, message, item, answer, busy }: Props = $props();
    // svelte-ignore state_referenced_locally
    const chat = open.id;

    // svelte-ignore state_referenced_locally
    if ((item.widget || item.kept) && !layouts.loaded) void loadLayouts();

    const def = $derived(chatWidgetLayout(chat, message, item));
    const shown = $derived(def?.type === 'widget' ? def : undefined);
    // svelte-ignore state_referenced_locally
    const inst = chatWidgetInstance(chat, message, item);

    // Opened by Edit to answer again; shown answered, what was sent.
    let editing = $state(false);
    const locked = $derived(!!answer && !editing);
    $effect(() => {
        const kept = answer?.answer?.controls;
        if (kept) untrack(() => restoreControls(inst.scope, kept));
    });

    function cancel() {
        editing = false;
        if (answer?.answer) restoreControls(inst.scope, answer.answer.controls);
    }

    let sending = false;
    async function send(event: string) {
        if (locked || sending) return;
        sending = true;
        const edit = answer?.id;
        const body = { event, values: outputsOf(inst), controls: controlsOf(inst.scope), ...(edit ? { edit } : {}) };
        if (await answerWidget(open, message, item.id, body)) editing = false;
        sending = false;
    }

    $effect(() => answerFrom(inst, (event) => void send(event)));

    const items = () => chatWidgetItems(chat, message, item);

    // A wall display offers none of its items (`chatWidgetItems`): the area's own menu is right-clicked.
    function menu(e: MouseEvent) {
        if (onWall()) return;
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, items(), shown?.name);
    }

</script>

{#if shown}
    <div class="mw" class:is-locked={locked} style:inline-size={widgetWidth(shown)} oncontextmenu={menu} role="group" aria-label={shown.name}>
        {#if !onWall()}
            <div class="mw-corner">
                <MenuButton size="xs" compact icon="lucide:ellipsis" aria_label={t('Widget')} tooltip={tip('Keep it as a widget, or open it')} heading={shown.name} {items} />
            </div>
        {/if}
        <div class="mw-body" inert={locked}>
            <WidgetView {inst} />
        </div>
        {#if locked}
            <div class="mw-foot">
                <span>{t('Answered: {event}', { event: shown.events?.find((e) => e.id === answer?.answer?.event)?.name ?? '' })}</span>
                <Button size="xs" compact variant="ghost" icon="lucide:pencil" tooltip={tip('Change your answer and send it again, as a new version')} disabled={busy} onclick={() => (editing = true)}>{t('Edit')}</Button>
            </div>
        {:else if answer}
            <div class="mw-foot">
                <span>{t('Send it again to answer anew; the old answer is kept beside it.')}</span>
                <Button size="xs" compact variant="ghost" onclick={cancel}>{t('Cancel')}</Button>
            </div>
        {/if}
    </div>
{:else if item.widget && !layouts.loaded}
    <div class="mw-muted">{t('Loading…')}</div>
{:else}
    <div class="mw-note">{def ? t('“{name}” isn’t a widget.', { name: def.name }) : t('The widget is missing.')}</div>
{/if}

<style>

    .mw {
        position:       relative;
        display:        flex;
        flex-direction: column;
        max-inline-size: 100%;
        margin-block:   var(--space-xs) 0;
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        overflow:       hidden;
    }

    /* Shown while the pointer's over it or a key's in it, over the widget's corner. */
    .mw-corner {
        position:           absolute;
        inset-block-start:  var(--space-2xs);
        inset-inline-end:   var(--space-2xs);
        z-index:            1;
        opacity:            0;
        border-radius:      var(--radius-sm);
        background:         var(--colour-bg-surface-raised);
    }

    .mw:hover .mw-corner, .mw:focus-within .mw-corner { opacity: 1; }
    @media (hover: none) { .mw-corner { opacity: 1; } }

    .mw-body {
        display:        flex;
        flex-direction: column;
        flex:           1 0 auto;
    }

    /* Answered: what was sent, greyed and out of reach until Edit. */
    .mw.is-locked .mw-body { opacity: 0.6; filter: grayscale(1); }

    .mw-foot {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        border-block-start: var(--border-width-sm) solid var(--colour-border-default);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
    }

    .mw-foot span { flex: 1; }

    .mw-muted {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

    .mw-note {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        font-size:     var(--font-size-xs);
    }

</style>
