<!-- A note on a canvas (docs/editors/window/canvas-items.md#notes-on-a-canvas), Miro's sticky:
     Markdown on a card tinted with its colour, in the stack with the windows; or a text, its words
     in the colour at its size with no card (./text.svelte.ts). A press anywhere on it moves it, a
     double-click writes in it, its edges resize it while it's selected, and it grows to fit its
     text (a text is as wide as its words, too, until its sides set a width). Its links work; a
     press on one doesn't move it. Its outline and edges keep their size on screen through the
     plane's `--k`, one over the zoom. -->
<script lang="ts">

    import Markdown from '#lib/components/Markdown.svelte';
    import ResizeEdges, { type Edge } from './ResizeEdges.svelte';
    import type { CanvasNote } from '../layout.svelte.ts';
    import { growNote, isText, noteColour } from './notes.svelte.ts';
    import { fitText, TEXT_EDGES, TEXT_SIZE } from './text.svelte.ts';
    import { Presses } from './presses.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        note:      CanvasNote;
        u:         number;
        /** Its `z-index`, from the stack. */
        z:         number;
        selected:  boolean;
        /** Being written in. */
        editing:   boolean;
        onpress:   (e: PointerEvent) => void;
        onedge:    (e: PointerEvent, edge: Edge) => void;
        /** Pressed, but for a right-click, which leaves the stack for Order (4ab0). */
        onused:    () => void;
        onmenu:    (e: MouseEvent) => void;
        /** A double-click: write in it. */
        onedit:    () => void;
        /** Done writing, with what it says now. */
        onwritten: (text: string) => void;
    }

    let { note, u, z, selected, editing, onpress, onedge, onused, onmenu, onedit, onwritten }: Props = $props();

    const presses = new Presses();
    let height = $state(0);
    let width = $state(0);
    const text = $derived(isText(note));
    /** A text as wide as its words, not wrapped. */
    const auto = $derived(text && !note.fixed);

    // Its text taller than it is: a note keeps the height it needs, a text the size of its words.
    $effect(() => {
        if (text) fitText(note, width / u, height / u);
        else if (height && !editing) growNote(note, height / u);
    });

    function down(e: PointerEvent) {
        if (editing || e.button !== 0) return;
        if ((e.target as Element).closest('a, button')) return;
        if (presses.twice(e)) {
            e.preventDefault();
            e.stopPropagation();
            onedit();
        } else onpress(e);
    }

    /** The field fits its text as it's typed, so the card grows with it. */
    function fit(el: HTMLTextAreaElement) {
        el.style.height = 'auto';
        el.style.height = `${el.scrollHeight}px`;
        if (!auto) return;
        el.style.width = '0';
        el.style.width = `${el.scrollWidth}px`;
    }

    /** Done once for each time it's written in: Esc, then the blur as the field goes. */
    let done = false;

    function field(el: HTMLTextAreaElement) {
        done = false;
        fit(el);
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
    }

    function finish(el: HTMLTextAreaElement) {
        if (done) return;
        done = true;
        onwritten(el.value);
    }

</script>

<div
    class="cn"
    class:cn--text={text}
    class:cn--auto={auto}
    class:is-selected={selected}
    class:is-editing={editing}
    data-canvas-note={note.id}
    role="note"
    aria-label={text ? t('Text') : t('Note')}
    style:--note={noteColour(note)}
    style:--text-size={text ? `${(note.size ?? TEXT_SIZE) * u}px` : undefined}
    style:z-index={z}
    style:translate="{note.x * u}px {note.y * u}px"
    style:width={auto ? undefined : `${note.w * u}px`}
    style:min-height={text ? undefined : `${note.h * u}px`}
    data-tooltip={editing || note.text ? undefined : tip('Double-click to write, right-click for its colour')}
    bind:clientHeight={height}
    bind:clientWidth={width}
    onpointerdowncapture={(e) => e.button !== 2 && onused()}
    onpointerdown={down}
    oncontextmenu={onmenu}
>
    {#if editing}
        <textarea
            class="cn-field"
            aria-label={text ? t('Text') : t('Note text')}
            value={note.text}
            wrap={auto ? 'off' : 'soft'}
            use:field
            oninput={(e) => fit(e.currentTarget)}
            onblur={(e) => finish(e.currentTarget)}
            onpointerdown={(e) => e.stopPropagation()}
            onkeydown={(e) => {
                e.stopPropagation();
                if (e.key === 'Escape') {
                    e.preventDefault();
                    finish(e.currentTarget);
                }
            }}
        ></textarea>
    {:else}
        <Markdown source={note.text} />
    {/if}
    {#if selected && !editing}
        <ResizeEdges {onedge} edges={text ? TEXT_EDGES : undefined} />
    {/if}
</div>

<style>

    .cn {
        position:         absolute;
        display:          flex;
        flex-direction:   column;
        box-sizing:       border-box;
        padding:          var(--space-md);
        border-radius:    var(--radius-sm);
        background:       color-mix(in srgb, var(--note) 45%, var(--colour-bg-surface-raised));
        box-shadow:       var(--shadow-sm);
        cursor:           grab;
        overflow-wrap:    anywhere;
    }

    .cn.is-editing { cursor: text; }

    /* A text: its words alone, in its colour (the theme's text colour unless given one), at its
       size, outlined only while pointed at or selected. */
    .cn--text {
        padding:       0.1em 0.2em;
        background:    none;
        box-shadow:    none;
        color:         color-mix(in srgb, var(--note) 80%, var(--colour-text-primary));
        font-size:     var(--text-size);
    }

    .cn--auto { width: max-content; }

    .cn--text :global(.md) {
        --md-font-size: var(--text-size);
        --md-gap:       0.3em;
        color:          inherit;
        line-height:    var(--font-leading-tight);
    }

    .cn--text :global(.md :is(h1, h2, h3, h4, h5, h6, p, li)) { color: inherit; }

    .cn--text:hover:not(.is-selected)::after {
        content:        '';
        position:       absolute;
        inset:          0;
        outline:        calc(1px * var(--k)) solid var(--colour-border-default);
        pointer-events: none;
    }

    .cn.is-selected::after {
        content:        '';
        position:       absolute;
        inset:          0;
        border-radius:  inherit;
        outline:        calc(2px * var(--k)) solid var(--colour-primary);
        outline-offset: calc(1px * var(--k));
        pointer-events: none;
    }

    /* As the Markdown it becomes: the same font, size and spacing. */
    .cn-field {
        display:     block;
        inline-size: 100%;
        min-height:  1lh;
        margin:      0;
        padding:     0;
        border:      none;
        outline:     none;
        resize:      none;
        overflow:    hidden;
        background:  transparent;
        color:       var(--colour-text-primary);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-md);
        line-height: var(--font-leading-relaxed);
    }

    .cn--text .cn-field {
        color:       inherit;
        font-size:   inherit;
        line-height: var(--font-leading-tight);
    }

    .cn--auto .cn-field { min-inline-size: 0.5em; white-space: pre; }

</style>
