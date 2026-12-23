/* The items of the display components that show a list (./display-items.ts), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { labelItems, linkItems, markedDays, optionItems, people, tagItems, timelineItems } from './display-items.ts';

test("a timeline's events read their fields by name, text being the title", () => {
	assert.deepEqual(timelineItems([{ Title: 'Shipped', 'Due Date': 'x', when: 'Monday', Status: 'Success' }, 'Planned', 3]), [
		{ title: 'Shipped', date: 'Monday', description: undefined, icon: undefined, variant: 'success' },
		{ title: 'Planned', date: undefined, description: undefined, icon: undefined, variant: 'default' },
		{ title: '3', date: undefined, description: undefined, icon: undefined, variant: 'default' }
	]);
});

test("a link list's links open elsewhere, and one that isn't safe isn't a link", () => {
	assert.deepEqual(linkItems(['https://a.example', { label: 'Bad', url: 'javascript:x' }, { Title: 'Docs', link: 'https://d.example', badge: 2 }]), [
		{ label: 'https://a.example', href: 'https://a.example', icon: undefined, badge: undefined, external: true, disabled: undefined, current: undefined },
		{ label: 'Bad', href: '', icon: undefined, badge: undefined, external: false, disabled: true, current: undefined },
		{ label: 'Docs', href: 'https://d.example', icon: undefined, badge: '2', external: true, disabled: undefined, current: undefined }
	]);
});

test('people and tags', () => {
	assert.deepEqual(people(['Ada', { name: 'Grace', avatar: 'g.png' }]), [
		{ name: 'Ada', picture: '' },
		{ name: 'Grace', picture: 'g.png' }
	]);
	assert.deepEqual(tagItems(['one', { label: 'two', Colour: 'Error' }, { label: 'three', colour: 'mauve' }, ''], 'neutral'), [
		{ text: 'one', colour: 'neutral' },
		{ text: 'two', colour: 'error' },
		{ text: 'three', colour: 'neutral' }
	]);
});

test("a calendar's marked days, by text or a field, nothing else", () => {
	assert.deepEqual(markedDays(['2026-11-12', '2026-11-13T09:00', { Date: '2026-12-01' }, { start: '2026-12-02 10:00' }, 'soon', 7, { title: 'x' }]), [
		'2026-11-12',
		'2026-11-13',
		'2026-12-01',
		'2026-12-02'
	]);
});

test("buttons' and steps' labels, by text or a field, those with none left out", () => {
	assert.deepEqual(labelItems(['Back', { Title: 'Next', icon: 'lucide:arrow-right' }, { name: 'Send', description: 'Last' }, '  ', { icon: 'lucide:x' }]), [
		{ label: 'Back', icon: undefined, description: undefined },
		{ label: 'Next', icon: 'lucide:arrow-right', description: undefined },
		{ label: 'Send', icon: undefined, description: 'Last' }
	]);
});

test("a choice's options: text, or objects by their value and label, each value once", () => {
	const models = [{ value: 'jig:llama3', name: 'Llama 3', size: 4 }, { id: 'q', title: 'Qwen' }, { name: 'Only a name' }];
	assert.deepEqual(optionItems(models), {
		options: [
			{ value: 'jig:llama3', label: 'Llama 3' },
			{ value: 'q', label: 'Qwen' },
			{ value: 'Only a name', label: 'Only a name' }
		],
		left: 0
	});
	assert.deepEqual(optionItems(['One', 'One', 'Two', 3]).options.map((o) => o.value), ['One', 'Two', '3']);
	// An object with nothing to show is left out, and counted, rather than drawn as "[object Object]".
	assert.deepEqual(optionItems([{ size: 4 }, [1, 2], 'Ok']), { options: [{ value: '[1,2]', label: '[1,2]' }, { value: 'Ok', label: 'Ok' }], left: 1 });
	// A menu's Any is an empty value with a label, kept empty rather than given its label (E90).
	assert.deepEqual(optionItems([{ value: '', label: 'Any' }, { value: 'C major', label: 'C major' }, { value: '' }]), {
		options: [{ value: '', label: 'Any' }, { value: 'C major', label: 'C major' }],
		left: 1
	});
});
