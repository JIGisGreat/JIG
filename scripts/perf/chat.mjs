/* `npm run perf -- chat` and `chats`: the Chat editor with a long chat, scrolled, and its list
   with many chats. */
import { act, clicked, fps, frames, median } from './timing.mjs';
import { browse, switchArea } from './app.mjs';

export async function chat({ page }) {
	await act(page, 'switch area to Chat', () => switchArea(page, 'Node Editor', 'Chat'));
	await act(page, 'open Long chat (500 messages)', async () => {
		await browse(page, 'Browse chats', /Long chat/);
		await page.getByText('Answer 249.').waitFor();
	});
	// Scrolling it with the messages' boxes solid, then see-through, each blurring what's behind it (E22).
	const scroll = (name) => fps(page, name, async () => {
		const box = await page.locator('.ce-scroll').boundingBox();
		await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
		for (let i = 0; i < 60; i++) {
			await page.mouse.wheel(0, -120);
			await frames(page);
		}
	});
	await scroll('scroll 60 steps, boxes solid');
	await page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Editor Settings' }).click();
	await sidebar.getByRole('combobox', { name: /^Message Boxes/ }).click();
	await act(page, 'boxes see-through', () => page.getByRole('option', { name: 'See-through', exact: true }).click());
	await scroll('scroll 60 steps, boxes see-through');
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Chat', 'Node Editor'));
}

export async function chats({ page }) {
	await act(page, 'switch area to Chat, its list showing 500 chats', async () => {
		await switchArea(page, 'Node Editor', 'Chat');
		await page.getByRole('listbox', { name: 'Chats' }).getByText('Chat number 19', { exact: true }).waitFor(); // pinned, so drawn in view
	});
	const toggle = page.getByRole('toolbar', { name: 'Chat header' }).getByRole('button', { name: 'List' });
	await median('Chat list on (T), 500 chats', 7, async () => {
		await clicked(page, toggle);
		return clicked(page, toggle);
	});
	// The Chats editor is no longer offered (E96): its list is the Chat editor's, timed above.
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Chat', 'Node Editor'));
}
