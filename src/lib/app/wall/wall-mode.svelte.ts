/* Whether the page is a wall display (docs/editors/dashboard/wall-display.md#editors-on-a-wall),
   where the editors that change the setup are view-only or not shown: each editor type says which
   it is (`EditorInfo.wall`, `editors.ts`). The wall is a page of its own, never beside the window,
   so it's the page's: set by `WallDisplay` as it sets up, before its areas are drawn, and read by
   the editors, their menus and keys, and the stores they act through. The wall is one
   dashboard, with no window round it to open things in, so showing something elsewhere finds
   only the wall's own area widgets (`wallAreas`, `open-editor.svelte.ts`) and never takes an area
   (docs/editors/dashboard/wall-display.md). */

import { EDITORS, type WallUse } from '../editors.ts';
import type { AreaLeaf, EditorType } from '../layout.svelte.ts';
import { embedded, outerArea } from '../layout/store.svelte.ts';

/** The wall's own area, the dashboard it shows. */
export const WALL_AREA = 'wall';

const page = $state({ wall: false });

/** The page is a wall display: what changes the setup is view-only or not shown. */
export function onWall(): boolean {
	return page.wall;
}

/** `WallDisplay`'s, as it sets up and as it goes. */
export function setWall(on: boolean): void {
	page.wall = on;
}

/** How an editor type is shown here: as anywhere, view-only, or a notice in its place on a wall. */
export function wallUse(type: EditorType): WallUse | 'notice' {
	if (!page.wall) return 'use';
	return EDITORS[type]?.wall ?? 'notice';
}

/** The areas in the wall's dashboard's widgets: all a wall can show something in. Never the
    wall's own area, which shows its one dashboard. */
export function wallAreas(): AreaLeaf[] {
	return Object.values(embedded).map((e) => e.leaf).filter((a) => outerArea(a.id) === WALL_AREA);
}
