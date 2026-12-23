<!-- One level's effects (docs/editors/window/backgrounds.md#effect-settings): its stack, the top
     layer first, each row folding open to its settings, removed with its ✕ and dragged by its grip
     into order (only the grip, so a field inside keeps its text selectable), or moved a place with
     ↑ and ↓ on the grip or Move Up and Move Down in its menu (a click on the grip, or right-click
     on the row), and Add Effect under them. A level that sets none shows the stack under it, which
     a change makes its own. Preferences, an area's Editor Settings and a dashboard's sidebar use
     it. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { uuid } from '#lib/utils/uuid.ts';
    import { listOf } from '#lib/utils/list.ts';
    import {
        EFFECT_DEFAULTS, EFFECTS, MAX_LAYERS, drawn, effectLabel, followed, moved, ownCopy, ownSettings, stepped, withSettings,
        type EffectLayer, type EffectSettings
    } from './appearance.svelte.ts';
    import EffectFields from './EffectFields.svelte';
    import { openContextMenu } from './context-menu.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** This level's own stack; undefined follows the level under it. */
        value:    EffectLayer[] | undefined;
        /** The stack the level under it draws, its layers' settings as set there. */
        under:    EffectLayer[];
        /** The level under it, by name ("Preferences", "All Editors"); none for the bottom. */
        inherit?: string;
        /** What it's behind, for tooltips ("this Tasks editor"). */
        what:     string;
        compact?: boolean;
        onchange: (next: EffectLayer[] | undefined) => void;
    }

    let { value, under, inherit, what, compact = true, onchange }: Props = $props();

    const stack = $derived(value ?? under);
    // The top layer, drawn last, is listed first, as layers are in a picture editor.
    const rows = $derived([...stack].reverse());
    let open = $state<string[]>([]);

    // Top first, as the rows are.
    const names = (s: EffectLayer[]) => (s.length ? listOf(s.map((l) => effectLabel(l.effect)).reverse()) : t('None'));

    /** What a layer shows where it sets nothing: the layer under it it follows, else the defaults;
        a layer of the level under it shows as drawn there. */
    function base(layer: EffectLayer): Required<EffectSettings> {
        if (!value) return drawn(layer);
        const f = followed(under, layer);
        return { ...EFFECT_DEFAULTS[layer.effect], ...(f ? ownSettings(f) : {}) };
    }

    const own = () => value ?? ownCopy(under);

    function add(effect: EffectLayer['effect']) {
        const id = uuid().slice(0, 8);
        onchange([...own(), { id, effect }]);
        open = [...open, id];
    }

    function remove(id: string) {
        onchange(own().filter((l) => l.id !== id));
    }

    function change(layer: EffectLayer, settings: EffectSettings) {
        onchange(own().map((l) => (l.id === layer.id ? withSettings(l, settings) : l)));
    }

    function toggle(id: string) {
        open = open.includes(id) ? open.filter((x) => x !== id) : [...open, id];
    }

    // ── Moving a place (B91) ─────────────────────────────────────────────────

    // By 1 up the list, which is drawn over the layer above it.
    function step(id: string, by: 1 | -1) {
        const s = own();
        const next = stepped(s, id, by);
        if (next !== s) onchange(next);
    }

    function menu(layer: EffectLayer): MenuButtonItem[] {
        const at = stack.findIndex((l) => l.id === layer.id);
        return [
            { id: 'up', label: t('Move Up'), icon: 'lucide:arrow-up', keys: t('Up', null, 'key'), description: tip('Draw it over the effect above'), disabled: at === stack.length - 1, onclick: () => step(layer.id, 1) },
            { id: 'down', label: t('Move Down'), icon: 'lucide:arrow-down', keys: t('Down', null, 'key'), description: tip('Draw it under the effect below'), disabled: at === 0, onclick: () => step(layer.id, -1) },
            { id: 'remove', label: t('Remove'), icon: 'lucide:x', separator: true, onclick: () => remove(layer.id) }
        ];
    }

    function rightclick(e: MouseEvent, layer: EffectLayer) {
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, menu(layer), effectLabel(layer.effect));
    }

    // Under the grip, by a click or Enter on it.
    function gripmenu(e: Event, layer: EffectLayer) {
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        openContextMenu(r.left, r.bottom, menu(layer), effectLabel(layer.effect));
    }

    function gripkey(e: KeyboardEvent, layer: EffectLayer) {
        if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
            e.preventDefault();
            step(layer.id, e.key === 'ArrowUp' ? 1 : -1);
        } else if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            gripmenu(e, layer);
        }
    }

    // ── Dragging into order ──────────────────────────────────────────────────

    let dragged = $state<string | null>(null);
    let over = $state<{ id: string; after: boolean } | null>(null);

    function dragover(e: DragEvent, id: string) {
        if (!dragged) return;
        e.preventDefault();
        // By the row's head, so anywhere in its open settings is under it.
        const item = e.currentTarget as HTMLElement;
        const r = (item.querySelector('.es-row') ?? item).getBoundingClientRect();
        over = { id, after: e.clientY > r.top + r.height / 2 };
    }

    // Rows are listed top first, so a row dropped after another in the list goes under it.
    function drop(e: DragEvent) {
        if (!dragged || !over) return;
        e.preventDefault();
        const s = own();
        const at = s.findIndex((l) => l.id === over!.id);
        const before = over.after ? s[at]?.id ?? null : (s[at + 1]?.id ?? null);
        onchange(moved(s, dragged, before));
        dragged = over = null;
    }

    const adds = $derived(EFFECTS.map((e) => ({ id: e.value, label: e.label, onclick: () => add(e.value) })));

</script>

<div class="es" class:is-regular={!compact}>
    {#if inherit && !value}
        <div class="es-from">{t('{level} ({value})', { level: inherit, value: names(under) })}</div>
    {:else if !stack.length}
        <div class="es-from">{t('None')}</div>
    {/if}
    <div class="es-rows" role="list" aria-label={t('Effects')}>
        {#each rows as layer (layer.id)}
            {@const shown = open.includes(layer.id)}
            <div class="es-layer" role="listitem" aria-label={effectLabel(layer.effect)}
                class:is-before={over?.id === layer.id && !over.after} class:is-after={over?.id === layer.id && over.after}
                ondragover={(e) => dragover(e, layer.id)}
                ondragleave={() => (over = null)}
                ondrop={drop}>
                <div class="es-row" role="presentation" oncontextmenu={(e) => rightclick(e, layer)}>
                    <!-- A div, not a button: a drag can't start on a button in Firefox. -->
                    <div class="es-grip" role="button" tabindex="0" draggable="true" aria-haspopup="menu"
                        onclick={(e) => gripmenu(e, layer)} onkeydown={(e) => gripkey(e, layer)}
                        ondragstart={(e) => { dragged = layer.id; dragLabel(e, effectLabel(layer.effect)); }}
                        ondragend={() => (dragged = over = null)} aria-label={t('Move {effect}', { effect: effectLabel(layer.effect) })}
                        data-tooltip={tip('Drag, or Up and Down, to reorder: the top one is drawn over the rest. Click for its menu')}><Icon icon="lucide:grip-vertical" size="var(--size-sm)" /></div>
                    <button type="button" class="es-name" aria-expanded={shown} onclick={() => toggle(layer.id)}>
                        <TreeArrow open={shown} />
                        {effectLabel(layer.effect)}
                    </button>
                    <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove {effect}', { effect: effectLabel(layer.effect) })} tooltip={tip('Remove this effect from behind {what}', { what })} onclick={() => remove(layer.id)} />
                </div>
                {#if shown}
                    <div class="es-fields">
                        <EffectFields effect={layer.effect} {compact} value={value ? ownSettings(layer) : {}} under={base(layer)} onchange={(next) => change(layer, next)} />
                    </div>
                {/if}
            </div>
        {/each}
    </div>
    <div class="es-foot">
        <MenuButton size="xs" compact label={t('Add Effect')} icon="lucide:plus" items={adds} disabled={stack.length >= MAX_LAYERS}
            tooltip={stack.length >= MAX_LAYERS ? tip('A stack holds {n} effects at most', { n: MAX_LAYERS }) : tip('Draw another effect over these, behind {what}', { what })} />
        {#if inherit && value}
            <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" aria_label={t('Effects from {level}', { level: inherit })} tooltip={tip("Show {level}'s effects", { level: inherit })} onclick={() => onchange(undefined)} />
        {/if}
    </div>
</div>

<style>

    .es {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .es-from {
        color:     var(--colour-text-secondary);
        font-size: var(--control-compact-font-size);
    }

    .is-regular .es-from { font-size: inherit; }

    .es-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .es-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        border-radius: var(--radius-sm);
    }

    .es-row:hover { background: var(--colour-bg-surface); }
    .es-layer.is-before { box-shadow: inset 0 2px 0 var(--colour-primary); }
    .es-layer.is-after  { box-shadow: inset 0 -2px 0 var(--colour-primary); }

    .es-grip {
        display:       flex;
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        cursor:        grab;
    }

    .es-grip:focus-visible {
        box-shadow: var(--shadow-focus-ring);
        outline:    none;
    }

    .es-name {
        all:         unset;
        flex:        1;
        min-width:   0;
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-height:  var(--control-compact-height);
        font-size:   var(--control-compact-font-size);
        cursor:      pointer;
    }

    .is-regular .es-name { font-size: inherit; }

    .es-name:focus-visible {
        border-radius: var(--radius-sm);
        box-shadow:    var(--shadow-focus-ring);
    }

    .es-fields { padding-inline-start: var(--space-lg); }

    .es-foot {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

</style>
