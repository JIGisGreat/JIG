<!-- A Fountain script's Reading (docs/editors/text-editor/fountain.md): the engine's pages
     (`screenplay.ts`) drawn as sheets of US Letter, the title page first, each piece of a line
     put at its column. Sizes are in ems of 12-point Courier Prime, the sheet's font scaled to its
     width: a character is 0.6em wide, so ten make an inch (6em), and a line is 1em, six an inch.
     The pages shown stay until the next ones come, so typing elsewhere doesn't make them flicker,
     and only those near the view are drawn, the rest kept as blank sheets: 175 pages took 850 ms
     to draw whole. Its parent is what scrolls it. -->
<script lang="ts">

    import type { Attachment } from 'svelte/attachments';
    import { SvelteSet } from 'svelte/reactivity';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import './courier-prime.css';
    import { paged, type Line, type Screenplay } from './screenplay.ts';

    interface Props {
        /** The script, as Reading follows it. */
        source: string;
        /** Each scene numbered in both margins, View's Number Scenes. */
        numbered?: boolean;
    }

    let { source, numbered = false }: Props = $props();

    let play: Screenplay | null = $state.raw(null);
    let failure: string | null = $state(null);

    $effect(() => {
        const text = source;
        let gone = false;
        paged(text, numbered).then(
            (p) => {
                if (gone) return;
                play = p;
                failure = null;
            },
            (e: unknown) => !gone && (failure = e instanceof Error ? e.message : String(e))
        );
        return () => (gone = true);
    });

    /** The pages near the view, by number. */
    const near = new SvelteSet<number>();
    let watcher: IntersectionObserver | null = null;
    const watch =
        (n: number): Attachment<HTMLElement> =>
        (sheet) => {
            watcher ??= new IntersectionObserver(
                (entries) => {
                    for (const e of entries) {
                        const k = Number((e.target as HTMLElement).dataset.page);
                        if (e.isIntersecting) near.add(k);
                        else near.delete(k);
                    }
                },
                { root: sheet.parentElement?.parentElement, rootMargin: '200% 0px' }
            );
            sheet.dataset.page = String(n);
            watcher.observe(sheet);
            return () => watcher?.unobserve(sheet);
        };
    $effect(() => () => watcher?.disconnect());

    let root: HTMLDivElement | undefined = $state();

    /** A sheet's em, in px: the page's 12 points of its 612. */
    const em = (sheet: HTMLElement) => (sheet.getBoundingClientRect().width * 12) / 612;
    /** The margin above a page's first line, in ems. */
    const TOP = 6;

    /** Scrolls the line from `line` (the script's, from 0) to the top of the view, or the one
        after it that's printed (docs/editors/text-editor/editing.md#outline). */
    export function goTo(line: number): void {
        const scroller = root?.parentElement;
        if (!play || !scroller) return;
        for (const page of play.pages) {
            const row = page.lines.findIndex((r) => r.some((p) => p.source >= line));
            if (row < 0) continue;
            const sheet = root?.querySelector<HTMLElement>(`[data-page="${page.number}"]`);
            if (!sheet) return;
            const y = sheet.getBoundingClientRect().top + (TOP + row) * em(sheet);
            scroller.scrollTop += y - scroller.getBoundingClientRect().top - em(sheet) * 2;
            return;
        }
    }

    /** The script's line printed at `y` on the screen, or the last before it; null above the
        first page. Worked out from where the lines are set, so a page needn't be drawn. */
    export function lineAt(y: number): number | null {
        if (!play || !root) return null;
        const sheets = [...root.querySelectorAll<HTMLElement>('[data-page]')];
        let lo = 0;
        let hi = sheets.length;
        while (lo < hi) {
            const mid = (lo + hi) >> 1;
            if (sheets[mid].getBoundingClientRect().top <= y) lo = mid + 1;
            else hi = mid;
        }
        if (lo === 0) return null;
        const sheet = sheets[lo - 1];
        let row = Math.floor((y - sheet.getBoundingClientRect().top) / em(sheet) - TOP);
        for (let p = lo - 1; p >= 0; p--) {
            const lines = play.pages[p]?.lines ?? [];
            for (let r = Math.min(row, lines.length - 1); r >= 0; r--) if (lines[r].length) return lines[r][0].source;
            row = Infinity;
        }
        return null;
    }

    const styled = (style: string) => [style.includes('b') && 'sp-b', style.includes('i') && 'sp-i', style.includes('u') && 'sp-u'].filter(Boolean).join(' ');

</script>

{#snippet spans(line: Line)}{#each line as [text, style], i (i)}{#if style}<span class={styled(style)}>{text}</span>{:else}{text}{/if}{/each}{/snippet}

<div class="sp" dir="ltr" bind:this={root}>
    {#if failure}
        <div class="sp-failure" dir="auto" translate="no">{failure}</div>
    {/if}
    {#if play}
        {#if play.title}
            <div class="sp-sheet" role="group" aria-label={t('Title page')}>
                <div class="sp-paper">
                    <div class="sp-title-centre">{#each play.title.centre as line, i (i)}<div class="sp-line">{@render spans(line)}</div>{/each}</div>
                    <div class="sp-title-left">{#each play.title.left as line, i (i)}<div class="sp-line">{@render spans(line)}</div>{/each}</div>
                    <div class="sp-title-right">{#each play.title.right as line, i (i)}<div class="sp-line">{@render spans(line)}</div>{/each}</div>
                </div>
            </div>
        {/if}
        {#each play.pages as page (page.number)}
            <div class="sp-sheet" role="group" aria-label={t('Page {n}', { n: page.number })} {@attach watch(page.number)}>
                {#if near.has(page.number)}
                    <div class="sp-paper">
                        {#if page.number > 1}<div class="sp-number">{page.number}.</div>{/if}
                        <div class="sp-body">
                            {#each page.lines as row, i (i)}
                                <div class="sp-line">
                                    {#each row as piece, j (j)}
                                        <div class="sp-piece sp-{piece.kind}" style:inset-inline-start="{piece.at * 0.6}em">{@render spans(piece.spans)}</div>
                                    {/each}
                                </div>
                            {/each}
                        </div>
                    </div>
                {/if}
            </div>
        {/each}
    {/if}
</div>

<style>

    .sp {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-lg);
    }

    /* US Letter, 8.5 by 11 inches, as wide as the area lets it be up to its size at 96 dpi.
       Pages out of view aren't drawn, their size kept by their ratio. */
    .sp-sheet {
        container-type:     inline-size;
        content-visibility: auto;
        inline-size:        min(100%, 51rem);
        aspect-ratio:       8.5 / 11;
        background:         white;
        box-shadow:         var(--shadow-md);
    }

    /* 12 points of the page's 612: ems from here on are the page's. */
    .sp-paper {
        position:    relative;
        block-size:  100%;
        font-family: "Courier Prime", var(--font-family-mono);
        font-size:   calc(100cqi * 12 / 612);
        line-height: 1;
        color:       black;
    }

    /* The margins: 1.5 inches at the left, 1 at the top and right. */
    .sp-body {
        position:         absolute;
        inset-block-start: 6em;
        inset-inline:     9em 6em;
    }

    .sp-line {
        position:   relative;
        block-size: 1em;
        white-space: pre;
    }

    .sp-piece {
        position:    absolute;
        white-space: pre;
    }

    /* Half an inch from the top, its end an inch from the right. */
    .sp-number {
        position:          absolute;
        inset-block-start: 3em;
        inset-inline-end:  6em;
    }

    .sp-scene_heading { font-weight: bold; }

    .sp-title-centre {
        position:          absolute;
        inset-block-start: 22em;
        inset-inline:      9em 6em;
        text-align:        center;
    }

    .sp-title-left,
    .sp-title-right {
        position:        absolute;
        inset-block-end: 6em;
    }

    .sp-title-left  { inset-inline-start: 9em; }
    .sp-title-right { inset-inline-end: 6em; text-align: end; }

    /* Emphasis's spans take the page's font, not the base layer's. */
    .sp-paper span {
        font-family: inherit;
        font-size:   inherit;
        line-height: inherit;
        color:       inherit;
    }

    .sp-b { font-weight: bold; }
    .sp-i { font-style: italic; }
    .sp-u { text-decoration: underline; }

    .sp-failure {
        color:     var(--colour-feedback-error-text);
        font-size: var(--font-size-sm);
    }

</style>
