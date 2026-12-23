/* What searching the Add menu lists first, with the engine's own labels, headings and search
   words (`engine/jig/nodes/menu.py`, as of H162, some of them), boosted as `add-items.ts` boosts them. Run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { leavesOf, search, type PopupMenuItem } from '#lib/components/popup-menu.ts';
import { commonBoost } from './add-boost.ts';

// [headings, label, search words], in the menu's order.
const MENU: [string, string, string[]][] = [
	['Utilities/Input/', 'String', []],
	['Utilities/Input/', 'Colour', []],
	['Utilities/Math/', 'Map Range', []],
	['Utilities/Math/', 'Mix', ['blend', 'lerp', 'interpolate', 'mix rgb', 'colour', 'linear light', 'overlay']],
	['Utilities/Colour/', 'Combine Colour', ['channels', 'join', 'red', 'green', 'blue', 'alpha', 'hsv', 'hsl', 'rgb']],
	['Utilities/Text/Change/', 'Slice String', []],
	['Media/Mix/', 'Mix Image', ['blend', 'multiply', 'screen', 'overlay', 'combine', 'layer', 'composite', 'photo']],
	['3D/Shader Colour/', 'Range', ['range']],
	['Utilities/Colour/', 'Invert Colour', ['invert', 'negative', 'opposite', 'complement']],
	['Utilities/Text/Change/', 'Trim String', []],
	['Utilities/System/SSH Keys/', 'Rotate SSH Key', ['renew key', 'replace key']],
	['Documents/PDF/', 'Rotate Pages', ['pdf', 'turn', 'orientation', 'landscape', 'portrait', 'upside down']],
	['Media/Transform/', 'Crop', ['cut', 'trim', 'picture', 'photo', 'region', 'rectangle']],
	['Media/Transform/', 'Rotate', ['turn', 'spin', 'angle', 'straighten', 'picture', 'photo']],
	['Media/Transform/', 'Flip', ['mirror', 'reverse', 'picture', 'photo']],
	['Media/Colour/', 'Invert', ['negative', 'inverse', 'reverse', 'picture', 'photo']],
	['Media/Edit/', 'Trim', ['cut', 'clip', 'ffmpeg', 'start', 'end', 'video', 'audio']],
	['Media/Edit/', 'Transform', ['scale', 'resize', 'crop', 'rotate', 'flip', 'mirror', 'ffmpeg', 'video']],
	['Media/Edit/', 'Filter', ['ffmpeg', 'filtergraph', 'vf', 'af', 'effect', 'blur', 'colour', 'video', 'audio']],
	['3D/Geometry/Operations/', 'Transform Geometry', ['move', 'rotate', 'scale', 'translate', 'turn', 'resize', '3d']],
	['3D/Instances/', 'Rotate Instances', ['turn', 'spin', 'orient', 'instances', '3d']],
	['3D/Shader Vector/', 'Rotate 2D', ['rotate2d']],
	['3D/Shader Vector/', 'Rotate 3D', ['rotate3d']],
	['3D/Shader Utilities/', 'Blur', ['blur']],
	['AI/History/', 'Split History', ['cut', 'trim']]
];

/** The menu as the Add menu builds it: headings as submenus, each node a leaf with its words. */
function menu(rows: [string, string, string[]][]): PopupMenuItem[] {
	const top: PopupMenuItem[] = [];
	for (const [path, label, words] of rows) {
		let level = top;
		for (const heading of path.split('/').filter(Boolean)) {
			let sub = level.find((i) => i.label === heading);
			if (!sub) level.push((sub = { id: `cat:${heading}`, label: heading, children: [] }));
			level = sub.children!;
		}
		level.push({ id: `${path}${label}`, label, keywords: words.join(' ') || undefined, ...commonBoost(path) });
	}
	return top;
}

const found = (rows: [string, string, string[]][], query: string) => search(leavesOf(menu(rows)), query).map((i) => i.id);

test('"trim" finds Trim String before Media\'s Trim, and both before a search word', () => {
	assert.deepEqual(found(MENU, 'trim'), ['Utilities/Text/Change/Trim String', 'Media/Edit/Trim', 'Media/Transform/Crop', 'AI/History/Split History']);
});

test('"blur" finds an image blur before the shader one, as QA-20c asked', () => {
	// Media has no Blur node yet: this one stands for it, under Colour with the filters.
	const rows: typeof MENU = [...MENU, ['Media/Colour/', 'Blur Image', ['picture', 'photo']]];
	assert.deepEqual(found(rows, 'blur').slice(0, 3), ['Media/Colour/Blur Image', '3D/Shader Utilities/Blur', 'Media/Edit/Filter']);
	assert.equal(found(MENU, 'blur')[0], '3D/Shader Utilities/Blur');
});

test('picture nodes come first among names found as closely', () => {
	assert.equal(found(MENU, 'rotate')[0], 'Media/Transform/Rotate');
	assert.deepEqual(found(MENU, 'invert').slice(0, 2), ['Media/Colour/Invert', 'Utilities/Colour/Invert Colour']);
	assert.equal(found(MENU, 'crop')[0], 'Media/Transform/Crop');
});

test('typing a basic node\'s name finds it first', () => {
	assert.equal(found(MENU, 'string')[0], 'Utilities/Input/String');
	assert.equal(found(MENU, 'colour')[0], 'Utilities/Input/Colour');
	assert.equal(found(MENU, 'mix')[0], 'Utilities/Math/Mix');
	// A specialist domain's short name comes after a common node that has it whole.
	assert.deepEqual(found(MENU, 'range').slice(0, 2), ['Utilities/Math/Map Range', '3D/Shader Colour/Range']);
});

test('a boosted start of a word never beats an unboosted whole one, however short', () => {
	const rows: typeof MENU = [['3D/Shader Vector/', 'Rotate Field', []], ['Media/Transform/', 'Rot', []]];
	assert.deepEqual(found(rows, 'rotate'), ['3D/Shader Vector/Rotate Field']);
	const short: typeof MENU = [['Media/Transform/', 'Rota', []], ['3D/Shader Vector/', 'Rot Mix', []]];
	assert.deepEqual(found(short, 'rot'), ['3D/Shader Vector/Rot Mix', 'Media/Transform/Rota']);
});
