/* A background's stack of effects (docs/editors/window/backgrounds.md#effect-settings), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { asLayers, canvasSettings, CANVAS_EFFECTS, drawn, layeredStack, moved, oldEffects, oldLayers, oldStack, ownCopy, stepped, withSettings, MAX_LAYERS, type EffectLayer } from './effect-layers.ts';

test('a layer takes what it leaves unset from the layer under it with its id, else the first of its effect (244b)', () => {
	const under: EffectLayer[] = [
		{ id: 'a', effect: 'rain', speed: 'fast' },
		{ id: 'b', effect: 'rain', speed: 'slow', colour: '#112233' }
	];
	const over: EffectLayer[] = [
		{ id: 'b', effect: 'rain', amount: 'dense' },
		{ id: 'new', effect: 'rain' },
		{ id: 'g', effect: 'grid' }
	];
	assert.deepEqual(layeredStack(under, over), [
		{ id: 'b', effect: 'rain', speed: 'slow', colour: '#112233', amount: 'dense' },
		{ id: 'new', effect: 'rain', speed: 'fast' },
		{ id: 'g', effect: 'grid' }
	]);
	// A level that sets no stack draws the one under it; an empty one draws none.
	assert.equal(layeredStack(under, undefined), under);
	assert.deepEqual(layeredStack(under, []), []);
	// Defaults come last, as drawn.
	assert.equal(drawn({ id: 'g', effect: 'grid' }).opacity, 5);
	assert.equal(drawn({ id: 'r', effect: 'rain', opacity: 40 }).opacity, 40);
});

test('a stack made a level’s own sets nothing, so each layer still follows the one it came from', () => {
	const under: EffectLayer[] = [{ id: 'a', effect: 'dots', size: 'lg' }];
	const own = ownCopy(under);
	assert.deepEqual(own, [{ id: 'a', effect: 'dots' }]);
	assert.deepEqual(layeredStack(under, own), under);
	assert.deepEqual(withSettings(own[0], { opacity: 50, size: undefined }), { id: 'a', effect: 'dots', opacity: 50 });
});

test('a saved stack keeps what’s sound, each id once, and a background from before stacks is one layer', () => {
	const got = asLayers([
		{ id: 'a', effect: 'rain', colour: 'red; x', opacity: 140, speed: 'warp' },
		{ id: 'a', effect: 'grid' },
		{ id: 'z', effect: 'sparkles' },
		'rain'
	]);
	assert.deepEqual(got, [{ id: 'a', effect: 'rain', opacity: 100 }, { id: 'grid-1', effect: 'grid' }]);
	assert.deepEqual(asLayers([{ id: 'g', effect: 'grid', pulses: 'many', twinkle: 'sometimes' }]), [{ id: 'g', effect: 'grid', pulses: 'many' }]);
	assert.deepEqual(
		asLayers([
			{ id: 'p', effect: 'particles', pointer: 'repel', lines: false, strength: 130, varied: true },
			{ id: 'q', effect: 'particles', pointer: 'push', lines: 'no', strength: 'lots', varied: 1 }
		]),
		[{ id: 'p', effect: 'particles', pointer: 'repel', lines: false, strength: 100, varied: true }, { id: 'q', effect: 'particles' }]
	);
	assert.equal(drawn({ id: 'p', effect: 'particles' }).lines, true);
	// Falling Code's characters keep the known ones, in order, and need one; its text is cut short.
	assert.deepEqual(
		asLayers([
			{ id: 'c', effect: 'code', characters: ['text', 'runes', 'digits'], text: 'x'.repeat(300) },
			{ id: 'd', effect: 'code', characters: ['runes'], text: 7 }
		]),
		[{ id: 'c', effect: 'code', characters: ['digits', 'text'], text: 'x'.repeat(200) }, { id: 'd', effect: 'code' }]
	);
	assert.deepEqual(drawn({ id: 'c', effect: 'code' }).characters, ['digits', 'letters']);
	// Snow's wind is one of three ways; grain moves and scanlines stay still unless set.
	assert.deepEqual(
		asLayers([{ id: 's', effect: 'snow', wind: 'up' }, { id: 't', effect: 'snow', wind: 'left', moving: 'no' }]),
		[{ id: 's', effect: 'snow' }, { id: 't', effect: 'snow', wind: 'left' }]
	);
	assert.equal(drawn({ id: 'g', effect: 'grain' }).moving, true);
	assert.equal(drawn({ id: 'l', effect: 'scanlines' }).moving, false);
	assert.equal(asLayers(Array.from({ length: 12 }, (_, i) => ({ id: `l${i}`, effect: 'dots' }))).length, MAX_LAYERS);

	assert.deepEqual(oldStack('rain', { rain: { amount: 'dense' }, grid: { size: 'lg' } }), [{ id: 'rain', effect: 'rain', amount: 'dense' }]);
	assert.deepEqual(oldStack('none', {}), []);
	assert.equal(oldStack(undefined, { rain: { amount: 'dense' } }), undefined);
	// One that chose no effect but set an effect's settings gives them to the layers under it.
	const old = oldEffects({ rain: { amount: 'dense', speed: 'warp' }, grid: {}, fog: { size: 'lg' } });
	assert.deepEqual(old, { rain: { amount: 'dense' } });
	const under: EffectLayer[] = [{ id: 'r', effect: 'rain', speed: 'fast' }, { id: 'g', effect: 'grid' }];
	assert.deepEqual(oldLayers(under, old), [{ id: 'r', effect: 'rain', amount: 'dense' }, { id: 'g', effect: 'grid' }]);
	assert.deepEqual(layeredStack(under, oldLayers(under, old)), [{ id: 'r', effect: 'rain', speed: 'fast', amount: 'dense' }, { id: 'g', effect: 'grid' }]);
	assert.equal(oldLayers([{ id: 's', effect: 'snow' }], old), undefined);
	assert.equal(oldEffects({ grid: {} }), undefined);
});

test('a layer moves before another, or to the top', () => {
	const s: EffectLayer[] = [{ id: 'a', effect: 'grid' }, { id: 'b', effect: 'dots' }, { id: 'c', effect: 'rain' }];
	assert.deepEqual(moved(s, 'c', 'a').map((l) => l.id), ['c', 'a', 'b']);
	assert.deepEqual(moved(s, 'a', null).map((l) => l.id), ['b', 'c', 'a']);
	assert.deepEqual(moved(s, 'a', 'c').map((l) => l.id), ['b', 'a', 'c']);
	assert.equal(moved(s, 'b', 'b'), s);
});

test('a layer steps over the one above it or under the one below, and stays at the ends (B91)', () => {
	const s: EffectLayer[] = [{ id: 'a', effect: 'grid' }, { id: 'b', effect: 'dots' }, { id: 'c', effect: 'rain' }];
	assert.deepEqual(stepped(s, 'a', 1).map((l) => l.id), ['b', 'a', 'c']);
	assert.deepEqual(stepped(s, 'b', -1).map((l) => l.id), ['b', 'a', 'c']);
	assert.equal(stepped(s, 'c', 1), s);
	assert.equal(stepped(s, 'a', -1), s);
	assert.equal(stepped(s, 'x', 1), s);
});

test("a canvas effect's settings for a published page are its module's, without its colour", () => {
	const rain = canvasSettings(drawn({ id: 'r', effect: 'rain', splatter: false, colour: 'accent' }));
	assert.deepEqual(rain, { size: 'md', speed: 'normal', amount: 'sparse', splatter: 'off' });
	assert.deepEqual(canvasSettings(drawn({ id: 's', effect: 'snow', wind: 'left' })), { size: 'md', speed: 'normal', amount: 'normal', wind: 'left' });
	assert.ok(CANVAS_EFFECTS.has('grain') && !CANVAS_EFFECTS.has('grid') && !CANVAS_EFFECTS.has('scanlines'));
});
