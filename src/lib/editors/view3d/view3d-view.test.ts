/* The 3D Viewer's view (./view3d-view.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { AXIS_VIEWS, axisView, basis, between, eye, fitDistance, framed, fromAxis, onScreen, orbited, panned, quaternion, verticalFov, wrap, type Pose, type Vec3 } from './view3d-view.ts';

const close = (a: number[], b: number[], what = '') => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-9, `${what} ${a} is ${b}`));

/** A vector turned by a quaternion. */
function turned(q: number[], v: Vec3): Vec3 {
	const [x, y, z, w] = q;
	const t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])];
	return [v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2], v[2] + w * t[2] + x * t[1] - y * t[0]];
}

test('the numpad views look as Blender’s do, Z up', () => {
	const at = (v: { az: number; el: number }): Pose => ({ target: [0, 0, 0], dist: 10, ...v });
	close(eye(at(AXIS_VIEWS.front)), [0, -10, 0], 'Front is from -Y');
	close(eye(at(AXIS_VIEWS.right)), [10, 0, 0], 'Right is from +X');
	close(eye(at(AXIS_VIEWS.top)), [0, 0, 10], 'Top is from +Z');
	close(basis(0, Math.PI / 2).up, [0, 1, 0], 'Top has +Y up the screen');
	close(basis(0, 0).up, [0, 0, 1], 'Front has +Z up');
	assert.equal(axisView(AXIS_VIEWS.left.az, 0), 'left');
	assert.equal(axisView(0.3, 0.2), null);
	assert.deepEqual(fromAxis('y', false), AXIS_VIEWS.front);
});

test('the camera’s rotation is the view’s axes', () => {
	for (const [az, el] of [[0, 0], [0.7, 0.4], [-2, -1.2], [3, 2]]) {
		const q = quaternion(az, el);
		const { right, up, back } = basis(az, el);
		close(turned(q, [1, 0, 0]), right, 'x');
		close(turned(q, [0, 1, 0]), up, 'y');
		close(turned(q, [0, 0, 1]), back, 'z');
	}
});

test('orbiting, panning and going between views', () => {
	const p: Pose = { target: [0, 0, 0], dist: 10, az: 0, el: 0 };
	assert.ok(orbited(p, 10, 0).az < 0, 'dragged right, the eye goes left');
	assert.ok(orbited(p, 0, 10).el > 0, 'dragged down, the eye goes up');
	close(panned(p, 10, 0, 0.1).target, [-1, 0, 0], 'the scene follows the pointer');
	close(panned(p, 0, 10, 0.1).target, [0, 0, 1]);
	const half = between({ ...p, az: 3 }, { ...p, az: -3 }, 0.5);
	assert.ok(Math.abs(Math.abs(half.az) - Math.PI) < 1e-9, 'the short way round');
	assert.ok(Math.abs(wrap(7) - (7 - 2 * Math.PI)) < 1e-12);
});

test('Frame All fits a box, the narrower side too', () => {
	const fov = verticalFov(50, 1);
	assert.ok(Math.abs(fov - 2 * Math.atan(36 / 50)) < 1e-12, 'a 50 mm lens on the 72 mm sensor');
	assert.ok(verticalFov(50, 2) < fov, 'a wide view fits the sensor across');
	const p = framed({ target: [5, 5, 5], dist: 1, az: 0.3, el: 0.2 }, [-1, -1, -1], [1, 1, 3], 50, 0.5, false);
	close(p.target, [0, 0, 1]);
	assert.equal(p.az, 0.3);
	assert.ok(Math.abs(p.dist - fitDistance(Math.sqrt(24) / 2, 50, 0.5)) < 1e-12, 'its sphere fitted');
	assert.ok(fitDistance(1, 50, 1, true) < fitDistance(1, 50, 1), 'orthographic fits its width');
	close(onScreen([0, 0, 1], 0, 0), [0, 1, 0], 'Z is up the screen from the front');
});
