<!-- A shape filling its box, as a page's are drawn
     (docs/editors/layout-editor/components/display.md#shapes): a rectangle (its corners rounded or not) or
     an ellipse, filled and outlined, or a line across, down or corner to corner, with arrowheads at
     either end. Colours are any CSS colour; '' is none. A line is drawn in pixels from its measured
     size, so its arrowheads keep their shape whatever its box's; it draws nothing until measured.
     Decoration: hidden from screen readers. -->
<script lang="ts">

    interface Props {
        kind?:       'rectangle' | 'ellipse' | 'line';
        /** A rectangle's or an ellipse's fill, or a line's colour. */
        colour?:     string;
        /** A rectangle's or an ellipse's outline. */
        outline?:    string;
        /** The line's, or the outline's, in pixels. */
        thickness?:  number;
        dashes?:     'solid' | 'dashed' | 'dotted';
        /** A rectangle's corners, in pixels. */
        corners?:    number;
        /** A line's: across the middle, down it, or corner to corner. */
        direction?:  'across' | 'down' | 'down-right' | 'up-right';
        arrows?:     'none' | 'start' | 'end' | 'both';
        /** From 0, unseen, to 1. */
        opacity?:    number;
    }

    let {
        kind      = 'rectangle',
        colour    = 'var(--colour-accent)',
        outline   = '',
        thickness = 2,
        dashes    = 'solid',
        corners   = 0,
        direction = 'across',
        arrows    = 'none',
        opacity   = 1,
    }: Props = $props();

    const sw = $derived(Math.max(0, thickness));

    // ── A rectangle or an ellipse, as a box ─────────────────────────────────

    const boxStyle = $derived([
        colour && `background: ${colour}`,
        kind === 'ellipse' ? 'border-radius: 50%' : corners > 0 && `border-radius: ${corners}px`,
        outline && sw > 0 && `border: ${sw}px ${dashes} ${outline}`
    ].filter(Boolean).join('; '));

    // ── A line, in pixels ───────────────────────────────────────────────────

    let w = $state(0);
    let h = $state(0);

    type Point = [number, number];

    const ends = $derived.by((): [Point, Point] => {
        if (direction === 'down') return [[w / 2, 0], [w / 2, h]];
        if (direction === 'down-right') return [[0, 0], [w, h]];
        if (direction === 'up-right') return [[0, h], [w, 0]];
        return [[0, h / 2], [w, h / 2]];
    });

    /** An arrowhead's length; it's 0.8 of that across. */
    const head = $derived(Math.max(8, sw * 4));

    const line = $derived.by(() => {
        const [a, b] = ends;
        const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (!len || !colour || sw <= 0) return null;
        const u: Point = [(b[0] - a[0]) / len, (b[1] - a[1]) / len];
        const atStart = arrows === 'start' || arrows === 'both';
        const atEnd = arrows === 'end' || arrows === 'both';
        // The line stops inside each arrowhead, so its square end doesn't show past the point.
        const cut = Math.min(head / 2, len / 2);
        const from: Point = atStart ? [a[0] + u[0] * cut, a[1] + u[1] * cut] : a;
        const to: Point = atEnd ? [b[0] - u[0] * cut, b[1] - u[1] * cut] : b;
        const tip = (p: Point, d: Point) => {
            const base: Point = [p[0] - d[0] * head, p[1] - d[1] * head];
            const n: Point = [-d[1] * head * 0.4, d[0] * head * 0.4];
            return [p, [base[0] + n[0], base[1] + n[1]], [base[0] - n[0], base[1] - n[1]]].map((q) => q.join(',')).join(' ');
        };
        return {
            from, to,
            heads: [atStart && tip(a, [-u[0], -u[1]]), atEnd && tip(b, u)].filter((x): x is string => !!x)
        };
    });

    const dash = $derived(dashes === 'dashed' ? `${sw * 3} ${sw * 2}` : dashes === 'dotted' ? `0 ${sw * 2}` : undefined);

</script>

{#if kind === 'line'}
    <div class="shape" style:opacity bind:clientWidth={w} bind:clientHeight={h} aria-hidden="true">
        {#if line}
            <svg class="shape-line" width={w} height={h}>
                <line
                    x1={line.from[0]} y1={line.from[1]} x2={line.to[0]} y2={line.to[1]}
                    stroke={colour} stroke-width={sw} stroke-dasharray={dash} stroke-linecap={dashes === 'dotted' ? 'round' : 'butt'}
                />
                {#each line.heads as points (points)}
                    <polygon {points} fill={colour} />
                {/each}
            </svg>
        {/if}
    </div>
{:else}
    <div class="shape shape-box" style="{boxStyle}; opacity: {opacity}" aria-hidden="true"></div>
{/if}

<style>

    .shape {
        position:   relative;
        width:      100%;
        height:     100%;
        box-sizing: border-box;
    }

    /* Arrowheads wider than a short box show past it. */
    .shape-line {
        position: absolute;
        inset:    0;
        overflow: visible;
    }

</style>
