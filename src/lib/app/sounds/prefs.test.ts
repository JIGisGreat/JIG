import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_SOUNDS, asSounds, eventSound, gainOf, interactionHeard, noticeSound, sourceGain } from './prefs.ts';
import { PACKS, SOUNDS, isSound, soundUrl } from './library.ts';

test('saved settings keep defaults for what is missing or unknown', () => {
	assert.deepEqual(asSounds(null), DEFAULT_SOUNDS);
	assert.deepEqual(asSounds({ pack: 'kazoo', volume: 250, mute: 'yes', events: 0, off: ['mail', 'thunder', 'mail'] }), {
		pack: 'mechanical',
		volume: 100,
		event_volume: 100,
		interaction_volume: 50,
		mute: false,
		events: true,
		off: ['mail'],
		interactions: false,
		interactions_off: []
	});
	// Saved before the interactions: off, as they are by default.
	assert.deepEqual(asSounds({ pack: 'zen', volume: 33.4, mute: true, events: false, off: [] }), { pack: 'zen', volume: 33, event_volume: 100, interaction_volume: 50, mute: true, events: false, off: [], interactions: false, interactions_off: [] });
	const saved = asSounds({ interactions: true, interactions_off: ['hover', 'kazoo', 'snap'] });
	assert.equal(saved.interactions, true);
	assert.deepEqual(saved.interactions_off, ['snap', 'hover']);
});

test('events and interactions each have a volume of their own, under the master’s', () => {
	const saved = asSounds({ volume: 50, event_volume: 90.6, interaction_volume: -5 });
	assert.equal(saved.event_volume, 91);
	assert.equal(saved.interaction_volume, 0);
	assert.equal(asSounds({ event_volume: 'loud' }).event_volume, 100);
	const prefs = { ...DEFAULT_SOUNDS, volume: 50, event_volume: 100, interaction_volume: 30 };
	assert.equal(gainOf(prefs), 0.5);
	assert.equal(sourceGain(prefs, 'events'), 1);
	assert.equal(sourceGain(prefs, 'interactions'), 0.3);
});

test('a workflow names the sound in place of the event’s, and the switches still decide', () => {
	const on = { ...DEFAULT_SOUNDS };
	assert.equal(eventSound(on, 'notification', false, 'success'), 'success');
	assert.equal(eventSound(on, 'notification', false, null), null);
	assert.equal(eventSound(on, 'notification', false, undefined), 'notification');
	assert.equal(eventSound(on, 'workflow', false, 'level-up'), 'level-up');
	assert.equal(eventSound(on, 'workflow', true, 'level-up'), null);
	assert.equal(eventSound({ ...on, off: ['workflow'] }, 'workflow', false, 'level-up'), null);
	assert.equal(eventSound({ ...on, off: ['notification'] }, 'notification', false, 'success'), null);
	assert.equal(noticeSound(''), undefined);
	assert.equal(noticeSound(undefined), undefined);
	assert.equal(noticeSound('kazoo'), undefined);
	assert.equal(noticeSound('none'), null);
	assert.equal(noticeSound('mention'), 'mention');
});

test('interactions are off by default, and Mute silences them but Do Not Disturb doesn’t', () => {
	assert.equal(interactionHeard(DEFAULT_SOUNDS, 'press'), false);
	const on = { ...DEFAULT_SOUNDS, interactions: true };
	assert.equal(interactionHeard(on, 'press'), true);
	assert.equal(interactionHeard({ ...on, mute: true }, 'press'), false);
	assert.equal(interactionHeard({ ...on, interactions_off: ['press'] }, 'press'), false);
	assert.equal(interactionHeard({ ...on, interactions_off: ['press'] }, 'hover'), true);
});

test('mute silences everything, Do Not Disturb and the switches the events', () => {
	const on = { ...DEFAULT_SOUNDS };
	assert.equal(eventSound(on, 'finished', false), 'complete');
	assert.equal(eventSound(on, 'approval', false), 'warning');
	assert.equal(eventSound(on, 'finished', true), null);
	assert.equal(eventSound({ ...on, mute: true }, 'finished', false), null);
	assert.equal(eventSound({ ...on, events: false }, 'finished', false), null);
	assert.equal(eventSound({ ...on, off: ['finished'] }, 'finished', false), null);
	assert.equal(eventSound({ ...on, off: ['finished'] }, 'download', false), 'complete');
	assert.equal(gainOf({ ...on, volume: 40 }), 0.4);
	assert.equal(gainOf({ ...on, volume: 40, mute: true }), 0);
});

test('every pack has the same 78 sounds, served by name', () => {
	assert.equal(PACKS.length, 12);
	assert.equal(new Set(SOUNDS).size, 78);
	assert.ok(isSound('notification') && !isSound('kazoo'));
	assert.equal(soundUrl('scifi', 'double-click'), '/sounds/scifi/double-click.mp3');
});

test('static/sounds has every sound of every pack', async () => {
	const { existsSync } = await import('node:fs');
	const missing = PACKS.flatMap((p) => SOUNDS.map((s) => `static${soundUrl(p, s)}`)).filter((f) => !existsSync(f));
	assert.deepEqual(missing, []);
});
