<!-- The design system's display components as a widget's (./display.ts), each drawn from its
     properties: a Divider, the status ones (Alert, Callout, Empty State, Spinner), the data ones
     (Meter, Progress Ring, Stars, Chart), the lists (Timeline, Feed Item, Link List, Tag Group) and the
     media (Avatar, Avatar Group, Thumbnail, QR Code, Shape). A picture from the web loads only when asked,
     as an Image's does; a link goes to the web or an email, in a new tab, and on a published page
     to the site's own pages too, in the same tab (./site-links.ts). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Alert from '#lib/components/Alert.svelte';
    import Avatar from '#lib/components/Avatar.svelte';
    import AvatarGroup from '#lib/components/AvatarGroup.svelte';
    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import Callout from '#lib/components/Callout.svelte';
    import Chart from '#lib/components/Chart.svelte';
    import Divider from '#lib/components/Divider.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import FeedItem from '#lib/components/FeedItem.svelte';
    import LinkList from '#lib/components/LinkList.svelte';
    import Meter from '#lib/components/Meter.svelte';
    import ProgressRing from '#lib/components/ProgressRing.svelte';
    import QrCode from '#lib/components/QrCode.svelte';
    import RatingDisplay from '#lib/components/RatingDisplay.svelte';
    import Shape from '#lib/components/Shape.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import TagGroup from '#lib/components/TagGroup.svelte';
    import Thumbnail from '#lib/components/Thumbnail.svelte';
    import Timeline from '#lib/components/Timeline.svelte';
    import { pictureAllowed, pictureHost, pictureShown, PRINTED, PRINTED_PICTURE, printing } from '#lib/components/web-pictures.svelte.ts';
    import { asChart, hasNumbers, withData } from './chart-data.ts';
    import { shapeColour, textColour } from './colours.ts';
    import { linkItems, people, tagItems, timelineItems, variantOf } from './display-items.ts';
    import { placeOf, siteLink } from './site-links.ts';
    import { listOf, type LayoutComponent, type WidgetInstance } from './layouts.svelte.ts';
    import { pictureUrl } from './values.ts';
    import DisplayPlaceholder from './DisplayPlaceholder.svelte';

    interface Props {
        inst:     WidgetInstance;
        c:        LayoutComponent;
        edit:     boolean;
        surface?: string;
    }

    let { inst, c, edit, surface }: Props = $props();

    /** On a published page, where its links go to the site's other pages too
        (docs/library/sites/publishing.md#links-to-the-sites-pages). */
    const place = $derived(placeOf(inst.scope));
    const p = (id: string) => inst.prop(c, id);
    const linked = $derived(siteLink(p('link'), place));
    const str = (id: string) => String(p(id) ?? '');
    const num = (id: string, fallback = 0) => (Number.isFinite(Number(p(id))) ? Number(p(id)) : fallback);
    /** Pixels, within reason. */
    const px = (id: string, least: number, at: number) => `${Math.max(least, Math.min(1024, Math.round(num(id, at)) || at))}px`;

    const remote = (src: string) => /^https?:\/\//i.test(src.trim());

    /** The remote picture clicked to load, as an Image's. */
    let shown = $state('');

    /** Whether a picture waits to be asked for: one from the web not yet allowed. */
    const asks = (src: string) => remote(src) && shown !== src.trim() && !pictureAllowed(src);

    /** A picture as it's shown, or '' while it waits: an avatar shows its initial instead. Rendered,
        one from the web is an empty frame, as the other skipped pictures are. */
    const picture = (src: string) => (!src.trim() ? '' : asks(src) ? (printing.on ? PRINTED_PICTURE : '') : pictureUrl(src));

    function showPicture(src: string) {
        shown = src.trim();
        pictureShown(shown);
    }

    const items = $derived(listOf(p('items')));
    /** A Posts list drawn inside JIG: why it shows nothing, and its items opening their posts. */
    const note = $derived(inst.postsNote(c));
    const opens = $derived(inst.listsPosts(c));
    const links = $derived(linkItems(items, place).map((l, i) => (opens ? { ...l, disabled: undefined, onclick: () => inst.openPost(c, items[i]) } : l)));

    /** A Meter's best value, at the part Best names. */
    function optimum(): number {
        const better = str('better');
        return better === 'low' ? num('min') : better === 'middle' ? (num('low') + num('high')) / 2 : num('max', 100);
    }

</script>

{#snippet none(what: string)}
    {#if edit}<div class="dw-empty">{what}</div>{/if}
{/snippet}

{#if c.type === 'divider'}
    <div class="dw-divider"><Divider thickness={str('thickness') as 'sm'} colour={str('colour') as 'normal'} /></div>
{:else if c.type === 'alert'}
    <div class="dw-text" translate="no">
        <Alert {surface} variant={str('variant') as 'info'} title={str('title') || undefined} description={str('description') || undefined} action_label={str('action') || undefined} onaction={() => inst.fire(c, 'action')} />
    </div>
{:else if c.type === 'callout'}
    <div class="dw-text" translate="no"><Callout {surface} variant={str('variant') as 'neutral'} title={str('title') || undefined} description={str('description') || undefined} /></div>
{:else if c.type === 'emptystate'}
    <div class="dw-text" translate="no"><EmptyState icon={str('icon') || undefined} title={str('title')} description={str('description') || undefined} /></div>
{:else if c.type === 'spinner'}
    <div class="dw-own"><Spinner size={px('size', 8, 24)} colour={textColour(str('colour'), 'accent')} /></div>
{:else if c.type === 'meter'}
    <Meter value={num('value')} min={num('min')} max={num('max', 100)} low={num('low')} high={num('high')} optimum={optimum()} label={str('label') || undefined} show_value={!!p('show')} unit={str('unit') || undefined} />
{:else if c.type === 'progressring'}
    <div class="dw-own">
        <ProgressRing value={num('value')} max={num('max', 100) || 100} size={Number.parseInt(px('size', 16, 64))} thickness={Number.parseInt(px('thickness', 1, 6))} colour={str('colour') ? textColour(str('colour'), 'accent') : undefined} show_label={!!p('show')} label={str('label') || undefined} />
    </div>
{:else if c.type === 'stars'}
    {@const count = Math.max(0, Math.round(num('count')))}
    <div class="dw-own"><RatingDisplay value={num('value')} max={Math.max(1, Math.round(num('max', 5)))} size={px('size', 8, 16)} show_count={count > 0} {count} /></div>
{:else if c.type === 'chart'}
    {@const rows = listOf(p('data'))}
    {#if !rows.length && c.props.data && c.props.data.kind !== 'static'}
        <!-- Its Data bound, and none yet: the chart's own made-up rows would read as the data. -->
        <DisplayPlaceholder icon="lucide:chart-column" label={edit ? t('No data yet') : undefined} style="width: 100%; height: {px('chart_height', 80, 240)}" />
    {:else if rows.length && !hasNumbers(rows)}
        <DisplayPlaceholder icon="lucide:chart-column" label={edit ? t('Nothing to draw: the rows have no numbers. Each series takes a column of numbers.') : undefined} style="width: 100%; height: {px('chart_height', 80, 240)}" />
    {:else}
        <div class="dw-chart" translate="no">
            <Chart option={withData(asChart(p('chart')), rows)} height={px('chart_height', 80, 240)} aria_label={str('label') || undefined} />
        </div>
    {/if}
{:else if note && (c.type === 'timeline' || c.type === 'linklist')}
    <div class="dw-empty">{note}</div>
{:else if c.type === 'timeline'}
    {#if items.length}
        <div class="dw-text" translate="no"><Timeline items={timelineItems(items)} compact={!!p('compact')} /></div>
    {:else}
        {@render none(t('No items'))}
    {/if}
{:else if c.type === 'feeditem'}
    <div class="dw-text" translate="no">
        <FeedItem
            title={str('title')}
            body={str('body') || undefined}
            time={str('time') || undefined}
            avatar_name={str('name') || undefined}
            avatar_src={picture(str('picture')) || undefined}
            icon={str('icon') || undefined}
            variant={variantOf(str('variant'))}
            read={!!p('read')}
            href={linked.href || undefined}
            external={linked.external}
        />
    </div>
{:else if c.type === 'linklist'}
    {#if items.length}
        <div class="dw-text" translate="no"><LinkList items={links} divided={!!p('divided')} compact={!!p('compact')} across={str('direction') === 'across'} breadcrumbs={!!p('breadcrumbs')} label={p('breadcrumbs') ? t('Breadcrumbs') : undefined} /></div>
    {:else}
        {@render none(t('No links'))}
    {/if}
{:else if c.type === 'taggroup'}
    {@const tags = tagItems(items, str('colour'))}
    {#if tags.length}
        <div class="dw-text" translate="no">
            <TagGroup>
                {#each tags as tag, i (i)}<div role="listitem"><Badge text={tag.text} colour={tag.colour as 'neutral'} /></div>{/each}
            </TagGroup>
        </div>
    {:else}
        {@render none(t('No tags'))}
    {/if}
{:else if c.type === 'avatar'}
    {@const badge = str('badge')}
    <div class="dw-own">
        <Avatar
            name={str('name') || undefined}
            profile_picture={picture(str('picture')) || undefined}
            icon={str('icon') || 'lucide:user'}
            size={px('size', 16, 40)}
            badge={badge === 'none' ? undefined : (badge as 'dot')}
            badge_count={Math.max(0, Math.round(num('count')))}
            badge_status={str('status') as 'success'}
        />
    </div>
{:else if c.type === 'avatargroup'}
    {@const all = people(items)}
    {@const most = Math.max(1, Math.round(num('max', 5)))}
    {#if all.length}
        <div class="dw-own">
            <AvatarGroup size={px('size', 16, 36)} extra={all.length - most}>
                {#each all.slice(0, most) as who, i (i)}
                    <Avatar name={who.name || undefined} profile_picture={picture(who.picture) || undefined} size={px('size', 16, 36)} />
                {/each}
            </AvatarGroup>
        </div>
    {:else}
        {@render none(t('No people'))}
    {/if}
{:else if c.type === 'thumbnail'}
    {@const src = str('src')}
    {#if src.trim() && asks(src) && printing.on}
        <DisplayPlaceholder icon="lucide:image" style={PRINTED} />
    {:else if src.trim() && asks(src)}
        <div><Button size="xs" compact variant="ghost" icon="lucide:image" onclick={() => showPicture(src)}>{t('Show picture from {host}', { host: pictureHost(src) })}</Button></div>
    {:else}
        <div class="dw-text" translate="no">
            <Thumbnail src={picture(src) || undefined} caption={str('caption') || undefined} ratio={str('ratio') as '16:9'} rounded={!!p('rounded')} href={linked.href || undefined} external={linked.external} />
        </div>
    {/if}
{:else if c.type === 'qrcode'}
    {#if str('value')}
        <div class="dw-own"><QrCode value={str('value')} size={px('size', 48, 160)} aria_label={t('QR code')} /></div>
    {:else}
        {@render none(t('Nothing to encode'))}
    {/if}
{:else if c.type === 'shape'}
    {@const kind = str('kind') === 'ellipse' || str('kind') === 'line' ? (str('kind') as 'line') : 'rectangle'}
    <div class="dw-shape" class:is-line={kind === 'line'}>
        <Shape
            {kind}
            colour={shapeColour(str('colour'))}
            outline={shapeColour(str('outline'))}
            thickness={Math.min(256, Math.max(0, num('thickness', 2)))}
            dashes={str('dashes') === 'dashed' || str('dashes') === 'dotted' ? (str('dashes') as 'dashed') : 'solid'}
            corners={Math.max(0, num('corners'))}
            direction={['down', 'down-right', 'up-right'].includes(str('direction')) ? (str('direction') as 'down') : 'across'}
            arrows={['start', 'end', 'both'].includes(str('arrows')) ? (str('arrows') as 'end') : 'none'}
            opacity={Math.min(100, Math.max(0, num('opacity', 100))) / 100}
        />
    </div>
{/if}

<style>

    /* Drawn at its own size, at the start of its box. */
    .dw-own {
        display:     flex;
        align-items: flex-start;
    }

    .dw-text { display: contents; }

    /* As wide as its box. */
    .dw-chart { min-inline-size: 0; }

    .dw-divider {
        display:        flex;
        flex-direction: column;
        justify-content: center;
        min-height:     var(--space-sm);
    }

    .dw-divider :global(hr) {
        width:  100%;
        margin: 0;
        border: none;
    }

    /* Its box's size; in a widget's flow, a band's height at least, or a line's room. */
    .dw-shape {
        display:    flex;
        min-height: var(--space-3xl);
    }

    .dw-shape.is-line { min-height: var(--space-md); }

    .dw-empty {
        padding:       var(--space-2xs) var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-tertiary);
        font-size:     var(--font-size-xs);
    }

</style>
