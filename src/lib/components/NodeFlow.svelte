<script lang="ts">

    import { setContext }  from 'svelte';
    import type { Snippet } from 'svelte';

    interface Props {
        status?:   'active' | 'default';
        children?: Snippet;
    }

    let { status = 'active', children }: Props = $props();

    setContext<() => 'active' | 'default'>('nf_status', () => status);

</script>

<div class="nf-root">
    {@render children?.()}
</div>

<!-- See `src/lib/styles/components/nodeflow.css` for styling -->