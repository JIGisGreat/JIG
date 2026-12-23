/* A geometry as the 3D Viewer draws it (docs/editors/3d-viewer.md#shading): the engine's binary
   glTF read by three.js's loader and turned Z up, as Blender's importer turns it, each of the
   scene's nodes a part (the geometry's instances, in order), a node of many placings of one mesh
   (`gltf_instancing.py`, one instanced mesh) a part for each, and its meshes drawn as the shading
   asks: Wireframe, Solid in one of Blender's colours, or Material Preview, their own materials:
   each one's MaterialX document drawn (`materialx-preview.ts`), glTF's model of it until then. */

import {
	Box3, BufferGeometry, Color, DoubleSide, Float32BufferAttribute, Group, InstancedBufferAttribute, LinearSRGBColorSpace, LineBasicMaterial, LineSegments,
	Matrix4, MeshBasicMaterial, MeshStandardMaterial, Raycaster, RenderTarget, Vector2,
	type InstancedMesh, type Line, type Material, type Mesh, type Object3D, type OrthographicCamera, type PerspectiveCamera, type Points,
	type Texture
} from 'three';
import type { WebGPURenderer } from 'three/webgpu';
import { GLTFLoader, type GLTFParser } from 'three/addons/loaders/GLTFLoader.js';
import { cssHexes } from '#lib/utils/css_colour.ts';
import { MaterialXPreview } from './materialx-preview.ts';
import type { Shading, SolidColour } from './view3d-space.svelte.ts';
import type { Vec3 } from './view3d-view.ts';

/** One of the geometry's parts: its name as the file gave it, and its box, Z up. */
export interface PartInfo {
	name: string;
	min: Vec3;
	max: Vec3;
}

/** What the viewer tells the editor once a geometry is drawn. */
export interface ModelInfo {
	parts: PartInfo[];
	min: Vec3;
	max: Vec3;
	triangles: number;
}

/** What the editor asks of the scene (`View3DScene.svelte`): the part under a point of the view,
    from -1 to 1 each way, read back from the GPU. */
export interface SceneApi {
	pick?: (x: number, y: number) => Promise<number | null>;
}

/** The viewer's colours, its theme's (`styles/components/view3d.css`): Solid's Single colour,
    the selected and active parts' outlines, Wireframe's lines and the axes. */
export interface SceneColours {
	single: string;
	selected: string;
	active: string;
	wire: string;
	x: string;
	y: string;
}

/** The viewer's colours as the page's look has them now, read again when it changes. */
export function sceneColours(within: Element = document.body): SceneColours {
	const names = ['single', 'selected', 'active', 'wire', 'axis-x', 'axis-y'];
	const [single, selected, active, wire, x, y] = cssHexes(names.map((n) => `var(--view3d-${n})`), within).map((h) => h.slice(0, 7));
	return { single, selected, active, wire, x, y };
}

/** A box's twelve edges, as pairs of its corners (bit 0 its x, bit 1 its y, bit 2 its z). */
const BOX_EDGES = [0, 1, 2, 3, 4, 5, 6, 7, 0, 2, 1, 3, 4, 6, 5, 7, 0, 4, 1, 5, 2, 6, 3, 7];

const vec = (v: { x: number; y: number; z: number }): Vec3 => [v.x, v.y, v.z];

/** A colour for a part by its name, as Solid's Random gives each object its own. */
function randomColour(name: string, index: number): Color {
	let h = 2166136261;
	for (const c of `${index}:${name}`) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
	return new Color().setHSL(((h >>> 0) % 360) / 360, 0.55, 0.6);
}

const first = (m: Material | Material[]): Material => (Array.isArray(m) ? m[0] : m);

/** A node's instanced meshes, its own or its primitives' (a mesh of several materials), or none. */
function instancedIn(o: Object3D): InstancedMesh[] {
	if ((o as InstancedMesh).isInstancedMesh) return [o as InstancedMesh];
	const all = o.children as InstancedMesh[];
	return all.length && all.every((c) => c.isInstancedMesh) ? all : [];
}

/** A part's box, read from the boxes of them all, as a part of many thousands is kept. */
class Part implements PartInfo {
	constructor(readonly name: string, private boxes: Float64Array, private at: number) {}
	get min(): Vec3 {
		const i = this.at * 6;
		return [this.boxes[i], this.boxes[i + 1], this.boxes[i + 2]];
	}
	get max(): Vec3 {
		const i = this.at * 6 + 3;
		return [this.boxes[i], this.boxes[i + 1], this.boxes[i + 2]];
	}
}

/** An instance's colour by its part's number, as a colour exactly as the bytes give it back. */
function idColour(part: number, into: Color = new Color()): Color {
	const id = part + 1;
	return into.setRGB((id & 255) / 255, ((id >> 8) & 255) / 255, ((id >> 16) & 255) / 255, LinearSRGBColorSpace);
}

export class Model {
	/** The file's scene, turned Z up. */
	readonly root = new Group();
	readonly info: ModelInfo;
	/** The selection's boxes, drawn over it. */
	readonly overlay = new Group();
	/** Its colours, set again by the scene when the look changes. */
	colours: SceneColours = sceneColours();
	/** Called when what it draws changes by itself (Material Preview's materials made, or a
	    picture of theirs arrived), to draw it again. */
	onchange = (): void => {};

	private meshes: Mesh[] = [];
	private own = new Map<Mesh, Material | Material[]>();
	/** Each object's part, an instanced mesh's first. */
	private partOf = new Map<Object3D, number>();
	/** Instanced meshes' colours for each of their parts, Random's and picking's, made once. */
	private random = new Map<InstancedMesh, InstancedBufferAttribute>();
	private ided = new Map<InstancedMesh, InstancedBufferAttribute>();
	private instanced: InstancedMesh[] = [];
	private made: Material[] = [];
	private ids = new Map<number, MeshBasicMaterial>();
	private picking: RenderTarget | null = null;
	private preview: MaterialXPreview | null = null;
	private previewed = new Map<Material, Material>();
	private shading: [Shading, SolidColour] = ['solid', 'material'];

	constructor(scene: Group, private parser: GLTFParser | null = null) {
		// glTF's Y up made Blender's Z up: (x, y, z) is (x, -z, y).
		this.root.rotation.x = Math.PI / 2;
		this.root.add(scene);
		this.root.updateMatrixWorld(true);
		const nodes = [...scene.children];
		const counts = nodes.map((n) => instancedIn(n)[0]?.count ?? 1);
		const boxes = new Float64Array(counts.reduce((a, b) => a + b, 0) * 6);
		const parts: PartInfo[] = [];
		let triangles = 0;
		const all = new Box3();
		const box = new Box3();
		const put = (at: number) => {
			if (box.isEmpty()) return;
			all.union(box);
			const i = at * 6;
			boxes[i] = box.min.x; boxes[i + 1] = box.min.y; boxes[i + 2] = box.min.z;
			boxes[i + 3] = box.max.x; boxes[i + 4] = box.max.y; boxes[i + 5] = box.max.z;
		};
		nodes.forEach((node, i) => {
			const at = parts.length;
			node.traverse((o) => {
				this.partOf.set(o, at);
				if (!(o as Mesh).isMesh) return;
				const mesh = o as Mesh;
				this.meshes.push(mesh);
				this.own.set(mesh, mesh.material);
				if ((o as InstancedMesh).isInstancedMesh) this.instanced.push(o as InstancedMesh);
				const g = mesh.geometry;
				triangles += Math.floor((g.index ? g.index.count : g.attributes.position.count) / 3) * ((o as InstancedMesh).count ?? 1);
			});
			const name = (node.userData.name as string | undefined) ?? node.name;
			const placed = instancedIn(node);
			if (!placed.length) {
				box.setFromObject(node);
				put(at);
				parts.push(new Part(name, boxes, at));
				return;
			}
			// Each placing's box, its mesh's (its primitives' alike placed) where it's placed.
			const own = new Box3();
			for (const m of placed) {
				m.geometry.computeBoundingBox();
				own.union(m.geometry.boundingBox!);
			}
			const matrix = new Matrix4();
			for (let k = 0; k < counts[i]; k++) {
				placed[0].getMatrixAt(k, matrix);
				box.copy(own).applyMatrix4(matrix.premultiply(placed[0].matrixWorld));
				put(at + k);
				parts.push(new Part(name, boxes, at + k));
			}
		});
		const empty = all.isEmpty();
		this.info = { parts, min: empty ? [-1, -1, -1] : vec(all.min), max: empty ? [1, 1, 1] : vec(all.max), triangles };
	}

	/** Draw its meshes as the shading asks. Lines and points keep their own materials. */
	shade(shading: Shading, colour: SolidColour): void {
		const made = this.made;
		this.made = [];
		this.shading = [shading, colour];
		for (const m of this.instanced) m.instanceColor = null;
		if (shading === 'wireframe') {
			const wire = this.keep(new MeshBasicMaterial({ color: this.colours.wire, wireframe: true }));
			for (const m of this.meshes) m.material = wire;
		} else if (shading === 'material') {
			const drawn = (o: Material) => this.previewed.get(o) ?? o;
			for (const m of this.meshes) {
				const own = this.own.get(m)!;
				m.material = Array.isArray(own) ? own.map(drawn) : drawn(own);
			}
			this.makePreview();
		} else {
			const single = colour === 'single' ? this.solid(new Color(this.colours.single), null, false, false) : null;
			for (const m of this.meshes) {
				const own = first(this.own.get(m)!) as MeshStandardMaterial;
				const part = this.partOf.get(m) ?? 0;
				const placed = (m as InstancedMesh).isInstancedMesh && colour === 'random' ? (m as InstancedMesh) : null;
				if (placed) placed.instanceColor = this.randomColours(placed, part);
				m.material = single ?? this.solid(
					placed ? new Color(1, 1, 1) : colour === 'random' ? randomColour(this.info.parts[part]?.name ?? '', part)
						: colour === 'material' && own.color ? own.color.clone()
						: new Color(this.colours.single),
					colour === 'texture' ? own.map ?? null : null,
					colour === 'attribute' && !!m.geometry.attributes.color,
					!m.geometry.attributes.normal
				);
			}
		}
		for (const m of made) m.dispose();
	}

	/** Random's colour for each of an instanced mesh's parts, as each part's own. */
	private randomColours(m: InstancedMesh, part: number): InstancedBufferAttribute {
		return this.coloured(this.random, m, (k) => randomColour(this.info.parts[part + k]?.name ?? '', part + k));
	}

	private coloured(kept: Map<InstancedMesh, InstancedBufferAttribute>, m: InstancedMesh, colour: (k: number) => Color): InstancedBufferAttribute {
		let found = kept.get(m);
		if (!found) {
			const array = new Float32Array(m.count * 3);
			for (let k = 0; k < m.count; k++) colour(k).toArray(array, k * 3);
			kept.set(m, (found = new InstancedBufferAttribute(array, 3)));
		}
		return found;
	}

	/** Material Preview's materials, made the first time it's chosen, and drawn once they are. */
	private makePreview(): void {
		if (this.preview || !this.parser) return;
		const preview = (this.preview = new MaterialXPreview(this.parser, () => this.onchange()));
		const own = [...new Set([...this.own.values()].flat())];
		preview.make(own).then((found) => {
			if (this.preview !== preview) return;
			this.previewed = found;
			if (this.shading[0] === 'material') this.shade(...this.shading);
			this.onchange();
		}, (e: unknown) => console.warn('Material Preview could not load MaterialX\'s loader:', e));
	}

	private solid(colour: Color, map: Texture | null, vertexColors: boolean, flatShading: boolean): Material {
		return this.keep(new MeshStandardMaterial({ color: vertexColors ? 0xffffff : colour, map, vertexColors, flatShading, roughness: 0.5, metalness: 0, side: DoubleSide }));
	}

	private keep(m: Material): Material {
		this.made.push(m);
		return m;
	}

	/** Boxes around the parts selected, the active one (the last) brighter, as Blender outlines
	    them: the others' one set of lines, however many there are, and the active one's. */
	select(selected: number[]): void {
		for (const c of [...this.overlay.children] as LineSegments[]) {
			this.overlay.remove(c);
			c.geometry.dispose();
			(c.material as Material).dispose();
		}
		const last = selected[selected.length - 1];
		const others = selected.slice(0, -1).filter((i) => i !== last);
		this.outline(others, this.colours.selected);
		if (last !== undefined) this.outline([last], this.colours.active);
	}

	private outline(parts: number[], colour: string): void {
		const at: number[] = [];
		for (const i of parts) {
			const box = this.info.parts[i];
			if (!box || box.min.every((v, k) => v === box.max[k])) continue;
			for (const c of BOX_EDGES) at.push(c & 1 ? box.max[0] : box.min[0], c & 2 ? box.max[1] : box.min[1], c & 4 ? box.max[2] : box.min[2]);
		}
		if (!at.length) return;
		const g = new BufferGeometry();
		g.setAttribute('position', new Float32BufferAttribute(at, 3));
		this.overlay.add(new LineSegments(g, new LineBasicMaterial({ color: colour })));
	}

	/** The part under a point of the view (from -1 to 1 each way), or null: its meshes drawn
	    into one pixel there, each in its part's number as a colour, which is as quick for a
	    million triangles as for twelve; a part with no mesh found along a ray instead. The draw is
	    made and everything put back at once, so the view's next frame is as it was, and the pixel
	    read back after. */
	async pick(x: number, y: number, camera: PerspectiveCamera | OrthographicCamera, renderer: WebGPURenderer): Promise<number | null> {
		const size = renderer.getDrawingBufferSize(new Vector2());
		camera.setViewOffset(size.x, size.y, Math.floor(((x + 1) / 2) * size.x), Math.floor(((1 - y) / 2) * size.y), 1, 1);
		camera.updateProjectionMatrix();
		const hidden: Object3D[] = [];
		this.root.traverse((o) => {
			if (!(o as Mesh).isMesh && o.visible && ((o as Points).isPoints || (o as Line).isLine)) hidden.push(o);
		});
		for (const o of hidden) o.visible = false;
		const shown = new Map(this.meshes.map((m) => [m, m.material]));
		const coloured = new Map(this.instanced.map((m) => [m, m.instanceColor]));
		for (const m of this.meshes) m.material = this.idMaterial(this.partOf.get(m) ?? 0);
		// An instanced mesh's parts each their own number, as its instances' colours.
		const white = this.idMaterial(-1);
		for (const m of this.instanced) {
			const part = this.partOf.get(m) ?? 0;
			m.instanceColor = this.coloured(this.ided, m, (k) => idColour(part + k));
			m.material = white;
		}
		const target = (this.picking ??= new RenderTarget(1, 1));
		const was = renderer.getRenderTarget();
		try {
			renderer.setRenderTarget(target);
			renderer.setClearColor(0x000000, 0);
			renderer.clear();
			renderer.render(this.root, camera);
		} finally {
			renderer.setRenderTarget(was);
			for (const [m, material] of shown) m.material = material;
			for (const [m, colour] of coloured) m.instanceColor = colour;
			for (const o of hidden) o.visible = true;
			camera.clearViewOffset();
			camera.updateProjectionMatrix();
		}
		const pixel = (await renderer.readRenderTargetPixelsAsync(target, 0, 0, 1, 1)) as Uint8Array;
		const id = pixel[0] | (pixel[1] << 8) | (pixel[2] << 16);
		if (id) return id - 1;
		const ray = new Raycaster();
		ray.params.Line.threshold = 0.01;
		ray.params.Points.threshold = 0.01;
		ray.setFromCamera(new Vector2(x, y), camera);
		const hit = ray.intersectObjects(hidden, false)[0];
		return hit ? (this.partOf.get(hit.object) ?? null) : null;
	}

	/** A part's number, plus one, as a colour exactly as the bytes give it back; -1's white,
	    for instances coloured each their own. */
	private idMaterial(part: number): Material {
		let m = this.ids.get(part);
		if (!m) {
			m = new MeshBasicMaterial({ side: DoubleSide });
			if (part < 0) m.color.setRGB(1, 1, 1, LinearSRGBColorSpace);
			else idColour(part, m.color);
			this.ids.set(part, m);
		}
		return m;
	}

	dispose(): void {
		this.select([]);
		for (const m of this.made) m.dispose();
		for (const m of this.ids.values()) m.dispose();
		this.picking?.dispose();
		this.preview?.dispose();
		this.preview = null;
		const textures = new Set<Texture>();
		const geometries = new Set<BufferGeometry>();
		this.root.traverse((o) => {
			const m = o as Mesh;
			if (m.geometry) geometries.add(m.geometry);
		});
		for (const own of this.own.values()) {
			for (const m of Array.isArray(own) ? own : [own]) {
				for (const v of Object.values(m)) if (v && (v as Texture).isTexture) textures.add(v as Texture);
				m.dispose();
			}
		}
		for (const g of geometries) g.dispose();
		for (const t of textures) t.dispose();
	}
}

/** A geometry's binary glTF read as a model. */
export async function readModel(data: ArrayBuffer): Promise<Model> {
	const gltf = await new GLTFLoader().parseAsync(data, '');
	return new Model(gltf.scene, gltf.parser);
}
