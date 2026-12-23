<script lang="ts">

    type Shape = 'text' | 'circle' | 'rect';

    interface Props {
        shape?:  Shape;
        width?:  string;
        height?: string;
        lines?:  number;
    }

    let {
        shape  = 'text',
        width  = '100%',
        height = shape === 'circle' ? '2.5rem' : '1rem',
        lines  = 1,
    }: Props = $props();

</script>

{#if shape === 'text' && lines > 1}
    <div class="sk-lines" aria-hidden="true">
        {#each Array(lines) as _, i}
            <div
                class="sk-block sk-text"
                style="width: {i === lines - 1 ? '65%' : width}; height: {height};"
            ></div>
        {/each}
    </div>
{:else}
    <div
        class="sk-block sk-{shape}"
        style="width: {width}; height: {height};"
        aria-hidden="true"
    ></div>
{/if}

<style>

    .sk-block {
        background:    var(--colour-border-default);
        border-radius: var(--radius-sm);
        animation:     sk-pulse 1.6s ease-in-out infinite;
    }

    .sk-text   { border-radius: var(--radius-sm); }
    .sk-rect   { border-radius: var(--radius-md); }
    .sk-circle { border-radius: 50%; }

    .sk-lines {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          100%;
    }

    @keyframes sk-pulse {
        0%, 100% { opacity: 1;    }
        50%       { opacity: 0.4; }
    }

</style>
