<!-- Where one input of a placement, or a value an event sends, comes from
     (docs/editors/dashboard/wiring.md#wires), as the Layout Editor's BindingField has it: the
     button on the left picks the kind, its own value (`own`, the placement's own: typed in the
     form, the editor's, a widget's parameter) or a value typed here, another placement's output,
     whose placement the button beside it selects, or one of the dashboard's parameters. Typing
     settles before it's saved, as one change. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import type { Binding } from '#lib/graph/bindings.ts';
    import { interfaceInput } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import { choiceOf, type OutputChoice, type Socket } from './placement-sockets.ts';
    import type { ParamChoice } from './params.svelte.ts';

    interface Props {
        socket:   Socket;
        binding:  Binding | undefined;
        /** Other placements' outputs it can come from. */
        choices:  OutputChoice[];
        /** The dashboard's parameters it can come from. */
        params:   ParamChoice[];
        /** The placement's own value, for an input; without it, a value is typed here. */
        own?:     Snippet;
        select:   (placement: string) => void;
        onchange: (b: Binding | undefined) => unknown;
    }

    let { socket, binding, choices, params, own, select, onchange }: Props = $props();

    type Kind = 'value' | 'placement' | 'param';
    const wired = $derived<Kind>(binding?.kind === 'placement' || binding?.kind === 'param' ? binding.kind : 'value');

    const KINDS = $derived([
        own
            ? { kind: 'value' as Kind, label: t('Its Own'), icon: 'lucide:pencil', description: tip('Its own value, set where it’s set'), none: false }
            : { kind: 'value' as Kind, label: t('Value'), icon: 'lucide:pencil', description: tip('A value typed here'), none: false },
        { kind: 'placement' as Kind, label: t('Placement'), icon: 'lucide:cable', description: tip('Another placement’s output, as it changes'), none: !choices.length },
        { kind: 'param' as Kind, label: t('Parameter'), icon: 'lucide:variable', description: tip('One of the dashboard’s parameters, given where it’s shown'), none: !params.length }
    ]);

    function choose(k: Kind) {
        if (k === wired) return;
        if (k === 'value') onchange(own ? undefined : { kind: 'static', value: socket.default });
        else if (k === 'placement' && choices[0]) onchange({ kind: 'placement', placement: choices[0].placement, output: choices[0].output });
        else if (k === 'param' && params[0]) onchange({ kind: 'param', param: params[0].value });
    }

    const kind_items = (): MenuButtonItem[] =>
        KINDS.map((k) => ({
            id: k.kind,
            label: k.label,
            icon: k.icon,
            description: k.description,
            checked: k.kind === wired,
            disabled: k.none,
            onclick: () => choose(k.kind)
        }));

    // ── A typed value ────────────────────────────────────────────────────────

    let draft = $state<{ v: unknown } | null>(null);
    let timer: ReturnType<typeof setTimeout> | undefined;
    const shown = $derived(draft ? draft.v : binding?.kind === 'static' && binding.value !== undefined ? binding.value : socket.default);
    const widget = $derived(interfaceInput({ id: socket.id, name: socket.name, type: socket.type, default: socket.default, description: socket.description }));

    function typed(v: unknown) {
        draft = { v };
        clearTimeout(timer);
        timer = setTimeout(save, 600);
    }

    function save() {
        timer = undefined;
        const d = draft;
        if (!d) return;
        void Promise.resolve(onchange({ kind: 'static', value: $state.snapshot(d.v) })).finally(() => {
            if (draft === d) draft = null;
        });
    }

    $effect(() => () => {
        if (timer) {
            clearTimeout(timer);
            save();
        }
    });

    const kind = $derived(KINDS.find((k) => k.kind === wired) ?? KINDS[0]);

</script>

<div class="wv" data-tooltip={socket.description || undefined}>
    <div class="wv-kind">
        <MenuButton size="xs" compact icon={kind.icon} aria_label={t('Where {name} comes from', { name: socket.name })} tooltip={tip('Where it comes from: {kind}', { kind: kind.label })} heading={t('{name} comes from', { name: socket.name })} items={kind_items} />
    </div>
    <div class="wv-field">
        {#if wired === 'param'}
            <Select
                compact
                label={socket.name}
                options={params}
                value={binding?.param ?? ''}
                placeholder={t('Choose…')}
                onchange={(o) => o && onchange({ kind: 'param', param: o.value })}
            />
        {:else if wired === 'placement'}
            <Select
                compact
                label={socket.name}
                options={choices}
                value={choiceOf(binding)}
                placeholder={t('Choose…')}
                onchange={(o) => { const c = choices.find((x) => x.value === o?.value); if (c) onchange({ kind: 'placement', placement: c.placement, output: c.output }); }}
            />
        {:else if own}
            {@render own()}
        {:else}
            <SocketWidget socket={widget} value={shown} onchange={typed} />
        {/if}
    </div>
    {#if wired === 'placement' && binding?.placement}
        {@const to = binding.placement}
        <div class="wv-kind">
            <Button size="xs" compact variant="ghost" icon="lucide:locate" tooltip={tip('Select the placement it comes from')} onclick={() => select(to)} />
        </div>
    {/if}
</div>

<style>

    .wv {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .wv-kind {
        flex:        none;
        display:     flex;
        align-items: center;
        height:      var(--control-compact-height);
    }

    .wv-field {
        flex:      1;
        min-width: 0;
    }

</style>
