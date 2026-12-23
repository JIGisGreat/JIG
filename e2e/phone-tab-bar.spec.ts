/* A phone's tab bar in a longer language (docs/editors/window/phone.md): each place's name and
   its icon's ground keep inside its own place, never over the next (QA-153). */

import { pseudo } from '../src/lib/i18n/translate.ts';
import { expect, test } from './fixtures.ts';

test('the tab bar’s places keep apart in the pseudo-language (QA-153)', async ({ page }) => {
	await page.addInitScript(() => localStorage.setItem('jig-translation', JSON.stringify({
		language: 'qps-ploc',
		translate: { interface: true, tooltips: true, messages: true, new_data: true }
	})));
	// The narrowest phone in common use, where the names fill their places.
	await page.setViewportSize({ width: 320, height: 700 });
	await page.goto('/');
	const bar = page.getByRole('tablist', { name: pseudo('Places') });
	await expect(bar).toBeVisible({ timeout: 30_000 });
	const spill = await bar.evaluate((el) => {
		const out: string[] = [];
		const tabs = [...el.querySelectorAll<HTMLElement>('[role="tab"]')];
		for (const tab of tabs) {
			const box = tab.getBoundingClientRect();
			for (const part of tab.querySelectorAll<HTMLElement>('.tb-icon-wrap, .tb-label')) {
				const r = part.getBoundingClientRect();
				if (r.left < box.left - 0.5 || r.right > box.right + 0.5) out.push(`${tab.textContent}: ${part.className}`);
			}
		}
		// Where each name's text is drawn, cut at its place's edges as the ellipsis cuts it.
		const drawn = (tab: HTMLElement) => {
			const label = tab.querySelector<HTMLElement>('.tb-label')!;
			const range = document.createRange();
			range.selectNodeContents(label);
			const text = range.getBoundingClientRect();
			const box = label.getBoundingClientRect();
			return { left: Math.max(text.left, box.left), right: Math.min(text.right, box.right) };
		};
		for (let i = 1; i < tabs.length; i++) {
			const a = drawn(tabs[i - 1]);
			const b = drawn(tabs[i]);
			if (a.right > b.left - 1) out.push(`${tabs[i - 1].textContent} touches ${tabs[i].textContent}`);
		}
		return out;
	});
	expect(spill).toEqual([]);
});
