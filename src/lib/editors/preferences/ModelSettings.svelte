<!-- A chat model's settings (docs/ai/models/model-settings.md), in its details in Preferences ›
     AI › Models: the common ones, then the rest under Advanced. Each shows llama.cpp's default
     until it's changed, with Default to put it back; a change is saved at once, and a loaded
     model restarts with it. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import Accordion from '#lib/components/Accordion.svelte';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { onDataChange } from '#lib/app/engine.svelte.ts';
    import { chooseFile } from '#lib/editors/files/file-dialog.svelte.ts';
    import { modelSettings, setModelSettings, store, type Adapter, type LocalModel, type ModelSetting } from './store.svelte.ts';

    interface Props {
        model: LocalModel;
    }

    let { model }: Props = $props();

    let settings = $state<ModelSetting[]>([]);
    let error = $state('');
    // Counted up when a change is refused, to draw the fields again with what's kept: a Select
    // shows what was picked until its value changes.
    let refused = $state(0);

    async function read() {
        const got = await modelSettings(model.name);
        if (typeof got === 'string') error = got;
        else [settings, error] = [got, ''];
    }

    // Read again when they change elsewhere (Set Model Settings, another window).
    onMount(() => {
        void read();
        return onDataChange((c) => (c.what === 'models' || c.what === '*') && void read());
    });

    async function change(s: ModelSetting, value: unknown) {
        if (!(await setModelSettings(model.name, { [s.id]: value }))) refused++;
        await read();
    }

    const common = $derived(settings.filter((s) => !s.advanced));
    const advanced = $derived(settings.filter((s) => s.advanced));

    // Words for a default of none: what llama.cpp does unless told.
    const UNSET: Record<string, () => string> = { reasoning_budget: () => t('Unlimited'), cache_type_k: () => t('As KV Cache Type'), cache_type_v: () => t('As KV Cache Type') };
    const unset = (s: ModelSetting) => UNSET[s.id]?.() ?? t('Auto');

    const shown = (s: ModelSetting) => s.value ?? s.default;

    // ── Choices ─────────────────────────────────────────────────────────────
    // What Flash Attention came to when the model last loaded: Auto says so, and where it's off,
    // On and a quantized V cache are greyed out, since it can't run here.
    const flash = $derived(settings.find((s) => s.id === 'flash_attention')?.found);
    const noFlash = $derived(flash?.on === false);
    const UNQUANTIZED = ['f32', 'f16', 'bf16'];
    const NEEDS_FLASH = ['cache_type', 'cache_type_v'];

    function choiceLabel(s: ModelSetting, c: { value: string; label: string }) {
        if (s.id === 'flash_attention' && c.value === 'auto' && flash) return flash.on ? t('Auto (on)') : t('Auto (off)');
        return t.engine(c.label);
    }

    function choiceDisabled(s: ModelSetting, value: string) {
        if (!noFlash || value === shown(s)) return false;
        if (s.id === 'flash_attention') return value === 'on';
        return NEEDS_FLASH.includes(s.id) && !UNQUANTIZED.includes(value);
    }

    const choiceOptions = (s: ModelSetting) => [
        ...(s.default === null ? [{ value: '', label: unset(s) }] : []),
        ...s.choices.map((c) => ({ value: c.value, label: choiceLabel(s, c), disabled: choiceDisabled(s, c.value) }))
    ];

    // Said under the field: Flash Attention's, from the last load.
    function note(s: ModelSetting) {
        if (s.id === 'flash_attention' && flash) {
            if (flash.on) return tip('Auto turned it on when the model last loaded');
            return flash.device
                ? tip('Not supported for this model on {device}: Auto turned it off when it last loaded', { device: flash.device })
                : tip('Not supported for this model on this machine: Auto turned it off when it last loaded');
        }
        if (noFlash && NEEDS_FLASH.includes(s.id)) return tip('Only f16 and the like here: a quantized cache needs Flash Attention, which this model can’t use');
        if (s.kind === 'adapters' && !named('adapter').length) return tip('Add one to JIG’s models first');
        return '';
    }

    // GPU Layers and the like: a word (Auto, All) or a number of layers; None for a default of 0
    // (Experts on the CPU).
    const NUMBER = 'number';
    const NONE = 'none';
    const noneByDefault = (s: ModelSetting) => s.default === 0;
    const layerOptions = (s: ModelSetting) => [...(noneByDefault(s) ? [{ value: NONE, label: t('None') }] : []), ...s.choices.map((c) => ({ value: c.value, label: t.engine(c.label) })), { value: NUMBER, label: t('Layers') }];
    const layerChoice = (s: ModelSetting) => (noneByDefault(s) && !shown(s) ? NONE : typeof shown(s) === 'number' ? NUMBER : String(shown(s)));

    function chooseLayers(s: ModelSetting, choice: string) {
        if (choice === NONE) return void change(s, null);
        void change(s, choice === NUMBER ? (noneByDefault(s) ? 1 : 0) : choice);
    }

    // ── Models: a draft model and adapters, among JIG's ─────────────────────
    const named = (kind: string) => store.models.filter((m) => m.kind === kind && m.name !== model.name).map((m) => ({ value: m.name, label: m.name }));
    const adapters = (s: ModelSetting) => (s.value as Adapter[] | null) ?? [];

    function setAdapter(s: ModelSetting, i: number, changes: Partial<Adapter>) {
        void change(s, adapters(s).map((a, j) => (j === i ? { ...a, ...changes } : a)));
    }

    function addAdapter(s: ModelSetting) {
        const first = named('adapter')[0];
        if (first) void change(s, [...adapters(s), { model: first.value, scale: 1 }]);
    }

    // A text typed: a number for a numeric setting without a default, empty putting it back.
    function typed(s: ModelSetting, text: string) {
        const clean = text.trim();
        if (!clean) return void change(s, null);
        if (s.kind === 'text' || s.kind === 'file') return void change(s, clean);
        const n = Number(clean);
        if (Number.isFinite(n)) void change(s, n);
    }

    function chooseTemplate(s: ModelSetting) {
        chooseFile({ title: t('Chat Template'), action: t('Use Template'), mode: 'open', extensions: ['.jinja', '.j2', '.txt'], onpick: (path) => void change(s, path) });
    }

</script>

{#snippet field(s: ModelSetting)}
    {#key refused}
        <div class="mset" role="group" aria-label={t.engine(s.label)}>
            <div class="mset-row">
                <div class="mset-control">
                    {#if s.kind === 'choice'}
                        <Select label={t.engine(s.label)} options={choiceOptions(s)} value={String(shown(s) ?? '')} onchange={(o) => o && change(s, o.value || null)} />
                    {:else if s.kind === 'layers'}
                        <div class="mset-pair">
                            <Select label={t.engine(s.label)} options={layerOptions(s)} value={layerChoice(s)} onchange={(o) => o && chooseLayers(s, o.value)} />
                            {#if layerChoice(s) === NUMBER}
                                <NumberField label={t('Layers')} integer min={0} value={Number(shown(s))} onchange={(n) => change(s, n)} />
                            {/if}
                        </div>
                    {:else if s.kind === 'switch'}
                        <Switch label={t.engine(s.label)} checked={Boolean(shown(s))} onchange={(on) => change(s, on)} />
                    {:else if (s.kind === 'int' || s.kind === 'number') && s.default !== null}
                        <NumberField label={t.engine(s.label)} integer={s.kind === 'int'} min={0} value={Number(shown(s))} onchange={(n) => change(s, n)} />
                    {:else if s.kind === 'model'}
                        <Select label={t.engine(s.label)} options={[{ value: '', label: t('None') }, ...named('chat')]} value={String(s.value ?? '')} onchange={(o) => o && change(s, o.value || null)} />
                    {:else if s.kind === 'adapters'}
                        <div class="mset-list">
                            <div class="mset-label">{t.engine(s.label)}</div>
                            {#each adapters(s) as a, i (i)}
                                <div class="mset-pair">
                                    <Select aria_label={t('Adapter')} options={named('adapter')} value={a.model} onchange={(o) => o && setAdapter(s, i, { model: o.value })} />
                                    <NumberField aria_label={t('Strength')} min={-4} max={4} step={0.1} value={a.scale} onchange={(n) => setAdapter(s, i, { scale: n })} />
                                    <Button size="sm" variant="ghost" icon="lucide:x" tooltip={tip('Remove {name}', { name: a.model })} onclick={() => change(s, adapters(s).filter((_, j) => j !== i))} />
                                </div>
                            {/each}
                            <div>
                                <Button size="sm" variant="outline" icon="lucide:plus" disabled={!named('adapter').length} onclick={() => addAdapter(s)}>{t('Add Adapter')}</Button>
                            </div>
                        </div>
                    {:else}
                        <div class="mset-pair">
                            <TextField
                                label={t.engine(s.label)}
                                type={s.kind === 'int' || s.kind === 'number' ? 'number' : 'text'}
                                placeholder={s.kind === 'file' ? t('The model’s own') : unset(s)}
                                value={s.value == null ? '' : String(s.value)}
                                onchange={(e) => typed(s, (e.currentTarget as HTMLInputElement).value)}
                                onkeydown={(e) => e.stopPropagation()}
                            />
                            {#if s.kind === 'file'}
                                <Button size="sm" variant="outline" icon="lucide:folder-open" onclick={() => chooseTemplate(s)}>{t('Choose…')}</Button>
                            {/if}
                        </div>
                    {/if}
                </div>
                {#if s.value !== null && s.kind !== 'adapters'}
                    <Button size="sm" variant="ghost" icon="lucide:rotate-ccw" tooltip={tip('Back to llama.cpp’s default')} onclick={() => change(s, null)} />
                {/if}
            </div>
            <FieldHint>{note(s) ? tip('{description}. {note}', { description: tip.engine(s.description), note: note(s) }) : tip.engine(s.description)}</FieldHint>
        </div>
    {/key}
{/snippet}

<div class="mset-form">
    {#if error}
        <div role="alert"><FieldHint variant="error">{t("Couldn't read its settings: {error}", { error })}</FieldHint></div>
    {/if}
    {#each common as s (s.id)}{@render field(s)}{/each}
    {#if advanced.length}
        <Accordion label={t('Advanced')}>
            <div class="mset-form">
                {#each advanced as s (s.id)}{@render field(s)}{/each}
            </div>
        </Accordion>
    {/if}
</div>

<style>

    .mset-form {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

    .mset { display: flex; flex-direction: column; gap: var(--space-2xs); }

    .mset-row {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-xs);
    }

    .mset-control { flex: 1; min-width: 0; max-width: 32rem; }

    .mset-pair {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-xs);
    }

    .mset-pair > :global(*) { flex: 1; min-width: 0; }
    .mset-pair > :global(button) { flex: none; }

    .mset-list { display: flex; flex-direction: column; gap: var(--space-xs); }

    .mset-label {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-medium);
        color:       var(--colour-text-primary);
    }

</style>
