<script lang="ts">

    type Ratio = '1:1' | '4:3' | '16:9' | '3:2' | '2:3' | '21:9';

    const ratio_map: Record<Ratio, string> = {
        '1:1':  '1 / 1',
        '4:3':  '4 / 3',
        '16:9': '16 / 9',
        '3:2':  '3 / 2',
        '2:3':  '2 / 3',
        '21:9': '21 / 9',
    };

    interface Props {
        src?:     string;
        alt?:     string;
        ratio?:   Ratio;
        rounded?: boolean;
        caption?: string;
        href?:    string;
        width?:   string;
        /** The link opens in a new tab, as one to another site does. */
        external?: boolean;
    }

    let {
        src,
        alt     = '',
        ratio   = '16:9',
        rounded = false,
        caption,
        href,
        width,
        external = false,
    }: Props = $props();

    const aspect = $derived(ratio_map[ratio]);

</script>

<figure
    class="th-root"
    class:th-rounded={rounded}
    style={width ? `width: ${width}` : undefined}
>
    {#if href}
        <a class="th-link" {href} target={external ? '_blank' : undefined} rel={external ? 'noopener noreferrer' : undefined}>
            <div class="th-frame" style="aspect-ratio: {aspect}">
                {#if src}
                    <img class="th-img" {src} {alt} loading="lazy" />
                {:else}
                    <div class="th-placeholder" aria-hidden="true"></div>
                {/if}
            </div>
        </a>
    {:else}
        <div class="th-frame" style="aspect-ratio: {aspect}">
            {#if src}
                <img class="th-img" {src} {alt} loading="lazy" />
            {:else}
                <div class="th-placeholder" aria-hidden="true"></div>
            {/if}
        </div>
    {/if}
    {#if caption}
        <figcaption class="th-caption">{caption}</figcaption>
    {/if}
</figure>

<style>

    .th-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        margin:         0;
        padding:        0;
    }

    .th-link {
        display:         block;
        text-decoration: none;
    }

    .th-frame {
        position:      relative;
        width:         100%;
        overflow:      hidden;
        border-radius: var(--radius-lg);
        background:    var(--colour-bg-subtle);
    }

    .th-rounded .th-frame { border-radius: var(--radius-circle); }

    .th-img {
        position:   absolute;
        inset:      0;
        width:      100%;
        height:     100%;
        object-fit: cover;
        display:    block;
        transition: transform var(--duration-fast) var(--ease-out);
    }

    .th-link:hover .th-img { transform: scale(1.04); }

    .th-placeholder {
        position: absolute;
        inset:    0;
        background: repeating-linear-gradient(
            -45deg,
            var(--colour-bg-subtle),
            var(--colour-bg-subtle) 4px,
            var(--colour-bg-surface) 4px,
            var(--colour-bg-surface) 8px
        );
        opacity: 0.5;
    }

    .th-caption {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
        text-align:  center;
    }

</style>
