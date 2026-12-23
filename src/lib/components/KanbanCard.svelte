<script lang="ts" module>

    export interface KanbanCardData {
        id:           string;
        title:        string;
        description?: string;
        tags?:        string[];
        assignee?:    string;
        priority?:    'low' | 'medium' | 'high' | 'critical';
        due_date?:    string;
        /** Drawn before the title (an Iconify name), in its colour (a CSS colour). */
        icon?:        string;
        icon_colour?: string;
    }

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        card:           KanbanCardData;
        /** The drag data type it carries (KanbanColumn's `drag_type`). */
        drag_type?:     string;
        /** Dense UIs: smaller type and spacing. */
        compact?:       boolean;
        selected?:      boolean;
        /** Finished or set aside: drawn faded, the title struck through. */
        muted?:         boolean;
        /** A small line above the title (where it belongs). */
        context?:       string;
        assignee_icon?: string;
        due_tone?:      'normal' | 'warning' | 'error';
        /** Before the title, such as a check box. */
        leading?:       Snippet;
        /** At the card's top right, such as a Run button. */
        actions?:       Snippet;
        ondragstart?:   (id: string) => void;
        onclick?:       (e: MouseEvent) => void;
        ondblclick?:    (e: MouseEvent) => void;
        oncontextmenu?: (e: MouseEvent) => void;
    }

    let {
        card,
        drag_type     = 'text/plain',
        compact       = false,
        selected      = false,
        muted         = false,
        context,
        assignee_icon = 'lucide:user',
        due_tone      = 'normal',
        leading,
        actions,
        ondragstart,
        onclick,
        ondblclick,
        oncontextmenu,
    }: Props = $props();

    const priority_colour: Record<string, string> = {
        low:      'var(--colour-feedback-success)',
        medium:   'var(--colour-feedback-info)',
        high:     'var(--colour-feedback-warning)',
        critical: 'var(--colour-feedback-error)',
    };

    /** The priority's name, as the Tasks editor's choices show it (read as it's drawn). */
    const priority_label: Record<string, () => string> = {
        low:      () => t('Low'),
        medium:   () => t('Medium'),
        high:     () => t('High'),
        critical: () => t('Critical')
    };

    const priority_icon: Record<string, string> = {
        low:      'lucide:arrow-down',
        medium:   'lucide:minus',
        high:     'lucide:arrow-up',
        critical: 'lucide:flame',
    };

</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<div
    class="kc-root"
    class:kc-compact={compact}
    class:kc-selected={selected}
    class:kc-muted={muted}
    draggable="true"
    ondragstart={(e) => {
        e.dataTransfer?.setData(drag_type, card.id);
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
        ondragstart?.(card.id);
    }}
    {onclick}
    {ondblclick}
    {oncontextmenu}
    role="listitem"
>
    {#if card.priority || actions}
        <div class="kc-top">
            {#if card.priority}
                <div class="kc-priority" style="--kc-pc: {priority_colour[card.priority]};">
                    <Icon icon={priority_icon[card.priority]} size="0.75rem" colour="var(--kc-pc)" />
                    <div>{priority_label[card.priority]()}</div>
                </div>
            {/if}
            {#if actions}
                <div class="kc-actions">{@render actions()}</div>
            {/if}
        </div>
    {/if}

    {#if context}
        <div class="kc-context">{context}</div>
    {/if}

    <div class="kc-heading">
        {@render leading?.()}
        {#if card.icon}
            <div class="kc-icon"><Icon icon={card.icon} size="0.85rem" colour={card.icon_colour ?? 'currentColor'} /></div>
        {/if}
        <div class="kc-title">{card.title}</div>
    </div>

    {#if card.description}
        <div class="kc-desc">{card.description}</div>
    {/if}

    {#if card.tags?.length}
        <div class="kc-tags">
            {#each card.tags as tag}
                <div class="kc-tag">{tag}</div>
            {/each}
        </div>
    {/if}

    {#if card.assignee || card.due_date}
        <div class="kc-footer">
            {#if card.assignee}
                <div class="kc-assignee">
                    <Icon icon={assignee_icon} size="0.75rem" colour="currentColor" />
                    {card.assignee}
                </div>
            {/if}
            {#if card.due_date}
                <div class="kc-due kc-due-{due_tone}">
                    <Icon icon="lucide:calendar" size="0.75rem" colour="currentColor" />
                    {card.due_date}
                </div>
            {/if}
        </div>
    {/if}
</div>

<!--

# KanbanCard

A card for a KanbanColumn: dragged between columns by its id (`drag_type`). `compact` for dense
editors, with `leading` (a check box) and `actions` (buttons) snippets; a card's `icon` is drawn
before its title.

-->

<style>

    .kc-root {
        background:    var(--colour-bg-surface);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        padding:       var(--space-sm);
        cursor:        grab;
        display:       flex;
        flex-direction: column;
        gap:           var(--space-2xs);
        transition:    box-shadow var(--duration-fast) var(--ease-out),
                       transform  var(--duration-fast) var(--ease-out);
        user-select:   none;
    }

    .kc-root:hover {
        box-shadow: var(--shadow-md);
    }

    .kc-root:active {
        cursor:    grabbing;
        transform: scale(1.02);
        box-shadow: var(--shadow-md);
    }

    .kc-selected {
        border-color: var(--colour-primary);
        box-shadow:   0 0 0 1px var(--colour-primary);
    }

    .kc-muted { opacity: 0.65; }
    .kc-muted .kc-title { text-decoration: line-through; color: var(--colour-text-secondary); }

    .kc-top {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
    }

    .kc-actions {
        display:     flex;
        margin-inline-start: auto;
    }

    .kc-priority {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        font-size:   var(--font-size-2xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--kc-pc);
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .kc-icon {
        display:     flex;
        flex-shrink: 0;
        margin-top:  0.1em;
        color:       var(--colour-text-secondary);
    }

    .kc-context {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-size:     var(--font-size-2xs);
        color:         var(--colour-text-tertiary);
    }

    .kc-heading {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-xs);
    }

    .kc-title {
        flex:        1;
        min-width:   0;
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
        line-height: 1.4;
        overflow-wrap: anywhere;
    }

    .kc-desc {
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-secondary);
        margin:        0;
        overflow:      hidden;
        display:       -webkit-box;
        -webkit-box-orient: vertical;
        -webkit-line-clamp: 2;
        line-clamp:    2;
    }

    .kc-tags {
        display:  flex;
        flex-wrap: wrap;
        gap:      var(--space-2xs);
    }

    .kc-tag {
        font-size:     var(--font-size-2xs);
        color:         var(--colour-text-secondary);
        background:    var(--colour-bg-base);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-pill);
        padding:       1px var(--space-xs);
    }

    .kc-footer {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-sm);
        margin-top:  var(--space-2xs);
    }

    .kc-assignee,
    .kc-due {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
    }

    .kc-due-warning { color: var(--colour-feedback-warning); }
    .kc-due-error   { color: var(--colour-feedback-error); }

    /* Compact */

    .kc-compact {
        padding:       var(--space-xs);
        border-radius: var(--radius-md);
        gap:           var(--space-3xs);
    }

    .kc-compact .kc-title  { font-size: var(--font-size-xs); font-weight: var(--font-weight-medium); }
    .kc-compact .kc-footer { margin-top: 0; gap: var(--space-xs); }
    .kc-compact .kc-desc,
    .kc-compact .kc-assignee,
    .kc-compact .kc-due    { font-size: var(--font-size-2xs); }

</style>
