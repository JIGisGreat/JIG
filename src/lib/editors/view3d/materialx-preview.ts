/* Material Preview's materials (docs/editors/3d-viewer.md#shading): each material's own MaterialX
   document, which the engine puts in its glTF material's `extras` with its pictures' places among
   the file's images (`gltf_write.py`), made a node material by three's MaterialX loader, which is
   loaded only when Material Preview is first chosen. Its pictures are the file's, given to the
   loader by their `image:<id>` as blob URLs. A document the loader can't translate keeps glTF's
   model of it, the reason in the console. An OpenPBR surface's is given what three's physical model
   leaves out (`openpbr.ts`), and an attribute a material reads, which the loader doesn't draw, is
   the file's (`geompropvalue`). */

import { DoubleSide, LoadingManager, type Material, type Texture } from 'three';
import type { MeshPhysicalNodeMaterial, Node, TextureNode } from 'three/webgpu';
import { attribute } from 'three/tsl';
import { drawOpenPbr, type Inputs } from './openpbr.ts';
import type { GLTFParser } from 'three/addons/loaders/GLTFLoader.js';

/** What the engine puts in a material's `extras.materialx`. */
interface Given {
	document: string;
	/** Each picture's place among the file's images, by its id. */
	images: Record<string, number>;
}

type Loader = typeof import('three/addons/loaders/MaterialXLoader.js').MaterialXLoader;
type Result = ReturnType<InstanceType<Loader>['parse']>;

/** A node of the loader's document, as far as it's used here. */
interface DocumentNode {
	element: string;
	type: string;
	value?: string;
	getNodes(): Inputs;
	getDefaultInputNodes(): Inputs;
	getNodeGraph(): DocumentNode | null;
	getChildByName(name: string): DocumentNode | undefined;
	resolveSurfaceShaderNode(input: DocumentNode | undefined): DocumentNode | null;
}

interface Parsing {
	_parse(text: string, options: object): { document: { getMaterialXNode(name: string): DocumentNode | undefined }; result: Result };
}

/** A material made of an `open_pbr_surface` outside a node graph, with what the loader leaves out
    drawn (`openpbr.ts`); any other as it is. Its inputs were made for the material, so they're
    the same nodes. */
function openPbr(document: { getMaterialXNode(name: string): DocumentNode | undefined }, name: string, made: Material): Material {
	const shading = document.getMaterialXNode(name);
	const surface = shading?.resolveSurfaceShaderNode(shading.getChildByName('surfaceshader'));
	if (surface?.element !== 'open_pbr_surface' || surface.getNodeGraph() !== null) return made;
	const authored = surface.getNodes();
	return drawOpenPbr(made as MeshPhysicalNodeMaterial, { ...surface.getDefaultInputNodes(), ...authored }, authored);
}

/** What the engine names an attribute in the file it sends (`gltf_write.py`). */
function attributeName(name: string): string {
	if (name === 'UVMap') return 'uv';
	if (name === 'Colour') return 'color';
	return `_${name}`;
}

const WIDTHS: Record<string, 'float' | 'vec2' | 'vec3' | 'vec4'> = {
	'vector2': 'vec2',
	'vector3': 'vec3',
	'color3': 'vec3',
	'vector4': 'vec4',
	'color4': 'vec4',
};

/** MaterialX's Geometric Property Value, which three's loader doesn't draw: the mesh's attribute
    of the name, as the engine writes it, a field Set Material stored among them
    (docs/graph/fields.md#fields-into-materials). */
function geompropvalue(node: DocumentNode): Node | null {
	if (node.element !== 'geompropvalue') return null;
	const name = node.getChildByName('geomprop')?.value;
	if (!name) return null;
	return attribute(attributeName(name), WIDTHS[node.type] ?? 'float') as unknown as Node;
}

/** The pictures a node material draws: its nodes walked with a stack, each texture node's. */
function texturesOf(material: Material): Set<Texture> {
	const found = new Set<Texture>();
	const seen = new Set<Node>();
	const stack = Object.values(material).filter((v): v is Node => !!v && (v as Node).isNode === true);
	while (stack.length) {
		const n = stack.pop()!;
		if (seen.has(n)) continue;
		seen.add(n);
		if ((n as TextureNode).isTextureNode && (n as TextureNode).value?.isTexture) found.add((n as TextureNode).value);
		stack.push(...n.getChildren());
	}
	return found;
}

export class MaterialXPreview {
	private made = new Map<string, Material | null>();
	private urls = new Map<string, string>();
	private manager = new LoadingManager();
	private gone = false;

	/** `changed` is called as each picture arrives, to draw it. */
	constructor(private parser: GLTFParser, changed: () => void) {
		this.manager.setURLModifier((url) => this.urls.get(url) ?? url);
		this.manager.onProgress = () => changed();
	}

	/** Each of the file's materials that has a document, and the node material made of it; a
	    document several share is made once. */
	async make(own: Material[]): Promise<Map<Material, Material>> {
		const { MaterialXLoader } = await import('three/addons/loaders/MaterialXLoader.js');
		const out = new Map<Material, Material>();
		for (const m of own) {
			const given = (m.userData as { materialx?: Given }).materialx;
			if (!given?.document) continue;
			if (!this.made.has(given.document)) {
				await this.pictures(given.images ?? {});
				if (this.gone) break;
				this.made.set(given.document, this.translate(MaterialXLoader, given.document));
				// Each takes a few milliseconds: the page is let draw between them.
				await new Promise((done) => setTimeout(done));
				if (this.gone) break;
			}
			const found = this.made.get(given.document);
			if (found) out.set(m, found);
		}
		if (this.gone) this.dispose();
		return out;
	}

	/** A document's pictures as blob URLs, by the names it gives them. */
	private async pictures(images: Record<string, number>): Promise<void> {
		for (const [id, at] of Object.entries(images)) {
			const name = `image:${id}`;
			const image = this.parser.json.images?.[at];
			if (this.urls.has(name) || image?.bufferView === undefined) continue;
			const data = (await this.parser.getDependency('bufferView', image.bufferView)) as ArrayBuffer;
			this.urls.set(name, URL.createObjectURL(new Blob([data], { type: image.mimeType })));
		}
	}

	private translate(Loader: Loader, document: string): Material | null {
		try {
			// `_parse` is `parse` with the loader's document kept, whose surfaces give their inputs.
			const parsed = (new Loader(this.manager) as unknown as Parsing)._parse(document, {
				uvSpace: 'top-left',
				nodeResolver: geompropvalue,
			});
			const result = parsed.result;
			const [entry, ...rest] = Object.entries(result.materials);
			for (const [, m] of rest) m.dispose();
			if (result.errors.length) {
				console.warn('Material Preview drew glTF\'s model of a material MaterialX\'s loader could not translate:', result.errors.map((e) => e.message));
				entry?.[1].dispose();
				return null;
			}
			if (!entry) return null;
			const material = openPbr(parsed.document, ...entry);
			// No side is hidden, as Blender hides none until Backface Culling is on.
			material.side = DoubleSide;
			return material;
		} catch (e) {
			console.warn('Material Preview drew glTF\'s model of a material MaterialX\'s loader could not read:', e);
			return null;
		}
	}

	dispose(): void {
		this.gone = true;
		for (const m of this.made.values()) {
			if (!m) continue;
			for (const t of texturesOf(m)) t.dispose();
			m.dispose();
		}
		this.made.clear();
		for (const url of this.urls.values()) URL.revokeObjectURL(url);
		this.urls.clear();
	}
}
