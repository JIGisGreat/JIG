<!-- Read-only display of a socket value, used by Preview nodes and the results panel. -->
<script lang="ts">

    import BidiText from '#lib/components/BidiText.svelte';
    import Chart from '#lib/components/Chart.svelte';
    import ImageView from './ImageView.svelte';
    import MediaView from './MediaView.svelte';
    import { isImage } from './images.svelte.ts';
    import { isGeometry, isMaterial, type Viewable } from './preview-summary.ts';
    import { nodeDef } from './registry.svelte.ts';
    import { viewableItems } from './geometry.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value: unknown;
        type?: string;
    }

    let { value, type }: Props = $props();

    const is_colour = $derived(
        type === 'colour' && typeof value === 'string' && /^#[0-9a-f]{6,8}$/i.test(value)
    );

    type Message = { role: string; content: string };
    const is_message = (m: unknown): m is Message =>
        !!m && typeof m === 'object' && typeof (m as Message).role === 'string' && 'content' in m;
    // A chat history (the `messages` type) shows as a conversation.
    const messages = $derived(
        Array.isArray(value) && (type === 'messages' || (value.length > 0 && value.every(is_message)))
            ? (value as Message[])
            : null
    );

    // An image's reference, or a list of them, shows the pictures
    // (docs/graph/images/image-values.md#preview).
    const images = $derived(
        isImage(value) ? [value]
            : Array.isArray(value) && value.length > 0 && value.every(isImage) ? (value as string[])
            : null
    );

    // A geometry's or material's right-click opens it in a 3D Viewer
    // (docs/editors/3d-viewer.md#what-it-shows).
    function geometry_menu(e: MouseEvent, g: Viewable) {
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, viewableItems(g), isMaterial(g) ? t('Material') : t('Geometry'));
    }

    function format(v: unknown): string {
        if (v === null || v === undefined) return '—';
        if (typeof v === 'number') return String(Number(v.toFixed(6)));
        if (typeof v === 'string') return v;
        return JSON.stringify(v, null, 2);
    }

</script>

{#if type === 'chart'}
    <!-- A chart drawn (docs/graph/charts.md#preview). -->
    <Chart option={value} height="12rem" />
{:else if type === 'media' && value}
    <!-- Played, as it is or through a proxy (docs/nodes/media/recipes.md#playing-media). -->
    <MediaView {value} />
{:else if isGeometry(value)}
    <!-- Its counts, as Blender's socket inspection lists them
         (docs/nodes/geometry/the-value.md#preview). -->
    <div role="presentation" oncontextmenu={(e) => geometry_menu(e, value)}>
        <div class="vv-counts">
            {#each [[t('Points'), value.points], [t('Edges'), value.edges], [t('Faces'), value.faces], [t('Corners'), value.corners], [t('Instances'), value.instances]] as [name, n] (name)}
                <div class="vv-count-name">{name}</div><div class="vv-count">{Number(n).toLocaleString(locale())}</div>
            {/each}
        </div>
    </div>
{:else if isMaterial(value)}
    <!-- Its surface and nodes (docs/nodes/materials.md#preview). -->
    <div role="presentation" oncontextmenu={(e) => geometry_menu(e, value)}>
        <div class="vv-counts">
            <div class="vv-count-name">{t('Surface')}</div><div>{value.surface ? t.node(nodeDef(value.surface)?.label ?? value.surface, undefined, nodeDef(value.surface)?.label_context) : '—'}</div>
            <div class="vv-count-name">{t('Nodes')}</div><div class="vv-count">{Number(value.nodes).toLocaleString(locale())}</div>
            <div class="vv-count-name">{t('Images')}</div><div class="vv-count">{Number(value.images.length).toLocaleString(locale())}</div>
        </div>
    </div>
{:else if images}
    <ImageView refs={images} />
{:else if messages}
    <div class="vv-chat">
        {#each messages as m, i (i)}
            <div class="vv-msg vv-msg--{m.role}">
                <div class="vv-role">{m.role}</div>
                <div class="vv-content"><BidiText text={format(m.content)} /></div>
            </div>
        {:else}
            <span class="vv-empty">{t('No messages')}</span>
        {/each}
    </div>
{:else if is_colour}
    <span class="vv-colour">
        <span class="vv-swatch" style="--vv-colour: {value}"></span>
        {String(value).toUpperCase()}
    </span>
{:else}
    <!-- Bidirectional controls shown, so text reads in the order it's stored (`utils/bidi.ts`). -->
    <!-- JSON reads left to right in any language; text runs its own way. -->
    <div class="vv" dir={value !== null && typeof value === 'object' ? 'ltr' : 'auto'}><BidiText text={format(value)} /></div>
{/if}

<style>

    .vv {
        margin:      0;
        font-family: var(--font-family-mono);
        font-size:   inherit;
        white-space: pre-wrap;
        word-break:  break-word;
    }

    .vv-chat {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .vv-msg {
        padding:       var(--space-2xs) var(--space-xs);
        border-inline-start:   2px solid var(--colour-border-default);
    }

    .vv-msg--user      { border-inline-start-color: var(--colour-primary); }
    .vv-msg--assistant { border-inline-start-color: var(--colour-accent); }

    .vv-role {
        color:          var(--colour-text-tertiary);
        font-size:      var(--font-size-2xs);
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .vv-content {
        white-space: pre-wrap;
        word-break:  break-word;
    }

    .vv-empty { color: var(--colour-text-tertiary); }

    .vv-counts {
        display:               grid;
        grid-template-columns: auto auto;
        justify-content:       start;
        column-gap:            var(--space-sm);
        margin:                0;
    }

    .vv-count-name { color: var(--colour-text-secondary); }
    .vv-count { font-family: var(--font-family-mono); font-variant-numeric: tabular-nums; }

    .vv-colour {
        display:     inline-flex;
        align-items: center;
        gap:         var(--space-xs);
        font-family: var(--font-family-mono);
    }

    .vv-swatch {
        width:         1.5rem;
        height:        0.75rem;
        border-radius: var(--radius-sm);
        background:    var(--vv-colour);
    }

</style>
