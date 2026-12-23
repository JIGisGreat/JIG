<!-- The navigation gizmo (docs/editors/3d-viewer.md#looking-at-it), Blender's: the world's axes as
     the view turns them, X red, Y green and Z blue, the positive ends named. Clicking an end looks
     along it from there, again from the other side; dragging over it orbits. Hovering does
     neither: only a press that's still held follows the pointer. Under it, a button
     between Perspective and Orthographic. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { Navigation } from './navigation.svelte.ts';
    import { axisView, fromAxis, onScreen, type Vec3 } from './view3d-view.ts';

    interface Props {
        nav:      Navigation;
        ortho:    boolean;
        onortho:  () => void;
    }

    let { nav, ortho, onortho }: Props = $props();

    const R = 36;
    const BALL = 9;
    // The axes' names, in the gizmo's own units, which grow with it (it's sized in rem).
    const LABEL = 10;
    // The theme's axis colours (`styles/components/view3d.css`).
    const COLOURS = { x: 'var(--view3d-axis-x)', y: 'var(--view3d-axis-y)', z: 'var(--view3d-axis-z)' } as const;
    const AXES: { axis: 'x' | 'y' | 'z'; v: Vec3 }[] = [{ axis: 'x', v: [1, 0, 0] }, { axis: 'y', v: [0, 1, 0] }, { axis: 'z', v: [0, 0, 1] }];

    const ends = $derived.by(() => {
        const { az, el } = nav.pose;
        return AXES.flatMap(({ axis, v }) => [true, false].map((positive) => {
            const [x, y, depth] = onScreen(positive ? v : (v.map((n) => -n) as Vec3), az, el);
            return { axis, positive, x: x * R, y: -y * R, depth };
        })).sort((a, b) => a.depth - b.depth);
    });

    function look(axis: 'x' | 'y' | 'z', positive: boolean) {
        const to = fromAxis(axis, positive);
        // Already looking from there: from the other side, as Blender's gizmo does.
        const there = axisView(nav.pose.az, nav.pose.el) === axisView(to.az, to.el);
        nav.go({ ...nav.pose, ...(there ? fromAxis(axis, !positive) : to) });
    }

    let dragging = $state(false);
    let moved = false;
    let last = { x: 0, y: 0 };
    /** The end the press began on: a captured pointer's events are the gizmo's, not the end's. */
    let pressed: SVGElement | null = null;

    // The view under the gizmo takes the same pointer events (a press there picks a part, a drag
    // with Alt orbits and takes the capture), so none of these reach it: the gizmo's own press
    // is all that follows the pointer, and it ends with the button.
    function down(e: PointerEvent) {
        e.stopPropagation();
        if (e.button !== 0) return;
        e.preventDefault();
        (e.currentTarget as Element).setPointerCapture(e.pointerId);
        dragging = true;
        moved = false;
        pressed = (e.target as Element).closest('[data-axis]');
        last = { x: e.clientX, y: e.clientY };
    }

    function move(e: PointerEvent) {
        e.stopPropagation();
        if (!dragging) return;
        const dx = e.clientX - last.x, dy = e.clientY - last.y;
        if (!moved && Math.hypot(dx, dy) < 3) return;
        moved = true;
        last = { x: e.clientX, y: e.clientY };
        nav.orbit(dx, dy);
    }

    function up(e: PointerEvent) {
        e.stopPropagation();
        if (!dragging) return;
        dragging = false;
        const end = pressed;
        pressed = null;
        if (moved || !end) return;
        look(end.dataset.axis as 'x' | 'y' | 'z', end.dataset.positive === 'true');
    }

    function cancel(e: PointerEvent) {
        e.stopPropagation();
        dragging = false;
        pressed = null;
    }

    function key(e: KeyboardEvent, axis: 'x' | 'y' | 'z', positive: boolean) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        e.preventDefault();
        look(axis, positive);
    }

    const names = { x: 'X', y: 'Y', z: 'Z' } as const;

</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="ng" onpointerdown={(e) => e.stopPropagation()}>
    <svg
        class="ng-axes" class:is-dragging={dragging}
        viewBox="{-R - BALL - 2} {-R - BALL - 2} {2 * (R + BALL + 2)} {2 * (R + BALL + 2)}"
        role="group"
        aria-label={t('Navigation gizmo: click an axis to look along it, drag to orbit')}
        onpointerdown={down}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={cancel}
    >
        <circle class="ng-back" r={R + BALL} />
        {#each ends as end (`${end.axis}${end.positive}`)}
            {#if end.positive}
                <line x1="0" y1="0" x2={end.x} y2={end.y} style:stroke={COLOURS[end.axis]} stroke-width="2" />
            {/if}
            <g
                class="ng-end" class:is-negative={!end.positive}
                data-axis={end.axis} data-positive={end.positive}
                role="button" tabindex="0"
                aria-label={end.positive ? t('View from +{axis}', { axis: names[end.axis] }) : t('View from −{axis}', { axis: names[end.axis] })}
                onkeydown={(e) => key(e, end.axis, end.positive)}
            >
                <circle cx={end.x} cy={end.y} r={end.positive ? BALL : BALL * 0.8} style:--ng-axis={COLOURS[end.axis]} fill-opacity={end.positive ? 1 : 0.45} />
                {#if end.positive}
                    <text x={end.x} y={end.y} dy="0.35em" text-anchor="middle" font-size={LABEL}>{names[end.axis]}</text>
                {/if}
            </g>
        {/each}
    </svg>
    <div class="ng-buttons">
        <Button
            size="xs" compact round
            variant="ghost"
            icon={ortho ? 'lucide:grid-3x3' : 'lucide:box'}
            aria_label={ortho ? t('Orthographic') : t('Perspective')}
            tooltip={tip('Perspective or Orthographic ({key})', { key: t('Numpad 5', null, 'key') })}
            onclick={onortho}
        />
    </div>
</div>


<style>

    .ng {
        position:       absolute;
        inset-block-start: var(--space-sm);
        inset-inline-end:  var(--space-sm);
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        z-index:        var(--z-raised);
    }

    .ng-axes {
        width:        5.5rem;
        height:       5.5rem;
        touch-action: none;
        cursor:       grab;
    }

    .ng-axes.is-dragging { cursor: grabbing; }

    .ng-back {
        fill:    var(--colour-text-primary);
        opacity: 0;
        transition: opacity 0.15s;
    }

    .ng-axes:hover .ng-back { opacity: 0.08; }

    .ng-end { cursor: pointer; outline: none; }
    .ng-end circle { fill: var(--ng-axis); stroke: var(--ng-axis); }
    .ng-end:focus-visible circle { stroke: var(--colour-border-focus); stroke-width: 2; }
    .ng-end.is-negative:hover circle { fill-opacity: 0.8; }

    .ng-end text {
        fill:        var(--view3d-axis-label);
        font-weight: var(--font-weight-bold);
        font-family: var(--font-family-body);
        pointer-events: none;
    }

</style>
