<!-- The widget of a Marks socket (docs/ai/models/editing-images.md#segmenting): a button saying
     what's marked, whose Draw opens the picture the node's Image input gets in the pop-up Image
     Viewer to mark it (`editors/image/marking.svelte.ts`). The picture is what the node linked
     there gives, run up to (Run to Here, which the cache keeps), its reroutes followed. Each mark
     drawn is written to the node, an undo step of the workflow's. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CompactLabel from '#lib/components/CompactLabel.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { isImage } from '../images.svelte.ts';
    import { nodeEditorContext } from '../context.ts';
    import { nodeDef } from '../registry.svelte.ts';
    import { markCount, marksOf, startMarking } from '#lib/editors/image/marking.svelte.ts';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label:    string;
        value:    unknown;
        onchange: (value: unknown) => void;
        /** The node's id, in a node editor. */
        node?:    string;
        /** The input's id. */
        input?:   string;
    }

    let { label, value, onchange, node, input }: Props = $props();

    const ctx = nodeEditorContext();
    const count = $derived(markCount(marksOf(value)));
    let waiting = $state(false);

    /** The node and output that give the node's Image input, through any reroutes. */
    function source(): { id: string; output: string } | string {
        const editor = ctx!.editor;
        const n = node ? editor.node(node) : undefined;
        const image = n && editor.socketsOf(n).inputs.find((s) => s.type.id === 'image');
        let edge = image && editor.linksInto(n.id, image.handle)[0];
        const seen = new Set<string>();
        while (edge && !seen.has(edge.source)) {
            seen.add(edge.source);
            const from = editor.node(edge.source);
            if (!from || editor.kindOf(from) !== 'reroute') break;
            edge = editor.edges.find((e) => e.target === from.id);
        }
        if (!edge) return rpt('Link a picture into Image first, then draw on it.');
        const from = editor.node(edge.source);
        if (from && nodeDef(from.data.type)?.kind === 'group_input') return rpt('Draw on a picture from a node in this group: its Group Input has no picture until the group runs.');
        const out = editor.socket(edge.source, edge.sourceHandle);
        return out ? { id: edge.source, output: out.id } : rpt('Link a picture into Image first, then draw on it.');
    }

    /** Run up to the node giving the picture, then open it to mark. */
    async function draw() {
        if (!ctx || !node || !input || waiting) return;
        const { wf, editor } = ctx;
        const from = source();
        if (typeof from === 'string') return void report('info', from, {}, 4000);
        const path = editor.prefix + from.id;
        const before = wf.run.reached[path];
        waiting = true;
        const run = await wf.run.start({ viewer: path, cache: editor.cacheMode() });
        if (!run) return void (waiting = false);
        const id = node;
        const field = input;
        // Its outputs come when this run reaches it (one of the workflow's already going is
        // shown until it ends); this run ending without them failed.
        const stop = $effect.root(() => {
            $effect(() => {
                const got = wf.run.reached[path];
                const ended = wf.run.id === run && ['failed', 'cancelled', 'succeeded', 'idle'].includes(wf.run.status);
                if (got && got !== before) {
                    const ref = got[from.output];
                    waiting = false;
                    stop();
                    if (!isImage(ref)) return void report('info', rpt('What’s linked into Image gave no picture to draw on.'), {}, 4000);
                    startMarking(ref, { name: t('Marks'), workflow: wf.name },
                        () => marksOf(editor.node(id)?.data.values[field]),
                        (m) => editor.setValue(id, field, m));
                } else if (ended && wf.run.status !== 'idle') {
                    waiting = false;
                    stop();
                }
            });
        });
    }

</script>

<div class="mw">
    <CompactLabel text={label} fill />
    <Button
        size="xs" compact variant="outline" icon="lucide:crosshair"
        loading={waiting}
        disabled={!ctx || !node || ctx.editor.readonly}
        tooltip={ctx?.editor.readonly ? ctx.editor.readonlyWhy : tip('Draw: mark the picture in the Image Viewer, a point on what to include or a box round it')}
        onclick={() => void draw()}
    >{count ? t(['{n} mark', '{n} marks'], { n: count }) : t('Draw')}</Button>
    {#if count}
        <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Clear Marks')} disabled={!!ctx?.editor.readonly} onclick={() => onchange({ points: [], boxes: [] })} />
    {/if}
</div>

<style>

    .mw {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        height:      var(--control-compact-height);
        min-width:   0;
        font-size:   var(--control-compact-font-size);
    }

</style>
