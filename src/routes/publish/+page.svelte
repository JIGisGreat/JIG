<!-- The publish page (docs/library/sites/publishing.md#publishing-a-page): a Page, or a post's Web
     Template (#posts), as Publish Page's own browser opens it, signed in by its one-time pass, as
     the print page is. It asks the engine
     what to draw (`/api/print`: the layout, its parameters' values and what its data sources
     gave, and the site's theme and side for a Page with none of its own), draws it still with the
     Layout Editor's components, flowing at the window's width, or at its page size, centred, and
     takes what it drew (`publish-snapshot.ts`) into `window.jigPublished` for the engine to
     read, saying on <html> when it's done (`data-print`), as the print page does. A Page in a
     Web Template is drawn through every template around it (`chain`, innermost first,
     #templates-in-templates), each level's own components in the slots of the one around it; a
     post's template's Content slot is given its Body (`slots`). Its links to
     the site's pages are made from where it's published and where each page is (`at`, `links`,
     `site-links.ts`), and the pages it used are told to the engine (`links`). A job for the
     site's missing page draws the design system's 404 page in the site's theme instead. -->
<script lang="ts">

    import { onMount, setContext, tick } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { chartsDrawn } from '#lib/components/chart-drawing.ts';
    import ErrorPage from '#lib/components/ErrorPage.svelte';
    import { motion } from '#lib/components/motion.svelte.ts';
    import { webPictures } from '#lib/components/web-pictures.svelte.ts';
    import { describe } from '#lib/editors/layout/components.ts';
    import { padStyle } from '#lib/editors/layout/layout-style.ts';
    import { chainEffects, chainPicture, chainStyle, chainTheme } from '#lib/editors/layout/chain-look.ts';
    import SurfaceEffects from '#lib/editors/layout/SurfaceEffects.svelte';
    import { childrenOf, findLayout, loadLayoutDoc, loadLayouts, type WidgetInstance } from '#lib/editors/layout/layouts.svelte.ts';
    import { pageLook, type Look } from '#lib/editors/layout/page-look.ts';
    import PrintPage from '#lib/editors/layout/PrintPage.svelte';
    import { pageForm } from '#lib/editors/layout/page-forms.ts';
    import { unusedOnPage } from '#lib/editors/layout/page-still.ts';
    import { snapshot } from '#lib/editors/layout/publish-snapshot.ts';
    import { still, type Gave, type Values } from '#lib/editors/layout/still.ts';
    import { publishing } from '#lib/editors/layout/site-links.ts';
    import { sidesCss } from '#lib/editors/layout/side-css.ts';
    import { SLOT_FILL, type SlotFill } from '#lib/editors/layout/slot-fill.ts';
    import { bodySlot, slotFills, slotsIn } from '#lib/editors/layout/slots.ts';
    import type { LayoutComponent, LayoutInfo } from '#lib/editors/layout/layout-types.ts';
    import WidgetNode from '#lib/editors/layout/WidgetNode.svelte';
    import { applyFonts, loadFonts } from '#lib/editors/theme/fonts.svelte.ts';
    import { loadThemes } from '#lib/editors/theme/themes.svelte.ts';

    interface Copy {
        values: Values;
        sources?: Gave;
        inner?: Record<string, Gave>;
        /** A Page's Web Template's values and what its sources gave, by its key. */
        templates?: Record<string, Values>;
        template_sources?: Record<string, Gave>;
        template_inner?: Record<string, Record<string, Gave>>;
        /** What a template's slots are given, by name: a post's Body, for Content. */
        slots?: Record<string, string>;
        /** What its Posts lists, and its templates', were given, by the layout's key and the
            components down to each (docs/library/sites/building-a-site.md#posts-lists). */
        lists?: Record<string, Record<string, unknown>>;
    }

    interface Job {
        layout:    string;
        copies:    Copy[];
        theme:     string | null;
        side:      'light' | 'dark' | 'both';
        /** The Web Templates it's drawn in, innermost first, by key. */
        chain?:    string[];
        /** Where it's published, and where each of the site's pages is, by target
            (docs/library/sites/publishing.md#links-to-the-sites-pages). */
        at?:       string;
        links?:    Record<string, string>;
        /** Its language's home and its versions in the site's languages
            (docs/library/sites/languages.md#published-in-each-language). */
        language_home?: string;
        versions?: Record<string, string>;
        /** The site's missing page instead
            (docs/library/sites/publishing-basics.md#a-missing-page): the design system's 404, its
            button going to `home`, the path the site is served under. */
        missing?:  boolean;
        home?:     string;
    }

    let inst = $state<WidgetInstance>();
    /** The instances of the Web Templates around it, outermost first. */
    let templates = $state<WidgetInstance[]>([]);
    let given = $state<Record<string, string>>({});
    let theme = $state<Look>();
    let page = $state<HTMLElement>();
    /** Where the missing page's button goes, while it's the missing page that's drawn. */
    let missing = $state<string | null>(null);

    const def = $derived(inst?.def);
    const none: ReadonlySet<string> = new Set();
    /** Every level, outermost first, the layout itself last. */
    const levels = $derived(inst ? [...templates, inst] : []);
    const last = $derived(levels.length - 1);
    const comps = (i: number): LayoutComponent[] => levels[i]?.def?.components ?? [];
    const slots = $derived(levels.map((_, i) => slotsIn(comps(i))));
    const fills = $derived(levels.map((_, i) => (i < last ? slotFills(childrenOf(comps(i + 1), null), slots[i]) : new Map<string, LayoutComponent[]>())));
    /** Level `i` and those drawn after it, while each has no slots for the next. */
    const after = (i: number): number[] => {
        const out = [i];
        while (out[out.length - 1] < last && !slots[out[out.length - 1]].length) out.push(out[out.length - 1] + 1);
        return out;
    };

    // A flowing page's levels' Backgrounds over each other, each one's Padding in the slots of
    // the one around it; a sized one draws its own.
    const look = $derived(inst && !def?.page ? chainStyle(levels, (i) => slots[i].length > 0) : '');
    // Its effects, kept in the reader's window: the innermost level's that sets any.
    const effects = $derived(inst && !def?.page ? chainEffects(levels) : []);
    // And its Fixed picture, kept in the window with them (#background).
    const picture = $derived(inst && !def?.page ? chainPicture(levels) : null);
    /** A post's Body, as a Markdown component of its template's, for its slot. */
    const body = $derived<LayoutComponent | undefined>(
        def?.type !== 'page' && given.Content !== undefined ? { id: 'jig-body', type: 'markdown', parent: null, props: { text: { kind: 'static', value: given.Content } }, on: {} } : undefined
    );
    setContext<SlotFill>(SLOT_FILL, {
        fills: (x) => { const i = levels.indexOf(x); return i >= 0 && (i < last || !!body); },
        fill,
        pad: (x) => { const i = levels.indexOf(x); return i >= 0 && i < last ? padStyle((id) => levels[i + 1].surface(id)) : ''; }
    });
    /** Its theme, as a stylesheet of its own: pages in one theme share it. A site on both sides
        has both, the reader's system or choice picking (docs/library/sites/publishing-basics.md#light-and-dark). */
    const themed = $derived(
        !theme ? '' : theme.side === 'both' ? sidesCss('.pub', pageLook({ ...theme, side: 'light' }), pageLook({ ...theme, side: 'dark' })) : `.pub { ${pageLook(theme)} }`
    );

    const root = document.documentElement;
    const frame = () => new Promise((done) => requestAnimationFrame(done));

    function pictures(): Promise<unknown> {
        const waiting = [...document.images].filter((img) => !img.complete);
        return Promise.all(waiting.map((img) => new Promise((done) => {
            img.addEventListener('load', done, { once: true });
            img.addEventListener('error', done, { once: true });
        })));
    }

    /** What went wrong while drawing, which leaves nothing drawn: a page nested too deeply to draw
        (Markdown many levels deep) overflows the browser's stack. */
    let failed: unknown = null;
    const noted = (e: ErrorEvent | PromiseRejectionEvent) => void (failed ??= 'error' in e ? e.error : e.reason);
    function nothingDrawn(): Error {
        const text = failed instanceof Error ? `${failed.name}: ${failed.message}` : String(failed ?? '');
        if (/maximum call stack|too much recursion/i.test(text)) {
            return new Error('This page is nested too deeply to draw: something in it, such as Markdown or a list, goes too many levels deep. Make it shallower and publish it again.');
        }
        return new Error(failed ? `Nothing was drawn: ${text}` : 'Nothing was drawn');
    }

    onMount(async () => {
        window.addEventListener('error', noted);
        window.addEventListener('unhandledrejection', noted);
        root.setAttribute('data-theme', 'light');
        motion.preferred = true;
        // A published page's pictures from the web are the reader's to load, so they're drawn.
        webPictures.ask = 'never';
        try {
            const res = await fetch('/api/print');
            if (!res.ok) throw new Error(((await res.json().catch(() => null)) as { detail?: string } | null)?.detail ?? `engine responded ${res.status}`);
            const job = (await res.json()) as Job;
            if (job.missing) return await drawMissing(job);
            await Promise.all([loadFonts(), loadThemes(), loadLayouts(), loadLayoutDoc(job.layout), ...(job.chain ?? []).map((k) => loadLayoutDoc(k))]);
            applyFonts();
            const found = findLayout(job.layout);
            if (found?.type !== 'page' && found?.type !== 'web_template' && found?.type !== 'page_template') throw new Error(found ? `${found.name} isn't a Page or a Web Template` : `There's no layout ${job.layout}`);
            const [copy] = job.copies;
            const webs = [...(job.chain ?? [])].reverse().map((k) => {
                const got = findLayout(k);
                if (got?.type !== 'web_template') throw new Error(`There's no web template ${k}`);
                return got;
            });
            theme = chainTheme([...webs, found], { theme: job.theme, side: job.side });
            given = copy?.slots ?? {};
            // Its links to the site's pages, made relative to where it is; what it uses is noted.
            publishing.place = { at: job.at ?? '/', links: job.links ?? {}, used: new Set(), home: job.language_home ?? '/', versions: job.versions ?? {} };
            publishing.both = theme?.side === 'both';
            templates = webs.map((web, i) => still(web.key, copy?.templates?.[web.key] ?? {}, copy?.template_sources?.[web.key], `publish/template/${i}`, copy?.template_inner?.[web.key], copy?.lists?.[web.key]));
            inst = still(job.layout, copy?.values ?? {}, copy?.sources, 'publish', copy?.inner, copy?.lists?.[job.layout]);
            const sheet = document.createElement('style');
            sheet.id = 'jig-theme';
            sheet.textContent = themed;
            document.head.append(sheet);
            await tick();
            await document.fonts.ready;
            await pictures();
            await chartsDrawn();
            await frame();
            await frame();
            if (!page) throw nothingDrawn();
            // Its own and its template's, each read through its instance.
            const drawn: [LayoutInfo, WidgetInstance][] = [[found, inst], ...webs.map((web, i): [LayoutInfo, WidgetInstance] => [web, templates[i]])];
            const forms = drawn.flatMap(([w, i]) => w.components.filter((c) => c.type === 'form').map((f) => pageForm(w.components, f, (x, id) => i.prop(x, id), publishing.place)));
            // What a reader can't use: its controls and those of the widgets it shows, and the
            // data sources that never run (docs/library/sites/forms.md#what-a-visitor-can-use).
            const control = (type: string) => describe(type).group === 'Controls';
            const stuck = drawn.flatMap(([w, i]) => unusedOnPage(w, findLayout, control, (x, id) => i.prop(x, id)).map(({ widget, component, source }) => {
                const what = component ? `${describe(component.type).label} (${component.id})` : `Data source “${source!.name}”`;
                return widget === found ? what : `${what} in “${widget.name}”`;
            }));
            const shot = await snapshot(page, stuck, themed);
            const links = [...(publishing.place?.used ?? [])];
            (window as unknown as { jigPublished: unknown }).jigPublished = { ...shot, forms: forms.map(({ names: _, ...f }) => f), links };
            root.dataset.pages = '1';
            root.dataset.print = 'ready';
        } catch (e) {
            failed ??= e;
            root.dataset.printError = (/maximum call stack|too much recursion/i.test(String(e)) ? nothingDrawn() : e instanceof Error ? e : new Error(String(e))).message;
            root.dataset.print = 'error';
        }
    });

    /** The site's missing page, in the site's theme, taken as a page is, with its title. */
    async function drawMissing(job: Job) {
        await Promise.all([loadFonts(), loadThemes()]);
        applyFonts();
        theme = { theme: job.theme, side: job.side };
        missing = job.home ?? '/';
        const sheet = document.createElement('style');
        sheet.id = 'jig-theme';
        sheet.textContent = themed;
        document.head.append(sheet);
        await tick();
        await document.fonts.ready;
        await frame();
        await frame();
        if (!page) throw nothingDrawn();
        const shot = await snapshot(page, [], themed);
        (window as unknown as { jigPublished: unknown }).jigPublished = { ...shot, title: t('Page not found') };
        root.dataset.pages = '1';
        root.dataset.print = 'ready';
    }

</script>

<svelte:head>
    <title>{def ? def.name : t('Publish')}</title>
</svelte:head>

{#if missing !== null}
    <div class="pub" bind:this={page} translate="no">
        <ErrorPage status={404} home={missing} random={false} />
    </div>
{:else if inst && def}
    <div class="pub" class:pub--sized={!!def.page} style={look} bind:this={page} translate="no">
        {#if def.page}
            <PrintPage {inst} size={def.page} components={def.components} {theme} />
        {:else}
            {#if effects.length || picture}<SurfaceEffects layers={effects} {picture} flowing />{/if}
            <div class="pub-flow">
                {#each after(0) as j (j)}
                    {@render level(j, childrenOf(comps(j), null))}
                {/each}
            </div>
        {/if}
    </div>
{/if}

{#snippet level(i: number, list: LayoutComponent[])}
    {#each list as c (c.id)}
        <WidgetNode inst={levels[i]} {c} edit={false} marked={none} />
    {/each}
{/snippet}

<!-- What fills a level's slot: the next level's own components for it (and what's drawn after a
     level with no slots), or a post's Body in its template's Content, or the first. -->
{#snippet fill(of: WidgetInstance, key: string)}
    {@const i = levels.indexOf(of)}
    {#if i >= 0 && i < last}
        {@render level(i + 1, fills[i].get(key) ?? [])}
        {#if !slots[i + 1].length && i + 1 < last && key === bodySlot(slots[i])}
            {#each after(i + 1).slice(1) as j (j)}
                {@render level(j, childrenOf(comps(j), null))}
            {/each}
        {/if}
    {:else if i === last && body && key === bodySlot(slots[i])}
        <WidgetNode inst={of} c={body} edit={false} marked={none} />
    {/if}
{/snippet}

<style>

    :global(html),
    :global(body) {
        margin:  0;
        padding: 0;
    }

    /* The page fills the reader's window, on its theme's ground. */
    .pub {
        position:    relative;
        isolation:   isolate;
        box-sizing:  border-box;
        /* The window's width, whatever is wider inside it (a Carousel's strip). */
        width:       100%;
        min-width:   0;
        min-height:  100vh;
        background:  var(--colour-bg-base);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-primary);
    }

    .pub--sized {
        display:         flex;
        justify-content: center;
        align-items:     flex-start;
        padding:         0;
    }

    /* One that flows is a column as tall as the window, growing with what's in it, so a Height
       of Fill takes the free space, no less than what's in it, as the Layout Editor shows it. */
    .pub:not(.pub--sized) {
        display:        flex;
        flex-direction: column;
    }

    .pub-flow {
        display:        flex;
        flex-direction: column;
        flex:           1 0 auto;
        gap:            var(--space-xs);
    }

</style>
