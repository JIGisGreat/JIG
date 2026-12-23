/* OpenPBR's inputs three's physical model leaves out (./openpbr.ts), run by `npm run test:editor`:
   which are drawn, by what the document sets. How they look is checked by eye against MaterialX's
   examples, as F44a's spike drew them. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { float, vec3 } from 'three/tsl';
import { MeshPhysicalNodeMaterial, PhysicalLightingModel } from 'three/webgpu';
import { drawOpenPbr, type Inputs } from './openpbr.ts';

const BASE = vec3(0.8, 0.8, 0.8);
const SPECULAR = vec3(1, 1, 1);

const DEFAULTS: Inputs = {
	base_weight: float(1), base_color: BASE, base_diffuse_roughness: float(0), base_metalness: float(0),
	specular_weight: float(1), specular_color: SPECULAR, specular_roughness: float(0.3),
	transmission_weight: float(0), transmission_color: vec3(1, 1, 1), transmission_depth: float(0),
	transmission_scatter: vec3(0, 0, 0), transmission_scatter_anisotropy: float(0),
	subsurface_weight: float(0), subsurface_color: vec3(0.8, 0.8, 0.8),
	coat_weight: float(0), coat_color: vec3(1, 1, 1), coat_roughness: float(0), coat_roughness_anisotropy: float(0),
	coat_ior: float(1.6), coat_darkening: float(1)
};

function drawn(authored: Inputs): MeshPhysicalNodeMaterial {
	const made = new MeshPhysicalNodeMaterial();
	made.colorNode = BASE;
	made.specularColorNode = SPECULAR;
	return drawOpenPbr(made, { ...DEFAULTS, ...authored }, authored);
}

test('inputs a document sets to nothing change nothing', () => {
	const m = drawn({ ...DEFAULTS });
	assert.equal(m.diffuseRoughnessNode, null);
	assert.equal(m.colorNode, DEFAULTS.base_color);
	assert.equal(Object.hasOwn(m, 'setupLightingModel'), false);
});

test('diffuse roughness, subsurface and the coat change the material’s nodes', () => {
	const rough = drawn({ base_diffuse_roughness: float(0.5) });
	assert.notEqual(rough.diffuseRoughnessNode, null);
	assert.notEqual(drawn({ subsurface_weight: float(1) }).colorNode, DEFAULTS.base_color);
	const coated = drawn({ coat_weight: float(1) });
	assert.notEqual(coated.colorNode, DEFAULTS.base_color);
	assert.notEqual(coated.roughnessNode, null);
	// An isotropic coat is three's own.
	assert.equal(Object.hasOwn(coated, 'setupLightingModel'), false);
});

test('an anisotropic coat and a scattering volume are lit by a lighting model of their own', () => {
	for (const authored of [
		{ coat_weight: float(1), coat_roughness_anisotropy: float(0.8) },
		{ transmission_weight: float(1), transmission_scatter: vec3(0.9, 0.9, 0.9), transmission_depth: float(2) }
	]) {
		const m = drawn(authored);
		assert.ok(Object.hasOwn(m, 'setupLightingModel'));
		assert.ok(m.setupLightingModel() instanceof PhysicalLightingModel);
	}
	// Scattering with no depth has no volume to scatter in.
	assert.equal(Object.hasOwn(drawn({ transmission_weight: float(1), transmission_scatter: vec3(1, 1, 1) }), 'setupLightingModel'), false);
});
