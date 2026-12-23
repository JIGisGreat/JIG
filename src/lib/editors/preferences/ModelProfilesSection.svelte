<!-- Preferences › AI › Model Profiles (docs/ai/models/nodes.md#model-profiles): a menu of the
     profiles to edit one, or New. A profile has a name, a description, the models it's for (none:
     every model) and, under Add Option, any of the Chat and Agent nodes' options, each set to a
     value, drawn with the nodes' own widgets from the engine's descriptions of them. Typing is
     saved once it settles, each change an undo step. -->
<script lang="ts">

    import { onMount } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import { declaredInput, fieldMenu } from '#lib/graph/sockets.ts';
    import type { GraphNodeData, ItemsDescriptor } from '#lib/graph/types.ts';
    import ModelWidget from '#lib/graph/widgets/ModelWidget.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefSub from './PrefSub.svelte';
    import {
        changeProfile, createProfile, deleteProfile, loadProfiles, profiles,
        type ModelProfile, type ProfileChanges
    } from './model-profiles.svelte.ts';

    onMount(() => void loadProfiles());

    const shown = $derived(profiles.list.find((p) => p.id === profiles.shown) ?? profiles.list[0]);
    const choices = $derived(profiles.list.map((p) => ({ value: p.id, label: p.name, description: p.description || undefined })));

    // Changes typed are kept here until they settle, then sent as one step; shown meanwhile.
    let pending = $state<ProfileChanges>({});
    let pendingFor = $state('');
    let timer: ReturnType<typeof setTimeout> | undefined;
    // Rows for models being added, not yet given a value.
    let blanks = $state(0);

    const mine = $derived<ProfileChanges>(shown && pendingFor === shown.id ? pending : {});
    const models = $derived(shown ? (mine.models ?? shown.models) : []);
    const options = $derived(shown ? (mine.options ?? shown.options) : {});

    function stage(p: ModelProfile | undefined, changes: ProfileChanges, now = false) {
        if (!p) return;
        if (pendingFor && pendingFor !== p.id) {
            flush();
            pending = {};
        }
        pendingFor = p.id;
        pending = { ...pending, ...changes };
        clearTimeout(timer);
        if (now) flush();
        else timer = setTimeout(flush, 600);
    }

    function flush() {
        clearTimeout(timer);
        timer = undefined;
        const p = profiles.list.find((x) => x.id === pendingFor);
        const sent = pending;
        if (!p || !Object.keys(sent).length) {
            pending = {};
            return;
        }
        // Shown until the saved profile arrives, so a field isn't drawn again without it.
        void changeProfile(p, sent).finally(() => {
            if (pendingFor !== p.id) return;
            pending = Object.fromEntries(Object.entries(pending).filter(([k, v]) => sent[k as keyof ProfileChanges] !== v));
        });
    }

    function show(id: string) {
        flush();
        blanks = 0;
        profiles.shown = id;
    }

    async function make() {
        flush();
        blanks = 0;
        await createProfile();
    }

    // The options as a field list, so Add Option offers those not picked as a node's does.
    const list = $derived<ItemsDescriptor>({
        id: 'options', name: 'Options', types: [], default_type: 'float', item_name: 'Option', fields: profiles.options
    });
    const picked = $derived({ items: { options: Object.keys(options).map((id) => ({ id, name: id, type: '' })) } } as unknown as GraphNodeData);
    const sockets = $derived(profiles.options.filter((f) => f.id in options).map(declaredInput));

    function setOption(p: ModelProfile | undefined, id: string, value: unknown, now = false) {
        stage(p, { options: { ...options, [id]: value } }, now);
    }

    function addOption(p: ModelProfile | undefined, id: string) {
        const f = profiles.options.find((x) => x.id === id);
        setOption(p, id, f?.default ?? null, true);
    }

    function removeOption(p: ModelProfile | undefined, id: string) {
        const rest = { ...options };
        delete rest[id];
        stage(p, { options: rest }, true);
    }

    function setModel(p: ModelProfile | undefined, i: number, value: string) {
        const next = [...models];
        if (i < next.length) next[i] = value;
        else if (value.trim()) {
            next.push(value);
            blanks = Math.max(0, blanks - 1);
        }
        stage(p, { models: next });
    }

    function removeModel(p: ModelProfile | undefined, i: number) {
        if (i >= models.length) blanks = Math.max(0, blanks - 1);
        else stage(p, { models: models.filter((_, k) => k !== i) }, true);
    }

    const text = (e: Event) => (e.currentTarget as HTMLInputElement | HTMLTextAreaElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && e.currentTarget instanceof HTMLInputElement) e.currentTarget.blur();
    };

</script>

<PrefSection id="model-profiles"
    title={t('Model Profiles')}
    description={tip("Options kept for a model and a use, as a model's makers publish settings for thinking, coding or writing. A Chat or Agent node's Profile, or an agent's, picks one of those for its model; an option set on the node wins over the profile's, and one neither sets is the model's own.")}
>
    {#if profiles.error}
        <div class="mp-error" role="alert">{t("Couldn't load the model profiles: {error}", { error: profiles.error })}</div>
    {/if}
    <PrefFields wide>
        <div class="mp-row mp-bottom">
            <div class="mp-grow">
                <Select label={t('Profile')} value={shown?.id ?? ''} options={choices} placeholder={t('No profiles yet')}
                    disabled={!choices.length} onchange={(o) => o && show(o.value)} />
            </div>
            <Button size="md" variant="outline" icon="lucide:plus" onclick={make}>{t('New')}</Button>
        </div>
        {#if !choices.length && profiles.loaded}
            <FieldHint>{t('No model profiles yet. New makes one.')}</FieldHint>
        {/if}

        {#if shown}
            {#key shown.id}
                <TextField label={t('Name')} value={mine.name ?? shown.name} onchange={(e) => stage(shown, { name: text(e) }, true)} onkeydown={stop} />
                <TextArea label={t('Description')} placeholder={t('What it’s for, such as thinking, coding or writing')} height="3.5rem"
                    value={mine.description ?? shown.description} onchange={(e) => stage(shown, { description: text(e) }, true)} onkeydown={stop} />

                <PrefSub title={t('Models')} description={models.length ? tip('Offered on Chat and Agent nodes, and by agents, for these models.') : tip('For every model, until one is added.')}>
                {#each [...models, ...Array(blanks).fill('')] as m, i (i)}
                    <div class="mp-row mp-bottom">
                        <div class="mp-grow">
                            <ModelWidget compact={false} label={t('Model')} kind="chat" placeholder={t('Choose a model')}
                                value={m} onchange={(v) => setModel(shown, i, v)} />
                        </div>
                        <Button size="md" variant="ghost" icon="lucide:x" tooltip={tip('Not for this model')} onclick={() => removeModel(shown, i)} />
                    </div>
                {/each}
                <div class="mp-row"><Button size="sm" variant="outline" icon="lucide:plus" onclick={() => (blanks += 1)}>{t('Add Model')}</Button></div>
                </PrefSub>

                <PrefSub title={t('Options')} description={sockets.length ? undefined : tip("None yet: the model's own settings, until one is added.")}>
                {#if sockets.length}
                    <div class="mp-options">
                        {#each sockets as s (s.id)}
                            <div class="mp-row mp-bottom" data-tooltip={s.description}>
                                <div class="mp-grow">
                                    <SocketWidget compact={false} socket={s} value={options[s.id]} onchange={(v) => setOption(shown, s.id, v)} />
                                </div>
                                <Button size="md" variant="ghost" icon="lucide:x" tooltip={tip('Take this option out')} onclick={() => removeOption(shown, s.id)} />
                            </div>
                        {/each}
                    </div>
                {/if}
                <div class="mp-row mp-spread">
                    <MenuButton label={t('Add Option')} icon="lucide:plus" size="sm" searchable
                        items={() => fieldMenu(picked, list, (id) => addOption(shown, id))} />
                    <Button size="sm" variant="ghost" icon="lucide:trash-2" onclick={() => shown && void deleteProfile(shown)}>{t('Delete Profile')}</Button>
                </div>
                </PrefSub>
            {/key}
        {/if}
    </PrefFields>
</PrefSection>

<style>

    .mp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .mp-bottom { align-items: flex-end; }

    .mp-spread { justify-content: space-between; }

    .mp-grow {
        flex:      1;
        min-width: 0;
    }

    .mp-options {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .mp-error { color: var(--colour-feedback-error-text); }

</style>
