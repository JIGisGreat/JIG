<!-- A frame on a canvas (docs/editors/window/canvas-items.md#frames-on-a-canvas), the Node Editor's
     frame: a named box behind what's in it, tinted with its colour, its name in a strip along its
     top. Only its name and, selected, its edges take the pointer, so a press inside it is the
     plane's: a box selects there, and what's in it is used as it is. A press on its name moves it
     with what's in it, a double-click renames it. One with anything in it fits round it, so it has
     no edges. Its strip, as tall as a window's title bar, sits above its box and keeps its size on
     screen through the plane's `--k`, one over the zoom, so a window's bar inside never reaches it.
     -->
<script lang="ts">

    import ResizeEdges, { type Edge } from './ResizeEdges.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { CanvasNote } from '../layout.svelte.ts';
    import { noteColour } from './notes.svelte.ts';
    import { frameLabel } from './frames.svelte.ts';
    import { Presses } from './presses.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        note:     CanvasNote;
        u:        number;
        /** Its `z-index`, from the stack. */
        z:        number;
        selected: boolean;
        /** Has anything in it, so it fits round that rather than being resized. */
        holding:  boolean;
        /** Being renamed. */
        editing:  boolean;
        onpress:  (e: PointerEvent) => void;
        onedge:   (e: PointerEvent, edge: Edge) => void;
        onmenu:   (e: MouseEvent) => void;
        /** A double-click on its name: rename it. */
        onedit:   () => void;
        /** Done renaming, with the name typed, or the one it had for Esc. */
        onnamed:  (name: string) => void;
    }

    let { note, u, z, selected, holding, editing, onpress, onedge, onmenu, onedit, onnamed }: Props = $props();

    const presses = new Presses();

    function down(e: PointerEvent) {
        if (editing || e.button !== 0) return;
        if (presses.twice(e)) {
            e.preventDefault();
            e.stopPropagation();
            onedit();
        } else onpress(e);
    }

    /** Done once for each rename: Enter or Esc, then the blur as the field goes. */
    let done = false;

    /** The rename field: focused, its name selected, and a press in it its own, not a move. */
    function field(el: HTMLElement) {
        done = false;
        el.addEventListener('pointerdown', (e) => e.stopPropagation());
        const input = el.querySelector('input');
        input?.focus();
        input?.select();
    }

    function finish(name: string) {
        if (done) return;
        done = true;
        onnamed(name);
    }

</script>

<div
    class="cf"
    class:is-selected={selected}
    data-canvas-note={note.id}
    role="group"
    aria-label={frameLabel(note)}
    style:--note={noteColour(note)}
    style:z-index={z}
    style:translate="{note.x * u}px calc({note.y * u}px - var(--cw-bar) * var(--k))"
    style:width="{note.w * u}px"
    style:height="calc({note.h * u}px + var(--cw-bar) * var(--k))"
>
    {#if editing}
        <div class="cf-name cf-field" use:field>
            <TextField
                compact
                aria_label={t('Frame name')}
                value={note.text}
                placeholder={t('Frame')}
                onblur={(e) => finish((e.currentTarget as HTMLInputElement).value)}
                onkeydown={(e) => {
                    e.stopPropagation();
                    if (e.key === 'Enter') finish((e.currentTarget as HTMLInputElement).value);
                    else if (e.key === 'Escape') finish(note.text);
                    else return;
                    e.preventDefault();
                }}
            />
        </div>
    {:else}
        <div
            class="cf-name"
            role="button"
            tabindex="-1"
            data-tooltip={tip("Drag to move it with what's inside, double-click to rename")}
            onpointerdown={down}
            oncontextmenu={onmenu}
        >{frameLabel(note)}</div>
    {/if}
    {#if selected && !editing && !holding}
        <ResizeEdges {onedge} />
    {/if}
</div>

<style>

    /* Its box takes no pointer: inside it is the plane's. */
    .cf {
        position:       absolute;
        box-sizing:     border-box;
        border:         calc(1px * var(--k)) solid color-mix(in srgb, var(--note) 70%, transparent);
        border-radius:  var(--radius-sm);
        background:     color-mix(in srgb, var(--note) 8%, transparent);
        pointer-events: none;
    }

    .cf > :global(.re) { pointer-events: auto; }

    .cf.is-selected { outline: calc(2px * var(--k)) solid var(--colour-primary); outline-offset: calc(1px * var(--k)); }

    /* Its name in the strip along its top, the same size on screen at any zoom, cut short at its
       width. */
    .cf-name {
        position:           absolute;
        inset-block-start:  0;
        inset-inline-start: 0;
        max-inline-size:    100%;
        block-size:         calc(var(--cw-bar) * var(--k));
        line-height:        calc(var(--cw-bar) * var(--k));
        box-sizing:         border-box;
        padding-inline:     calc(var(--space-sm) * var(--k));
        overflow:           hidden;
        color:              color-mix(in srgb, var(--note) 60%, var(--colour-text-primary));
        font-size:          calc(var(--font-size-sm) * var(--k));
        font-weight:        var(--font-weight-semibold);
        white-space:        nowrap;
        text-overflow:      ellipsis;
        cursor:             grab;
        pointer-events:     auto;
    }

    /* The rename field, drawn at its size on screen and scaled to the zoom, as a window's is. */
    .cf-field {
        display:          flex;
        align-items:      center;
        inline-size:      10rem;
        max-inline-size:  none;
        overflow:         visible;
        block-size:       var(--cw-bar);
        padding-inline:   var(--space-xs);
        font-size:        var(--font-size-sm);
        line-height:      normal;
        scale:            var(--k);
        transform-origin: 0 0;
        cursor:           text;
    }

</style>
