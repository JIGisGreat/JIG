<!-- AI settings, a tab each (pages.ts): JIG's models (ModelsSection) and how they load, Add Model (AddModel)
     (docs/ai/models/runtime.md#loading-by-demand), the model providers models are reached through
     (ConnectionsSection), the default model
     of each kind (docs/ai/models/connections.md#the-model-value), model profiles
     (ModelProfilesSection, docs/ai/models/nodes.md#model-profiles), the context models load with
     (docs/ai/context.md#the-context-window), and the agents' approval settings, how long chats' old versions are kept (docs/ai/context.md#branches) and Web Search's provider (docs/nodes/web.md#search-providers), which are environment variables
     (docs/architecture/deployment/settings.md#settings). With a project chosen (ProjectScope), only
     what a project can override: its default models, its tools' approval and its search provider
     (docs/library/projects.md#settings). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import { listOf } from '#lib/utils/list.ts';
    import { failure, message } from '#lib/app/errors.ts';
    import Button from '#lib/components/Button.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import { knownDefaults, models, setDefaultModel } from '#lib/graph/models.svelte.ts';
    import type { DefaultKind } from '#lib/graph/types.ts';
    import { knownSuggestions } from '#lib/graph/suggest.svelte.ts';
    import ModelWidget from '#lib/graph/widgets/ModelWidget.svelte';
    import ConnectionsSection from './ConnectionsSection.svelte';
    import AddModel from './AddModel.svelte';
    import ModelsSection from './ModelsSection.svelte';
    import ModelProfilesSection from './ModelProfilesSection.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import { environment, loadEnvironment, resetVariable, scope, setVariable } from './environment.svelte.ts';
    import { projectScope, setProjectDefault } from './project-scope.svelte.ts';

    onMount(loadEnvironment);

    // Agents (docs/ai/tools/approving.md): environment variables like every setting.
    const APPROVAL = 'JIG_TOOL_APPROVAL';
    const TIMEOUT = 'JIG_APPROVAL_TIMEOUT';
    const approval = $derived(environment.variables.find((v) => v.name === APPROVAL)?.value || 'ask');
    const timeout_min = $derived(Math.round(Number(environment.variables.find((v) => v.name === TIMEOUT)?.value || 3600) / 60));

    // Chats' old versions (docs/ai/context.md#branches): days, 0 until the chat is deleted.
    const KEEP_BRANCHES = 'JIG_KEEP_BRANCHES';
    const keep_days = $derived(Number(environment.variables.find((v) => v.name === KEEP_BRANCHES)?.value ?? 30));

    // Loading by demand (docs/ai/models/runtime.md#loading-by-demand): seconds, 0 until the room is
    // needed.
    const KEEP = 'JIG_KEEP_LOADED';
    const keep_min = $derived(Number(environment.variables.find((v) => v.name === KEEP)?.value || 300) / 60);
    // The context a model here loads with when none is set (docs/ai/context.md#the-context-window).
    const DEFAULT_CONTEXT = 'JIG_DEFAULT_CONTEXT';
    const default_context = $derived(Number(environment.variables.find((v) => v.name === DEFAULT_CONTEXT)?.value || 0));

    /** In a project, its own value, whatever Preferences' is: Use Preferences' clears it. */
    async function setSetting(name: string, value: string, fallback: string) {
        if (scope.project) await setVariable(name, value || fallback);
        else await (value && value !== fallback ? setVariable(name, value) : resetVariable(name));
    }

    /** Whether the chosen project sets a variable itself. */
    const projects = (name: string) => !!scope.project && environment.variables.some((v) => v.name === name && v.source === 'project');

    // Default models: each saved once typing in its field settles, not at every key; with a
    // project chosen, the project's.
    const defaults = $derived(scope.project ? projectScope.defaults.defaults : knownDefaults());
    const typing: Partial<Record<DefaultKind, ReturnType<typeof setTimeout>>> = {};
    function setDefault(kind: DefaultKind, value: string) {
        clearTimeout(typing[kind]);
        typing[kind] = setTimeout(() => {
            if (value.trim() === (defaults[kind] ?? '')) return;
            void (scope.project ? setProjectDefault(kind, value.trim()) : setDefaultModel(kind, value.trim()));
        }, 600);
    }
    const KINDS: { kind: DefaultKind; label: () => string }[] = [
        { kind: 'chat', label: () => t('Chat') },
        { kind: 'vision', label: () => t('Vision') },
        { kind: 'embedding', label: () => t('Embedding') },
        { kind: 'image', label: () => t('Image') },
        { kind: 'text_encoder', label: () => t('Text Encoder') },
        { kind: 'vae', label: () => t('VAE') },
        { kind: 'speech', label: () => t('Speech') },
        { kind: 'voice', label: () => t('Voice') }
    ];
    // Speech and Voice are files in JIG's speech_models/, not a connection's models: a Whisper
    // dictation hears with (docs/editors/window/status-bar.md#dictation), and a Phonon replies are
    // read aloud by (docs/editors/chat/composer.md#reading-aloud).
    const speechFiles = $derived([{ value: '', label: t('None') }, ...knownSuggestions('speech_models').map((s) => ({ value: s.value, label: s.label }))]);
    // Image is one of JIG's image model files, a diffusion model or a checkpoint, as a model value
    // (jig:diffusion_models/z.safetensors); a diffusion model needs a text encoder and a VAE
    // beside it, offered only then, as the engine says (`needs`).
    const imageFiles = $derived.by(() => {
        const files = (folder: string, description: string) =>
            knownSuggestions(folder).map((s) => ({ value: `jig:${folder}/${s.value}`, label: s.label, description }));
        const found = [{ value: '', label: t('None') }, ...files('diffusion_models', t('Diffusion model')), ...files('checkpoints', t('Checkpoint'))];
        const value = defaults.image ?? '';
        return value && !found.some((o) => o.value === value) ? [...found, { value, label: value }] : found;
    });
    const partFiles = (folder: string) => [{ value: '', label: t('None') }, ...knownSuggestions(folder).map((s) => ({ value: s.value, label: s.label }))];
    const needs = $derived((scope.project ? projectScope.defaults.needs : models.needs) ?? []);
    const ownKinds = $derived(scope.project ? KINDS.filter((k) => projectScope.defaults.own[k.kind]) : []);

    // Web Search (docs/nodes/web.md#search-providers): the provider chosen, empty for whichever is
    // set up, the engine's to work out; a SearXNG server's address, and a Tavily key, a secret
    // that goes to its variable and leaves the field.
    const PROVIDER = 'JIG_SEARCH_PROVIDER';
    const SEARXNG = 'JIG_SEARXNG_URL';
    const TAVILY = 'JIG_TAVILY_API_KEY';
    const SEARCH = [PROVIDER, SEARXNG, TAVILY];
    const provider = $derived(environment.variables.find((v) => v.name === PROVIDER)?.value ?? '');
    const searxng = $derived(environment.variables.find((v) => v.name === SEARXNG)?.value ?? '');
    const tavilySet = $derived(environment.variables.some((v) => v.name === TAVILY && (v.locked || !!v.value)));
    const providers = $derived([
        { value: '', label: t('Automatic'), description: t("SearXNG when its server is set, else Tavily when its key is. With neither, Web Search says to set one up.") },
        { value: 'searxng', label: t('SearXNG'), description: t('A SearXNG server of your own, through its JSON API.') },
        { value: 'tavily', label: t('Tavily'), description: t('A search API, with an API key of your own; its free plan gives 1,000 searches a month.') },
        { value: 'duckduckgo', label: t("DuckDuckGo's Results Page (not an official API, may break)"), description: t("Reads the page DuckDuckGo makes for people, not an API, which may change or refuse at any time; when it does, the search fails.") }
    ]);
    let searchTest = $state<{ busy: boolean; ok?: boolean; message?: string }>({ busy: false });

    async function changeProvider(value: string) {
        if (value === provider) return;
        await (value || scope.project ? setVariable(PROVIDER, value) : resetVariable(PROVIDER));
        searchTest = { busy: false };
    }

    async function changeSearxng(value: string) {
        const v = value.trim();
        if (v === searxng) return;
        await (v || scope.project ? setVariable(SEARXNG, v) : resetVariable(SEARXNG));
        searchTest = { busy: false };
    }

    async function clearTavily() {
        await resetVariable(TAVILY);
        searchTest = { busy: false };
    }

    async function changeTavily(el: HTMLInputElement) {
        const v = el.value.trim();
        el.value = '';
        if (!v) return;
        await setVariable(TAVILY, v);
        searchTest = { busy: false };
    }

    async function checkSearch() {
        searchTest = { busy: true };
        try {
            const res = await fetch('/api/web/search?q=Blender%20node%20editor&count=3');
            const body = await res.json().catch(() => null);
            const service = body?.service ?? '';
            searchTest = res.ok
                ? { busy: false, ok: true, message: body.results[0]
                    ? t(['{service} gave {n} result, the first “{title}”.', '{service} gave {n} results, the first “{title}”.'], { service, n: body.results.length, title: body.results[0].title })
                    : t(['{service} gave {n} result.', '{service} gave {n} results.'], { service, n: body.results.length }) }
                : { busy: false, ok: false, message: (await failure(res, body)).message };
        } catch (e) {
            searchTest = { busy: false, ok: false, message: message(e) };
        }
    }

</script>

{#snippet usePreferences(names: string[], clear: () => void)}
    {#if names.length}
        <div class="ai-own">
            <FieldHint>{t('This project sets its own {names}.', { names: listOf(names) })}</FieldHint>
            <Button size="xs" variant="ghost" icon="lucide:undo-2" onclick={clear}>{t("Use Preferences'")}</Button>
        </div>
    {/if}
{/snippet}

{#snippet sameEverywhere()}
    <div class="ai-scope"><FieldHint>{t("Model providers, JIG's models, model profiles and how models load are the same in every project. A project uses its own keys by setting their variables in Environment with it chosen.")}</FieldHint></div>
{/snippet}

<PrefTab id="models">
{#if scope.project}
    {@render sameEverywhere()}
{:else}
<ModelsSection />

<PrefSection id="loading"
    title={t('Loading')}
    description={tip("Models on this machine, JIG's and those of a provider running here, share its GPU: one that won't fit beside those loaded unloads the least recently used first, never one in use. Saved as JIG_KEEP_LOADED and JIG_DEFAULT_CONTEXT.")}
>
    <PrefFields wide>
        <NumberField
            integer
            label={t('Keep Models Loaded (minutes)')}
            value={keep_min}
            min={0}
            onchange={(v) => void setSetting(KEEP, String(Math.max(0, Math.round(Number(v) * 60))), '300')}
        />
        <FieldHint>{t('A model left unused this long is unloaded, giving its memory back; at 0 it stays until another needs the room. A provider on another machine keeps its own setting.')}</FieldHint>
        <NumberField
            integer
            label={t('Context When Not Set (tokens)')}
            value={default_context}
            min={0}
            step={1024}
            onchange={(v) => void setSetting(DEFAULT_CONTEXT, String(Math.max(0, Math.round(Number(v)))), '0')}
        />
        <FieldHint>{t('The context a model here is loaded with when its Context Length is 0: at 0, the most that fits on the GPU beside it, up to what it was trained with; a number keeps room free for other models. A bigger context costs memory while loaded.')}</FieldHint>
    </PrefFields>
</PrefSection>
{/if}
</PrefTab>

<PrefTab id="add-model">
{#if scope.project}
    {@render sameEverywhere()}
{:else}
    <AddModel />
{/if}
</PrefTab>

<PrefTab id="model-providers">
{#if scope.project}
    {@render sameEverywhere()}
{:else}
    <ConnectionsSection />
{/if}
</PrefTab>

<PrefTab id="default-models">
<PrefSection id="default-models"
    title={t('Default Models')}
    description={tip("The model a model field left empty uses: a Chat or Agent node's, an agent's, Embed's. Given pictures, an empty field uses Vision's when Chat's model can't see. Image is what Load Diffusion Model or Load Checkpoint loads with its file left empty, and a diffusion model's Text Encoder and VAE what Load Text Encoder and Load VAE do. Speech is the Whisper dictation hears with, Voice the Phonon replies are read aloud by.")}
>
    <PrefFields wide>
        <ModelWidget compact={false} label={t('Chat')} kind="chat" placeholder={t('None')} value={defaults.chat ?? ''} onchange={(v) => setDefault('chat', v)} />
        <ModelWidget compact={false} label={t('Vision')} kind="vision" placeholder={t('None')} value={defaults.vision ?? ''} onchange={(v) => setDefault('vision', v)} />
        <ModelWidget compact={false} label={t('Embedding')} kind="embedding" value={defaults.embedding ?? ''} onchange={(v) => setDefault('embedding', v)} />
        <Select label={t('Image')} options={imageFiles} value={defaults.image ?? ''} onchange={(o) => o && setDefault('image', o.value)} />
        {#if needs.includes('text_encoder')}
            <Select label={t('Text Encoder')} options={partFiles('text_encoders')} value={defaults.text_encoder ?? ''} onchange={(o) => o && setDefault('text_encoder', o.value)} />
        {/if}
        {#if needs.includes('vae')}
            <Select label={t('VAE')} options={partFiles('vae')} value={defaults.vae ?? ''} onchange={(o) => o && setDefault('vae', o.value)} />
        {/if}
        <Select label={t('Speech')} options={speechFiles} value={defaults.speech ?? ''} onchange={(o) => o && setDefault('speech', o.value)} />
        <Select label={t('Voice')} options={speechFiles} value={defaults.voice ?? ''} onchange={(o) => o && setDefault('voice', o.value)} />
        {@render usePreferences(ownKinds.map((k) => k.label()), () => ownKinds.forEach((k) => void setProjectDefault(k.kind, '')))}
        <FieldHint>{t("A model is picked from a connection's list, which a field names as the connection's id and the model's name (jig:qwen3-8b-Q4_K_M).")}</FieldHint>
    </PrefFields>
</PrefSection>
</PrefTab>

<PrefTab id="model-profiles">
{#if scope.project}
    {@render sameEverywhere()}
{:else}
    <ModelProfilesSection />
{/if}
</PrefTab>

<PrefTab id="agents">

<PrefSection id="agents"
    title={t('Agents')}
    description={tip("When an agent wants to use a tool that changes things (writes a file, runs a command, changes your data), it can ask you first. Each tool in an agent's Tools can choose; this is for those that say Default. Saved as JIG_TOOL_APPROVAL and JIG_APPROVAL_TIMEOUT.")}
>
    <PrefFields wide>
        <Select
            label={t('Ask before a tool changes things')}
            value={approval}
            options={[
                { value: 'ask', label: t('Always Ask') },
                { value: 'once', label: t('Ask Once per Chat') },
                { value: 'never', label: t('Never Ask') }
            ]}
            onchange={(o) => o && void setSetting(APPROVAL, o.value, 'ask')}
        />
        <NumberField
            integer
            label={t('Unanswered questions count as Deny after (minutes)')}
            value={timeout_min}
            min={1}
            onchange={(v) => void setSetting(TIMEOUT, String(Math.max(1, Math.round(Number(v))) * 60), '3600')}
        />
        <FieldHint>{t('Questions from chats show in the chat; those from automations and tasks show as a toast and in the run queue.')}</FieldHint>
        {@render usePreferences([APPROVAL, TIMEOUT].filter(projects), () => [APPROVAL, TIMEOUT].filter(projects).forEach((n) => void resetVariable(n)))}
        {#if !scope.project}
        <NumberField
            label={t('Keep Old Branches (days)')}
            value={keep_days}
            integer
            min={0}
            onchange={(v) => void setSetting(KEEP_BRANCHES, String(Math.max(0, Math.round(Number(v)))), '30')}
        />
        <FieldHint>{t("Editing a message or regenerating a reply keeps the old version beside the new. One no longer shown is deleted after this many days, by the Clear Old Branches automation; at 0 it's kept until the chat is deleted. Saved as JIG_KEEP_BRANCHES.")}</FieldHint>
        {/if}
    </PrefFields>
</PrefSection>

<PrefSection id="web-search"
    title={t('Web Search')}
    description={tip("The provider the Web Search node, and so agents, search the web through: a SearXNG server, or Tavily with an API key of your own. Without one set up, a search says to set one up here. Saved as JIG_SEARCH_PROVIDER, JIG_SEARXNG_URL and JIG_TAVILY_API_KEY.")}
>
    <PrefFields wide>
        <Select
            label={t('Search Provider')}
            value={provider}
            options={providers}
            onchange={(o) => o && void changeProvider(o.value)}
        />
        {#if provider === '' || provider === 'searxng'}
            <TextField
                label={t('SearXNG Server')}
                placeholder={t('Not set')}
                value={searxng}
                onchange={(e) => void changeSearxng((e.currentTarget as HTMLInputElement).value)}
                onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
            />
            <FieldHint>{t('Its address, such as http://searxng.lan:8080. Its settings.yml must allow JSON (search › formats: [html, json]).')}</FieldHint>
        {/if}
        {#if provider === '' || provider === 'tavily'}
            <TextField
                label={t('Tavily API Key')}
                type="password"
                placeholder={tavilySet ? t('Set: type to replace it') : t('Not set')}
                value=""
                onchange={(e) => void changeTavily(e.currentTarget as HTMLInputElement)}
                onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
            />
            {#if tavilySet}
                <div class="ai-row"><Button size="sm" variant="ghost" tooltip={t('Remove the saved Tavily API key')} onclick={clearTavily}>{t('Clear Key')}</Button></div>
            {/if}
            <FieldHint>{t("From your account at tavily.com. Kept as a secret, sealed and never logged.")}</FieldHint>
        {/if}
        {@render usePreferences(SEARCH.filter(projects), () => SEARCH.filter(projects).forEach((n) => void resetVariable(n)))}
        <div class="ai-row"><Button size="sm" variant="outline" loading={searchTest.busy} onclick={checkSearch}>{t('Test Search')}</Button></div>
        {#if searchTest.message}
            <div role="status"><FieldHint variant={searchTest.ok ? 'success' : 'error'}>{searchTest.message}</FieldHint></div>
        {/if}
    </PrefFields>
</PrefSection>
</PrefTab>

<style>

    .ai-row { display: flex; }

    .ai-own {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ai-scope { max-width: 28rem; }


</style>
