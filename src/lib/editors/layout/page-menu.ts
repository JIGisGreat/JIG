/* What acts on a Layout's page (docs/editors/layout-editor/pages.md#the-page-strip): the page
   strip's right-click and the header's Page menu, for the page shown, so they're there with the
   strip hidden. Each is an undo step (./page-edits.ts). */

import { t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { pageAfterRemoving } from './page-list.ts';
import { addPage, deletePage, duplicatePage, movePage, setPage } from './page-edits.ts';
import { layouts, type LayoutInfo } from './layouts.svelte.ts';

/** The page `id` of `w`'s actions; `show` shows a page made, or the one after a page deleted
    when it was `current`. */
export function pageItems(w: LayoutInfo, id: string, current: string | null, show: (id: string) => void): MenuButtonItem[] {
    const at = w.pages.findIndex((p) => p.id === id);
    const page = w.pages[at];
    const shown = (made: string | null) => made && show(made);
    const templates = layouts.list.filter((l) => l.type === 'page_template');
    return [
        { id: 'add', label: t('Add Page'), icon: 'lucide:plus', description: tip('An empty page after it, on its template'), onclick: () => shown(addPage(w, id)) },
        { id: 'duplicate', label: t('Duplicate Page'), icon: 'lucide:copy', onclick: () => shown(duplicatePage(w, id)) },
        { id: 'delete', label: t('Delete Page'), icon: 'lucide:trash-2', disabled: w.pages.length < 2, description: w.pages.length < 2 ? tip('A Layout keeps one page at least') : tip('With everything on it'), onclick: () => {
            const next = pageAfterRemoving(w.pages, id);
            if (deletePage(w, id) && id === current) shown(next);
        } },
        { id: 'earlier', label: t('Move Earlier'), icon: 'lucide:arrow-left', separator: true, disabled: at <= 0, onclick: () => movePage(w, id, w.pages[at - 1].id) },
        { id: 'later', label: t('Move Later'), icon: 'lucide:arrow-right', disabled: at >= w.pages.length - 1, onclick: () => movePage(w, id, w.pages[at + 2]?.id ?? null) },
        {
            id: 'template', label: t('Document Template'), icon: 'lucide:panels-top-left', separator: true,
            children: [
                { id: 'none', label: t('None'), checked: !page?.template, onclick: () => setPage(w, id, { template: null }) },
                ...templates.map((l, i) => ({ id: l.id, label: l.name, separator: i === 0, checked: page?.template === l.key, onclick: () => setPage(w, id, { template: l.key }) }))
            ]
        }
    ];
}
