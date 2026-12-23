<script lang="ts">

    import Icon    from './Icon.svelte';
    import Spinner from './Spinner.svelte';
    import Button  from './Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';

    export interface FileInfo {
        name: string;
        size: number;
        src:  string;
        type: string;
    }

    interface Props {
        file?:         FileInfo;
        accept?:       string;
        title?:        string;
        description?:  string;
        change_label?: string;
        remove_label?: string;
        loading?:      boolean;
        onchange?:     (event: { type: 'upload' | 'remove'; file: FileInfo | null }) => void;
        /** Takes the file itself instead, unread, and the zone stays empty for the next: for
            files too big to read into the page (a model, gigabytes). */
        onfile?:       (file: File) => void;
    }

    let {
        file,
        accept        = '*/*',
        title,
        description,
        change_label,
        remove_label,
        loading       = false,
        onchange,
        onfile,
    }: Props = $props();

    /** The file shown: the one given, until one is dropped or removed. */
    let current_file = $derived<FileInfo | undefined>(file);
    let is_dragging  = $state(false);
    let input_el     = $state<HTMLInputElement | undefined>();

    function truncate(name: string): string {
        if (name.length <= 100) return name;
        const ext  = name.split('.').pop() ?? '';
        const stem = name.slice(0, 100 - ext.length - 3);
        return stem + '...' + ext;
    }

    async function process_file(f: File) {
        if (onfile) {
            onfile(f);
            if (input_el) input_el.value = '';
            return;
        }
        const src = await new Promise<string>((resolve) => {
            const reader   = new FileReader();
            reader.onload  = (e) => resolve(e.target?.result as string ?? '');
            reader.onerror = ()  => resolve('');
            reader.readAsDataURL(f);
        });
        const info: FileInfo = { name: f.name, size: f.size, type: f.type, src };
        current_file = info;
        onchange?.({ type: 'upload', file: info });
        if (input_el) input_el.value = '';
    }

    function on_file_change(e: Event) {
        const f = (e.target as HTMLInputElement).files?.[0];
        if (f) process_file(f);
    }

    function on_dragover(e: DragEvent) {
        e.preventDefault();
        is_dragging = true;
    }

    function on_dragleave(e: DragEvent) {
        const el      = e.currentTarget as HTMLElement;
        const related = e.relatedTarget as Node | null;
        if (!el.contains(related)) is_dragging = false;
    }

    function on_drop(e: DragEvent) {
        e.preventDefault();
        is_dragging = false;
        const f = e.dataTransfer?.files[0];
        if (f) process_file(f);
    }

    function remove_file() {
        current_file = undefined;
        onchange?.({ type: 'remove', file: null });
        if (input_el) input_el.value = '';
    }

    const is_image = $derived(current_file?.type.startsWith('image/') ?? false);

</script>

<div
    class="dropzone"
    class:dragging={is_dragging}
    ondragover={on_dragover}
    ondragleave={on_dragleave}
    ondrop={on_drop}
    role="region"
    aria-label={t('File upload')}
>
    <input
        bind:this={input_el}
        type="file"
        accept={accept}
        onchange={on_file_change}
        class="file-input"
    />

    {#if loading}
        <div class="state-loading">
            <Spinner />
        </div>
    {:else if current_file}
        <div class="preview">
            {#if is_image}
                <div
                    class="preview-thumb"
                    style="background-image: url('{current_file.src}');"
                    role="img"
                    aria-label={current_file.name}
                ></div>
            {/if}
            <div class="preview-info" class:centred={!is_image}>
                <div class="preview-meta">
                    <div class="preview-name">
                        {#if !is_image}
                            <Icon icon="lucide:folder" size="var(--font-size-md)" colour="var(--colour-text-secondary)" />
                        {/if}
                        <span class="file-name">{truncate(current_file.name)}</span>
                    </div>
                    <span class="file-size">{bytes(current_file.size)}</span>
                </div>
                <div class="preview-actions">
                    <Button variant="outline" size="sm" onclick={() => input_el?.click()}>
                        {#snippet prefix()}
                            <Icon icon="lucide:refresh-cw" size="var(--font-size-sm)" colour="var(--colour-text-secondary)" />
                        {/snippet}
                        {change_label ?? t('Change')}
                    </Button>
                    <Button variant="outline" size="sm" onclick={remove_file}>
                        {#snippet prefix()}
                            <Icon icon="lucide:minus" size="var(--font-size-sm)" colour="var(--colour-text-secondary)" />
                        {/snippet}
                        {remove_label ?? t('Remove')}
                    </Button>
                </div>
            </div>
        </div>
    {:else}
        <div
            class="drop-area"
            role="button"
            tabindex="0"
            onclick={() => input_el?.click()}
            onkeydown={(e) => e.key === 'Enter' && input_el?.click()}
        >
            <Icon icon="lucide:cloud-upload" size="1.75rem" colour="var(--colour-text-secondary)" />
            <p class="drop-title">{title ?? t('Drag and drop your file here, or browse')}</p>
            <p class="drop-desc">{description ?? tip('Max 5 MB')}</p>
        </div>
    {/if}
</div>

<style>

    .dropzone {
        position:        relative;
        display:         flex;
        align-items:     center;
        justify-content: center;
        border:          var(--border-width-md) dashed var(--colour-border-default);
        border-radius:   var(--radius-xl);
        min-height:      11.25rem;
        width:           100%;
        max-width:       39.5rem;
        transition:      border-color var(--duration-fast) var(--ease-out),
                         background   var(--duration-fast) var(--ease-out);
        overflow:        hidden;
    }

    .dropzone:has(.drop-area):hover,
    .dropzone.dragging {
        border-color: var(--colour-accent);
        background:   var(--colour-state-hover);
    }

    .file-input {
        display: none;
    }

    /* ---- Loading ---- */

    .state-loading {
        display:         flex;
        align-items:     center;
        justify-content: center;
        padding:         var(--space-xl);
    }

    /* ---- Empty / drop area ---- */

    .drop-area {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-2xs);
        width:           100%;
        padding:         var(--space-xl);
        cursor:          pointer;
    }

    .drop-title {
        margin:      0;
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        text-align:  center;
    }

    .drop-desc {
        margin:     0;
        font-size:  var(--font-size-xs);
        color:      var(--colour-text-secondary);
        text-align: center;
    }

    /* ---- Preview ---- */

    .preview {
        display:     flex;
        align-items: center;
        gap:         var(--space-lg);
        padding:     var(--space-xl);
        width:       100%;
        min-height:  11.25rem;
    }

    .preview-thumb {
        flex-shrink:         0;
        width:               8rem;
        height:              8rem;
        border-radius:       var(--radius-lg);
        border:              var(--border-width-sm) solid var(--colour-border-default);
        background-size:     cover;
        background-position: center;
        background-repeat:   no-repeat;
        background-color:    var(--colour-state-hover);
    }

    .preview-info {
        display:         flex;
        flex-direction:  column;
        justify-content: space-between;
        flex:            1;
        min-width:       0;
        height:          8rem;
    }

    .preview-info.centred {
        align-items:     center;
        justify-content: center;
        gap:             var(--space-md);
        height:          auto;
    }

    .preview-meta {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .preview-info.centred .preview-meta {
        align-items: center;
    }

    .preview-name {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .file-name {
        font-size:           var(--font-size-sm);
        font-weight:         var(--font-weight-semibold);
        color:               var(--colour-text-secondary);
        word-break:          break-all;
        display:             -webkit-box;
        -webkit-line-clamp:  3;
        line-clamp:          3;
        -webkit-box-orient:  vertical;
        overflow:            hidden;
    }

    .file-size {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    .preview-actions {
        display:   flex;
        gap:       var(--space-sm);
        flex-wrap: wrap;
    }

</style>
