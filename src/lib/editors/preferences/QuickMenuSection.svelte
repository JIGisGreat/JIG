<!-- Interface › Pies › Quick Menu (docs/editors/preferences/interface.md#pies): Global's wedges or
     an editor type's, as the pie they make, each wedge clicked to pick what it does by a search
     over what that scope offers (QuickWedgePicker.svelte); Alt+Q opens it
     (`app/quick-menu.svelte.ts`). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import PieRing from '#lib/components/PieRing.svelte';
    import Select, { type SelectOption } from '#lib/components/Select.svelte';
    import { PIE_NUMBERS } from '#lib/components/pie-menu.ts';
    import { EDITORS, KIND_LIST } from '#lib/app/editors.ts';
    import { interfacePrefs } from '#lib/app/interface.svelte.ts';
    import type { EditorType } from '#lib/app/layout.svelte.ts';
    import { hasOwnOptions, quickOptions } from '#lib/app/palette.svelte.ts';
    import { emptyWedges, placeWedge, wedgeNodeType, wedgesFor, type QuickItem } from '#lib/app/pies.ts';
    import { nodeDef } from '#lib/graph/registry.svelte.ts';
    import QuickWedgePicker from './QuickWedgePicker.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    type Scope = 'global' | EditorType;

    /** The scope shown; a page's view state. */
    let scope = $state<Scope>('global');

    const own = (s: Scope) => !!interfacePrefs.quick_menu[s];
    const scopes = $derived<SelectOption[]>([
        { value: 'global', label: t('Global'), icon: 'lucide:globe', description: tip('Every editor without a quick menu of its own') },
        ...KIND_LIST.map((e) => ({ value: e.type, label: e.label, icon: e.icon, description: own(e.type) ? t('Has its own quick menu') : undefined }))
    ]);
    const name = $derived(scope === 'global' ? t('Global') : EDITORS[scope].label);

    /** Whether an area of the type is drawn now, to offer its menus. */
    const own_menus = $derived(scope === 'global' || hasOwnOptions(scope));

    const wedges = $derived(scope === 'global' ? (interfacePrefs.quick_menu.global ?? emptyWedges()) : wedgesFor(interfacePrefs.quick_menu, scope));
    const following = $derived(scope !== 'global' && !own(scope));

    /** Each wedge's place, in Blender's order (`PIE_ANGLES`). */
    const places = $derived([t('Left'), t('Right'), t('Bottom'), t('Top'), t('Top Left'), t('Top Right'), t('Bottom Left'), t('Bottom Right')]);

    /** The wedge whose picker is open. */
    let picking = $state<number | null>(null);
    let picker_open = $state(false);

    function choose(slot: number) {
        picking = slot;
        picker_open = true;
    }

    function pick(item: QuickItem | null) {
        if (picking === null) return;
        interfacePrefs.quick_menu = placeWedge(interfacePrefs.quick_menu, scope, picking, item);
    }

    /** The scope's commands' names in the language shown, by id, which a wedge keeps as it was
        picked. */
    const names = $derived(new Map(quickOptions(scope).items.map((it) => [it.id, it.label])));

    /** A wedge's name as shown: a node type's or a command's in the language shown, else as it
        was picked. */
    function shown(w: QuickItem): string {
        const type = wedgeNodeType(w.id);
        const def = type === undefined ? undefined : nodeDef(type);
        return def ? t.node(def.zone ?? def.label, undefined, def.zone ? undefined : def.label_context) : (names.get(w.id) ?? w.label);
    }

    const note = $derived(own_menus ? '' : t('Open a {editor} in this workspace to choose from its menus too; the top bar’s and Area’s are offered meanwhile.', { editor: name }));

    function sameAsGlobal() {
        const next = { ...interfacePrefs.quick_menu };
        delete next[scope];
        interfacePrefs.quick_menu = next;
    }

    /** A wedge's name for a screen reader: its place and what it holds. */
    const slotLabel = (i: number) => `${places[i]} (${PIE_NUMBERS[i]}): ${wedges[i] ? shown(wedges[i]!) : t('Empty')}`;

    const ring = $derived(wedges.map((w) => (w ? { id: w.id, label: shown(w), icon: w.icon } : null)));

</script>

<div class="qm">
    <div class="qm-fields">
        <div class="qm-scope">
            <Select aria_label={t('Quick menu of')} options={scopes} value={scope} onchange={(o) => o && (scope = o.value as Scope)} />
            {#if scope !== 'global' && own(scope)}
                <Button variant="ghost" onclick={sameAsGlobal}>{t('Same as Global')}</Button>
            {/if}
        </div>
        {#if following}
            <FieldHint>{t('Same as Global until a wedge is changed here.')}</FieldHint>
        {/if}
        {#if note}
            <FieldHint>{note}</FieldHint>
        {/if}
        <FieldHint>{t('Click a wedge to choose what it does.')}</FieldHint>
    </div>
    <div class="qm-preview" role="group" aria-label={t('Quick menu wedges')}>
        <PieRing items={ring} radius={13} wrap pickable active={picker_open && picking !== null ? picking : -1} onpick={choose} slot_label={slotLabel}>
            {#snippet centre()}<div class="qm-name">{name}</div>{/snippet}
        </PieRing>
    </div>
</div>

{#if picking !== null}
    <QuickWedgePicker
        bind:open={picker_open}
        {scope}
        place="{places[picking]} ({PIE_NUMBERS[picking]})"
        {note}
        onpick={pick}
    />
{/if}

<style>

    .qm {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-lg);
    }

    .qm-fields {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-width:      32rem;
        min-width:      0;
    }

    .qm-scope {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
    }

    .qm-scope > :global(:first-child) { flex: 0 1 20rem; }

    .qm-preview {
        align-self:      center;
        display:         flex;
        justify-content: center;
        max-width:       100%;
        overflow-x:      auto;
    }

    .qm-name {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-pie-text);
        text-align:  center;
    }

</style>
