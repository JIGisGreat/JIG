/* Material Preview's material worked out at a geometry's own points, for textures.spec.ts: the
   engine's binary glTF read as the 3D Viewer reads it, its material made as Material Preview
   makes it (`materialx-preview.ts`), and each of the file's points drawn as one pixel of a row,
   its position, normal and texture coordinates its own, into a float target read back. Loaded
   into the page by the browser suite through Vite, never by the app. */

import { FloatType, Mesh, BufferAttribute, BufferGeometry, OrthographicCamera, Scene, NoToneMapping, type Material } from 'three';
import { RenderTarget, WebGPURenderer, type NodeMaterial } from 'three/webgpu';
import { attribute, vec4 } from 'three/tsl';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MaterialXPreview } from '../src/lib/editors/view3d/materialx-preview.ts';

export interface Sampled {
	/** What the material gives at each point, linear RGB. */
	drawn: number[][];
	/** The attribute the engine stored on each point. */
	stored: number[][];
}

/** Each point of the file's first mesh, its material's colour there and its `name` attribute. */
export async function sampled(glb: ArrayBuffer, name: string, wait = 0): Promise<Sampled> {
	const gltf = await new GLTFLoader().parseAsync(glb, '');
	let mesh: Mesh | undefined;
	gltf.scene.traverse((o) => {
		if (!mesh && (o as Mesh).isMesh) mesh = o as Mesh;
	});
	if (!mesh) throw new Error('No mesh');
	const preview = new MaterialXPreview(gltf.parser, () => {});
	const own = mesh.material as Material;
	const made = (await preview.make([own])).get(own) as NodeMaterial | undefined;
	if (!made) throw new Error('No material made');
	if (wait) await new Promise((done) => setTimeout(done, wait));

	const source = mesh.geometry;
	const n = source.getAttribute('position').count;
	if (n > 4096) throw new Error('Too many points for one row');
	const geometry = new BufferGeometry();
	for (const key of ['position', 'normal', 'uv', name]) {
		const a = source.getAttribute(key);
		if (!a) continue;
		const out = new Float32Array(n * 3 * a.itemSize);
		for (let i = 0; i < n; i++) for (let c = 0; c < 3; c++) for (let k = 0; k < a.itemSize; k++) out[(i * 3 + c) * a.itemSize + k] = a.getComponent(i, k);
		geometry.setAttribute(key, new BufferAttribute(out, a.itemSize));
	}
	// A small triangle about each pixel's centre, so it alone is drawn.
	const clip = new Float32Array(n * 3 * 2);
	const corners = [[-0.4, -0.4], [0.8, -0.4], [-0.4, 0.8]];
	for (let i = 0; i < n; i++)
		for (let c = 0; c < 3; c++) {
			clip[(i * 3 + c) * 2] = ((i + 0.5 + corners[c][0]) / n) * 2 - 1;
			clip[(i * 3 + c) * 2 + 1] = corners[c][1] * 2;
		}
	geometry.setAttribute('clip', new BufferAttribute(clip, 2));
	made.vertexNode = vec4(attribute('clip', 'vec2'), 0, 1);
	const drawn = new Mesh(geometry, made);
	drawn.frustumCulled = false;
	const scene = new Scene();
	scene.add(drawn);

	const renderer = new WebGPURenderer({ antialias: false });
	await renderer.init();
	renderer.toneMapping = NoToneMapping;
	const target = new RenderTarget(n, 1, { type: FloatType });
	renderer.setRenderTarget(target);
	renderer.render(scene, new OrthographicCamera());
	const px = (await renderer.readRenderTargetPixelsAsync(target, 0, 0, n, 1)) as Float32Array;
	const stored = source.getAttribute(name);
	const out: Sampled = { drawn: [], stored: [] };
	for (let i = 0; i < n; i++) {
		out.drawn.push([px[i * 4], px[i * 4 + 1], px[i * 4 + 2]]);
		out.stored.push([0, 1, 2].map((k) => (k < stored.itemSize ? stored.getComponent(i, k) : 0)));
	}
	target.dispose();
	renderer.dispose();
	preview.dispose();
	return out;
}
