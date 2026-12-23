/* A Form's Then Go To kept by page (E137, docs/library/sites/forms.md#forms): picked in the Layout
   Editor from the site's pages, as a Link is, and published as where that page is now, which the
   public server sends a visitor on to; moved, the page with the form is drawn again with where it
   went, and Publish Again keeps it there. */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

async function made(page: Page, data: Record<string, unknown>): Promise<string> {
	const res = await page.request.post('/api/layouts', { data });
	expect(res.ok(), await res.text()).toBe(true);
	return ((await res.json()) as { key: string }).key;
}

interface SiteInfo { pages: { address: string; behind: boolean; links: Record<string, string>; forms: { then: string }[] }[] }

test('a Form’s Then Go To is a page of the site, followed when it moves (E137)', async ({ page }) => {
	const thanks = await made(page, { type: 'page', name: 'Thanks', components: [{ id: 'ty', type: 'text', props: { text: s('Thank you') } }] });
	const contact = await made(page, {
		type: 'page',
		name: 'Contact',
		components: [
			{ id: 'f', type: 'form', props: { name: s('Contact'), then: s('') } },
			{ id: 'e', type: 'textfield', parent: 'f', props: { label: s('Email') } }
		]
	});
	const site = (await (await page.request.post('/api/sites', { data: { name: 'Allotment' } })).json()) as { id: string };
	const publish = async (layout: string, address: string) => {
		const done = await page.request.post(`/api/sites/${site.id}/pages`, { data: { layout, address } });
		expect(done.ok(), await done.text()).toBe(true);
	};
	await publish(thanks, '/thanks/');
	await publish(contact, '/about/contact/');
	const info = async () => (await (await page.request.get(`/api/sites/${site.id}`)).json()) as SiteInfo;
	const form = async () => (await info()).pages.find((p) => p.address === '/about/contact/')!;

	// Picked in the Layout Editor from the site's pages, kept by page.
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Contact', exact: true }).click();
	await page.locator('[data-wc="f"] .fw-end').click({ position: { x: 4, y: 4 } });
	await page.getByRole('button', { name: 'Then Go To goes to' }).click();
	await page.getByRole('menuitem', { name: 'A Page of This Site' }).click();
	await page.getByRole('combobox', { name: /^Then Go To/ }).click();
	await page.getByRole('option', { name: /Thanks/ }).click();
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => {
		const w = (await (await page.request.get(`/api/layouts/${encodeURIComponent(contact)}`)).json()) as { components: { id: string; props: { then?: { value?: string } } }[] };
		return w.components.find((c) => c.id === 'f')?.props.then?.value;
	}).toBe(`page:${thanks}`);

	// Published, the form goes to where Thanks is now, and the page notes it links there.
	await publish(contact, '/about/contact/');
	expect((await form()).forms[0].then).toBe('/thanks/');
	expect((await form()).links).toEqual({ [`page:${thanks}`]: '/thanks/' });

	// Thanks moved: the page with the form is drawn again with where it went, not left behind.
	const moved = await page.request.post(`/api/sites/${site.id}/pages/move`, { data: { address: '/thanks/', to: '/merci/' } });
	expect(moved.ok(), await moved.text()).toBe(true);
	await expect.poll(async () => (await form()).forms[0]?.then, { timeout: 15_000 }).toBe('/merci/');
	expect((await form()).behind).toBe(false);

	// Publish Again draws it from what it was published with: still Thanks, where it is.
	const again = await page.request.post(`/api/sites/${site.id}/pages/again`, { data: { addresses: ['/about/contact/'] } });
	expect(again.ok(), await again.text()).toBe(true);
	await expect.poll(async () => (await form()).forms[0]?.then, { timeout: 15_000 }).toBe('/merci/');
});
