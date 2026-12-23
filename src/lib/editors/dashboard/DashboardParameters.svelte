<!-- The sidebar Dashboard tab's Parameters
     (docs/editors/dashboard/apps.md#a-dashboards-parameters). In Edit mode, the dashboard's
     parameters, typed like a widget's (name, type, default, description), each an undo step;
     outside it, their values here, the area's, as a Widget Viewer's are: what its placements bound
     to them show. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { interfaceInput, socketType, typeLabel } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import ListFieldsSection from '#lib/editors/layout/ListFieldsSection.svelte';
    import type { LayoutParameter } from '#lib/editors/layout/layouts.svelte.ts';
    import type { DashboardView } from './dashboard-view.svelte.ts';
    import type { DashboardInfo } from './dashboards.svelte.ts';
    import { addParameter, removeParameter, updateParameter } from './params.svelte.ts';

    interface Props {
        dv:    DashboardView;
        shown: DashboardInfo;
    }

    let { dv, shown }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = dv.space;

    // The types a parameter can have: the basic socket types, as a widget's.
    const TYPES = $derived(['string', 'int', 'float', 'bool', 'colour', 'list', 'json'].map((id) => ({ value: id, label: typeLabel(socketType(id)) })));

    const params = $derived(shown.parameters ?? []);
    let open = $state<Record<string, boolean>>({});

    const socketOf = (p: LayoutParameter) => interfaceInput({ id: p.id, name: p.name, type: p.type, default: p.default, description: p.description }, { fields: p.fields });

    const blurOnEnter = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

    function text(p: LayoutParameter, k: 'name' | 'description', el: HTMLInputElement, name: string) {
        const v = el.value.trim();
        if (k === 'name' && !v) el.value = p.name;
        else if (v !== p[k]) void updateParameter(shown, p.id, { [k]: v }, name);
    }

    // Defaults typed settle before they're saved, as one change.
    let typed = $state<Record<string, unknown>>({});
    let timer: ReturnType<typeof setTimeout> | undefined;
    function setDefault(p: LayoutParameter, v: unknown) {
        typed = { ...typed, [p.id]: v };
        clearTimeout(timer);
        timer = setTimeout(() => {
            const now = typed;
            typed = {};
            for (const [id, value] of Object.entries(now)) void updateParameter(shown, id, { default: $state.snapshot(value) }, t('Change Default'));
        }, 600);
    }

    function setValue(id: string, v: unknown) {
        space.params = { ...space.params, [id]: v };
    }

</script>

<div class="dp-section">{t('Parameters')}</div>
{#if space.edit}
    <div class="dp-muted">{t('Set where it’s shown, or given by wires where it’s placed in another dashboard. Bind its widgets’ inputs to them with Parameter.')}</div>
    {#each params as p (p.id)}
        <CollapsibleSection compact title={t('{name} ({type})', { name: p.name, type: typeLabel(socketType(p.type)) })} open={open[p.id] ?? false} ontoggle={(o) => (open[p.id] = o)}>
            <div class="dp-param">
                {#key p.name}
                    <TextField compact label={t('Name')} value={p.name} onblur={(e) => text(p, 'name', e.currentTarget as HTMLInputElement, t('Rename Parameter'))} onkeydown={blurOnEnter} />
                {/key}
                <Select compact label={t('Type')} options={TYPES} value={p.type} onchange={(o) => o && o.value !== p.type && void updateParameter(shown, p.id, { type: o.value, default: socketType(o.value).default ?? null }, t('Change Parameter Type'))} />
                {#if p.type === 'list'}
                    <ListFieldsSection param={p} onchange={(change, name) => void updateParameter(shown, p.id, change, name)} />
                {/if}
                {#key p.type}
                    <SocketWidget socket={{ ...socketOf(p), name: t('Default') }} value={p.id in typed ? typed[p.id] : p.default} onchange={(v) => setDefault(p, v)} />
                {/key}
                {#key p.description}
                    <TextField compact label={t('Description')} value={p.description} onblur={(e) => text(p, 'description', e.currentTarget as HTMLInputElement, t('Change Description'))} onkeydown={blurOnEnter} />
                {/key}
                <div>
                    <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => void removeParameter(shown, p.id)}>{t('Remove')}</Button>
                </div>
            </div>
        </CollapsibleSection>
    {/each}
    <div>
        <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void addParameter(shown)}>{t('Add Parameter')}</Button>
    </div>
{:else}
    {#each params as p (p.id)}
        <div data-tooltip={p.description || undefined}>
            <SocketWidget socket={socketOf(p)} value={space.params?.[p.id] ?? p.default} onchange={(v) => setValue(p.id, v)} />
        </div>
    {:else}
        <div class="dp-muted">{t('It has no parameters to set.')}</div>
    {/each}
{/if}

<style>

    .dp-section {
        margin-top:  var(--space-xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .dp-muted { color: var(--colour-text-tertiary); }

    .dp-param {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

</style>
