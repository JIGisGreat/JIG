/* The Layout Editor's Render… (docs/editors/layout-editor/running-and-rendering.md#rendering): a
   layout of fixed-size pages drawn to a PDF, or a PNG of each page, where the file dialog says, as
   saved, its parameters at their defaults: Render Layout's own operation. What it left out from
   the web is said after. */

import { engineCall, report } from '#lib/app/engine.svelte.ts';
import { rpt, t } from '#lib/i18n/i18n.svelte.ts';
import { listOf } from '#lib/utils/list.ts';
import { chooseFile } from '../files/file-dialog.svelte.ts';
import { baseName } from '../files/files.svelte.ts';
import type { LayoutInfo } from './layout-types.ts';

interface Rendered {
	paths: string[];
	skipped: string[];
}

/** Ask where to render `w`, then render it there. */
export function askRender(w: LayoutInfo): void {
	chooseFile({
		title: t('Render “{name}”', { name: w.name }),
		action: t('Render'),
		action_icon: 'lucide:printer',
		mode: 'save',
		name: `${w.name}.pdf`,
		extension: '.pdf',
		extensions: ['.pdf', '.png'],
		onpick: async (path) => {
			const done = await engineCall<Rendered>('POST', `/api/layouts/${encodeURIComponent(w.id)}/render`, { path, if_exists: 'overwrite' });
			if (!done) return;
			const [first] = done.paths;
			const n = done.paths.length;
			report('info', n === 1 ? rpt('Rendered {name} to {file}', { name: w.name, file: baseName(first) }) : rpt(['Rendered {name} to {n} picture', 'Rendered {name} to {n} pictures'], { name: w.name, n }), {}, 4000);
			const left = done.skipped;
			if (left.length) report('warning', rpt(['Left out {n} thing from the web, drawn as an empty frame: {list}', 'Left out {n} things from the web, drawn as empty frames: {list}'], { n: left.length, list: listOf(left) }), {}, 8000);
		}
	});
}
