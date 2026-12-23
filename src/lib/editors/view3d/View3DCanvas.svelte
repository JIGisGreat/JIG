<!-- The 3D Viewer's canvas: Threlte's, drawn only when something changes, by the scene's own
     task through the view transform rather than Threlte's render. Imported only when a 3D Viewer
     has something to show, so three.js loads with the first one (docs/editors/3d-viewer.md). Its
     renderer is three's WebGPURenderer, which draws with WebGL 2 where WebGPU isn't, its output
     left linear as the view pass encodes it. -->
<script lang="ts">

    import { Canvas } from '@threlte/core/webgpu';
    import { LinearSRGBColorSpace, NoToneMapping } from 'three';
    import { WebGPURenderer } from 'three/webgpu';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import type { Navigation } from './navigation.svelte.ts';
    import type { ModelInfo, SceneApi } from './scene-model.ts';
    import View3DScene from './View3DScene.svelte';

    interface Props {
        area:    AreaLeaf;
        nav:     Navigation;
        value:   string;
        changes: number;
        api:     SceneApi;
        onmodel: (info: ModelInfo | null) => void;
        onerror: (why: string) => void;
    }

    let { area, nav, value, changes, api, onmodel, onerror }: Props = $props();

    // Smoothed by the view pass's samples, so the canvas itself needn't be.
    const make = (canvas: HTMLCanvasElement) => new WebGPURenderer({ canvas, alpha: true, antialias: false, powerPreference: 'high-performance' });

</script>

<Canvas createRenderer={make} autoRender={false} renderMode="on-demand" toneMapping={NoToneMapping} colorSpace={LinearSRGBColorSpace} shadows={false}>
    <View3DScene {area} {nav} {value} {changes} {api} {onmodel} {onerror} />
</Canvas>
