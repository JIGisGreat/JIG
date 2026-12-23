<!-- Blender's Preferences › Save & Load (docs/editors/preferences/save-and-load.md): autosave,
     saved with the layout with the other Interface settings; and what new assets get for their
     Author, Licence and Copyright, the engine's settings (environment variables), as it gives them;
     and the asset libraries (`AssetLibrariesSection.svelte`). -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onMount } from 'svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { AUTOSAVE_MINUTES, interfacePrefs } from '#lib/app/interface.svelte.ts';
    import { ASSET_DEFAULTS } from '#lib/editors/assets/library.svelte.ts';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import PrefFields from './PrefFields.svelte';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import AssetLibrariesSection from './AssetLibrariesSection.svelte';
    import { environment, loadEnvironment, resetVariable, setVariable } from './environment.svelte.ts';

    onMount(loadEnvironment);

    const FIELDS = [
        { get label() { return t('Author'); }, name: ASSET_DEFAULTS.author, get placeholder() { return t('Your name'); } },
        { get label() { return t('Licence'); }, name: ASSET_DEFAULTS.licence, get placeholder() { return t('CC-BY-4.0, MIT…'); } },
        { get label() { return t('Copyright'); }, name: ASSET_DEFAULTS.copyright, get placeholder() { return t('© 2026 Your name'); } }
    ];

    const valueOf = (name: string) => environment.variables.find((v) => v.name === name)?.value ?? '';

    // Empty goes back to the system's value, or none.
    async function change(name: string, value: string) {
        const v = value.trim();
        if (v !== valueOf(name)) await (v ? setVariable(name, v) : resetVariable(name));
    }

</script>

<PrefTab id="saving">
<PrefSection id="auto-save" title={t('Auto Save')} description={tip('Workflows, texts, prompts, skills and widgets are saved by hand (Ctrl+S). With Auto Save on, every one with unsaved changes is also saved on a timer: the document itself, so Undo still takes a change back but the saved version has it. Agents, tasks, automations, chats, dashboards and the database are always saved as they change.')}>
    <PrefFields>
        <Switch label={t('Auto Save')} checked={interfacePrefs.autosave} onchange={(v) => (interfacePrefs.autosave = v)} />
        <NumberField
            integer
            label={t('Timer (minutes)')}
            min={AUTOSAVE_MINUTES.min}
            max={AUTOSAVE_MINUTES.max}
            step={1}
            disabled={!interfacePrefs.autosave}
            value={interfacePrefs.autosave_minutes}
            onchange={(v) => (interfacePrefs.autosave_minutes = Math.min(AUTOSAVE_MINUTES.max, Math.max(AUTOSAVE_MINUTES.min, Math.round(v))))}
        />
        <FieldHint>{t('A new text with no file yet waits for Save, which asks where it goes.')}</FieldHint>
    </PrefFields>
</PrefSection>

</PrefTab>

<PrefTab id="assets">
<PrefSection id="assets" title={t('Assets')} description={tip("What something gets for its Author, Licence and Copyright when it's marked as an asset, or made as one (a prompt, a skill, an agent), if nothing gives it its own. It can be changed afterwards like any other metadata. Saved as JIG_ASSET_AUTHOR, JIG_ASSET_LICENCE and JIG_ASSET_COPYRIGHT.")}>
    <PrefFields>
        {#each FIELDS as f (f.name)}
            <TextField
                label={f.label}
                placeholder={f.placeholder}
                value={valueOf(f.name)}
                onchange={(e) => void change(f.name, (e.currentTarget as HTMLInputElement).value)}
                onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
            />
        {/each}
    </PrefFields>
</PrefSection>

<AssetLibrariesSection />
</PrefTab>
