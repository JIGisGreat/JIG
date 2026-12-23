<!-- The Widget tab's wiring (docs/editors/dashboard/wiring.md#wiring-in-the-widget-tab): each input
     of the selected placement, its own value, another placement's output or a parameter; each
     event, what it runs and what it sends; and the wires other placements keep that name it. A
     wire's other end is named, and the button beside it selects that placement. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import type { Binding } from '#lib/graph/bindings.ts';
    import { socketType } from '#lib/graph/registry.svelte.ts';
    import WireValue from './WireValue.svelte';
    import { updatePlacement, type DashboardInfo, type Placement } from './dashboards.svelte.ts';
    import { placementIcon, placementTitle } from './grid-placing.ts';
    import { outputChoices, socketsOf, wiredHere, type Socket } from './placement-sockets.ts';
    import { paramChoices } from './params.svelte.ts';
    import type { WireAction } from './wires.ts';

    interface Props {
        dashboard: DashboardInfo;
        placement: Placement;
        /** An input's own value, where it's set here (a widget's parameter). */
        ownValue?: Snippet<[Socket]>;
        /** Where an input's own value is set, when not here. */
        ownNote?:  string;
        select:    (placement: string) => void;
    }

    let { dashboard, placement, ownValue, ownNote, select }: Props = $props();

    const d = $derived(dashboard.id);
    const others = $derived(dashboard.placements);
    const mine = $derived(socketsOf(d, placement));
    const byId = $derived(new Map(others.map((p) => [p.id, p])));
    const titleOf = (id: string) => {
        const p = byId.get(id);
        return p ? placementTitle(p) : id;
    };

    // ── Inputs ───────────────────────────────────────────────────────────────

    function bind(input: string, b: Binding | undefined) {
        const bindings = { ...placement.bindings };
        if (b?.kind === 'placement' || b?.kind === 'param') bindings[input] = b;
        else delete bindings[input];
        return updatePlacement(dashboard, placement.id, { bindings }, b ? t('Wire Input') : t('Unwire Input'));
    }

    // ── Events ───────────────────────────────────────────────────────────────

    const actions = $derived(placement.actions ?? []);

    function setActions(next: WireAction[], name: string) {
        return updatePlacement(dashboard, placement.id, { actions: next }, name);
    }

    /** What an event can do: run something on a placement, or send a value to one of its inputs. */
    function addItems(event: string): MenuButtonItem[] {
        return others
            .map((q) => {
                const s = socketsOf(d, q);
                const children: MenuButtonItem[] = [
                    ...s.actions.map((a) => ({
                        id: `do/${a.id}`,
                        label: a.name,
                        icon: 'lucide:play',
                        onclick: () => void setActions([...actions, { event, placement: q.id, do: a.id }], t('Add Action'))
                    })),
                    ...s.inputs.map((i) => ({
                        id: `in/${i.id}`,
                        label: t('Set {input}', { input: i.name }),
                        icon: 'lucide:arrow-right-to-line',
                        onclick: () =>
                            void setActions(
                                [...actions, { event, placement: q.id, input: i.id, value: { kind: 'static', value: i.default ?? socketType(i.type).default } }],
                                t('Add Action')
                            )
                    }))
                ];
                return { id: q.id, label: placementTitle(q), icon: placementIcon(q), children, disabled: !children.length };
            })
            .filter((x) => !x.disabled);
    }

    function what(a: WireAction): string {
        const q = byId.get(a.placement);
        const s = q ? socketsOf(d, q) : undefined;
        if (a.do !== undefined) return t('{placement} › {action}', { placement: titleOf(a.placement), action: s?.actions.find((x) => x.id === a.do)?.name ?? a.do });
        return t('{placement} › Set {input}', { placement: titleOf(a.placement), input: s?.inputs.find((x) => x.id === a.input)?.name ?? a.input ?? '' });
    }

    const inputOf = (a: WireAction): Socket | undefined => {
        const q = byId.get(a.placement);
        return q ? socketsOf(d, q).inputs.find((x) => x.id === a.input) : undefined;
    };

    function replace(a: WireAction, next: WireAction | null) {
        const list = next ? actions.map((x) => (x === a ? next : x)) : actions.filter((x) => x !== a);
        return setActions(list, next ? t('Change Action') : t('Remove Action'));
    }

    const elsewhere = $derived(wiredHere(d, others, placement, dashboard.logic));

</script>

{#if mine.inputs.length}
    <div class="pw-section">{t('Inputs')}</div>
    {#each mine.inputs as i (i.id)}
        <WireValue
            socket={i}
            binding={placement.bindings?.[i.id]}
            choices={outputChoices(d, others, i.type, placement.id, dashboard.logic)}
            params={paramChoices(dashboard, i.type)}
            {select}
            onchange={(b) => bind(i.id, b)}
        >
            {#snippet own()}
                {#if ownValue}{@render ownValue(i)}{:else}<div class="pw-own">{ownNote}</div>{/if}
            {/snippet}
        </WireValue>
    {/each}
{/if}

{#if mine.events.length}
    <div class="pw-section">{t('Events')}</div>
    {#each mine.events as e (e.id)}
        <div class="pw-event">
            <div class="pw-row">
                <div class="pw-name" data-tooltip={e.description || undefined}>{e.name}</div>
                <MenuButton size="xs" compact icon="lucide:plus" searchable aria_label={t('Add what {event} does', { event: e.name })} tooltip={tip('Add what it does')} heading={t('When {event}', { event: e.name })} items={() => addItems(e.id)} />
            </div>
            {#each actions.filter((a) => a.event === e.id) as a, n (n)}
                {@const input = a.input !== undefined ? inputOf(a) : undefined}
                <div class="pw-action">
                    <div class="pw-row">
                        <div class="pw-what">{what(a)}</div>
                        <Button size="xs" compact variant="ghost" icon="lucide:locate" tooltip={tip('Select the placement it acts on')} onclick={() => select(a.placement)} />
                        <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Remove')} onclick={() => void replace(a, null)} />
                    </div>
                    {#if input}
                        <WireValue
                            socket={input}
                            binding={a.value}
                            choices={outputChoices(d, others, input.type)}
                            params={paramChoices(dashboard, input.type)}
                            {select}
                            onchange={(b) => replace(a, { ...a, value: b ?? { kind: 'static', value: input.default ?? socketType(input.type).default } })}
                        />
                    {/if}
                </div>
            {:else}
                <div class="pw-muted">{t('It does nothing yet.')}</div>
            {/each}
        </div>
    {/each}
{/if}

{#if elsewhere.length}
    <div class="pw-section">{t('Wired from elsewhere')}</div>
    {#each elsewhere as w, n (n)}
        <div class="pw-row">
            <div class="pw-what">{w.label}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:locate" tooltip={tip('Select the placement that keeps this wire')} onclick={() => select(w.placement)} />
        </div>
    {/each}
{/if}

<style>

    .pw-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .pw-muted { color: var(--colour-text-tertiary); }

    .pw-own {
        display:     flex;
        align-items: center;
        height:      var(--control-compact-height);
        color:       var(--colour-text-tertiary);
    }

    .pw-event {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .pw-action {
        display:              flex;
        flex-direction:       column;
        gap:                  var(--space-3xs);
        padding-inline-start: var(--space-xs);
        border-inline-start:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .pw-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .pw-name,
    .pw-what {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .pw-name { font-weight: var(--font-weight-semibold); }

</style>
