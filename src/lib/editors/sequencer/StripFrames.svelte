<!-- A movie or image strip's thumbnails (docs/editors/sequencer.md#thumbnails), as Blender's
     Video Sequencer draws them: the frames along the strip in view, each as wide as the file's
     shape makes it at the strip's height, a picture the same one again and again. -->
<script lang="ts">

    import { aspectOf, frameUrl } from './frames.svelte.ts';
    import { frameSize, frameSlots } from './frames.ts';

    interface Props {
        /** The strip's file. */
        source: string;
        /** A picture, the same at every time. */
        still:  boolean;
        /** Where the strip starts in its lane, in pixels, and the lane's width. */
        x:      number;
        lane:   number;
        /** Its length and where it starts in its file, in frames. */
        length: number;
        offset: number;
        zoom:   number;
        /** The sequence's frames a second. */
        rate:   number;
    }

    let { source, still, x, lane, length, offset, zoom, rate }: Props = $props();

    let height = $state(0);
    const aspect = $derived(aspectOf(source));
    const width = $derived(aspect && height ? height * aspect : 0);
    const size = $derived(frameSize(width * (window.devicePixelRatio || 1), height * (window.devicePixelRatio || 1)));
    const slots = $derived(width && rate > 0 ? frameSlots(x, length, offset, zoom, lane, width) : []);

    function failed(e: Event) {
        (e.currentTarget as HTMLImageElement).style.visibility = 'hidden';
    }

</script>

<div class="sf" bind:clientHeight={height} aria-hidden="true">
    {#each slots as s (s.left)}
        <img class="sf-frame" src={frameUrl(source, still ? 0 : s.frame / rate, size)} style:left="{s.left}px" style:width="{width}px" alt="" decoding="async" draggable="false" onerror={failed} />
    {/each}
</div>


<style>

    .sf {
        position:       absolute;
        inset:          0;
        overflow:       hidden;
        pointer-events: none;
    }

    .sf-frame {
        position:   absolute;
        top:        0;
        height:     100%;
        object-fit: cover;
    }

</style>
