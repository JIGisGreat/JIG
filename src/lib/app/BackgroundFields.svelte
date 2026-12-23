<!-- One level's background (docs/editors/window/backgrounds.md): a picture, its dim and blur, and
     the effects over it, each under its own heading. Used by Preferences › Themes (all editors, and each editor type) and an
     area's Editor Settings. What a level leaves unset comes from the one under it (`under`), and
     shows as that. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import SubHeading from '#lib/components/SubHeading.svelte';
    import { choosePicture } from '#lib/editors/files/file-dialog.svelte.ts';
    import { layered, ownLayers, type Backdrop, type Background } from './appearance.svelte.ts';
    import EffectStack from './EffectStack.svelte';
    import { backgroundUrl } from './picture-urls.ts';
    import PictureFields from './PictureFields.svelte';
    import { engineCall } from './engine.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** This level's own settings. */
        value:    Background;
        /** What the level under it gives; for the bottom level, the defaults. */
        under:    Backdrop;
        /** The level under it, by name ("Preferences", "All Editors"); none for the bottom. */
        inherit?: string;
        /** What it's behind, for the file dialog's title and tooltips ("this Tasks editor"). */
        what:     string;
        /** Side panels; a page-wide form leaves it off (labels above, bigger controls). */
        compact?: boolean;
        /** Offers "Same as …" under the fields; a page that offers it beside its own picker doesn't. */
        same?:    boolean;
        onchange: (next: Background) => void;
    }

    let { value, under, inherit, what, compact = true, same = true, onchange }: Props = $props();

    // Picture and Effects' headings, under the level's own (Background, All Editors).
    const head_size = $derived(compact ? 'var(--font-size-2xs)' : 'var(--font-size-xs)');

    const shown = $derived(layered(under, value));
    const picture = $derived(backgroundUrl(shown.picture));
    const own_picture = $derived(value.picture !== undefined);

    function set(changes: Background) {
        const next: Background = { ...value, ...changes };
        // Effects saved before stacks are the stack's own once it's changed.
        if ('layers' in changes) delete next.effects;
        for (const k of Object.keys(next) as (keyof Background)[]) if (next[k] === undefined) delete next[k];
        onchange(next);
    }

    function choose() {
        choosePicture({
            title: t('Background for {what}', { what }),
            action: t('Use Picture'),
            action_icon: 'lucide:image',
            onpick: async (path) => {
                const got = await engineCall<{ picture: string }>('POST', '/api/backgrounds', { path });
                if (got) set({ picture: got.picture });
            }
        });
    }

    const picture_text = $derived(
        own_picture ? (picture ? t('Picture') : t('No picture'))
        : t('{level} ({value})', { level: inherit ?? '', value: picture ? t('Picture') : t('None') })
    );

</script>

<div class="bgf" class:is-regular={!compact}>
    <SubHeading text={t('Picture')} icon="lucide:image" size={head_size} icon_colour="var(--colour-text-secondary)" />
    <div class="bgf-picture">
        {#if picture}
            <img class="bgf-thumb" src={picture} alt="" />
        {/if}
        <div class="bgf-name" class:is-inherited={!own_picture && inherit}>{picture_text}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:image" tooltip={tip('Choose a picture to show behind {what}', { what })} onclick={choose}>{picture ? t('Change') : t('Choose')}</Button>
        {#if picture}
            <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('No picture')} tooltip={tip('Show no picture behind {what}', { what })} onclick={() => set({ picture: inherit ? null : undefined })} />
        {/if}
        {#if inherit && own_picture}
            <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" aria_label={t('Picture from {level}', { level: inherit })} tooltip={tip("Show {level}'s picture", { level: inherit })} onclick={() => set({ picture: undefined })} />
        {/if}
    </div>
    <PictureFields {compact} dim={shown.dim} blur={shown.blur} disabled={!picture} oninput={set} />
    <div class="bgf-rule"></div>
    <SubHeading text={t('Effects')} icon="lucide:sparkles" size={head_size} icon_colour="var(--colour-text-secondary)" />
    <EffectStack {compact} {inherit} {what} value={ownLayers(value, under.layers)} under={under.layers} onchange={(layers) => set({ layers })} />
    {#if inherit && same}
        <Button size="xs" compact variant="ghost" icon="lucide:rotate-ccw" disabled={!Object.keys(value).length} tooltip={tip("Show {level}'s background: picture, dim, blur and effects", { level: inherit })} onclick={() => onchange({})}>{t('Same as {level}', { level: inherit })}</Button>

    {/if}
</div>

<style>

    .bgf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .bgf.is-regular { gap: var(--space-sm); }

    /* A rule between the picture and the effects over it. */
    .bgf-rule {
        margin-top: var(--space-xs);
        border-top: var(--border-width-sm) solid var(--colour-border-default);
    }

    .bgf-picture {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }

    .bgf-thumb {
        width:         2.5rem;
        height:        1.5rem;
        object-fit:    cover;
        border-radius: var(--radius-sm);
        flex-shrink:   0;
    }

    .bgf-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-size:     var(--control-compact-font-size);
    }

    .is-regular .bgf-thumb { width: 4rem; height: 2.5rem; }
    .is-regular .bgf-name  { font-size: inherit; }

    .bgf-name.is-inherited { color: var(--colour-text-secondary); }

</style>
