/* One item of a Repeat that repeats its own components
   (docs/editors/layout-editor/interface-and-bindings.md#one-for-each-item): the widget that holds
   the Repeat, shown again for an item. Its components bind to the item's fields (`item` bindings);
   the controls inside the Repeat hold a value per item, in a scope of their own; everything else
   (parameters, data sources, the controls outside it) is the widget's, so a repeated Button runs
   the widget's own data sources. */

import { untrack } from 'svelte';
import type { Binding } from '#lib/graph/bindings.ts';
import type { FormResult } from '#lib/editors/dashboard/dashboards.svelte.ts';
import { WidgetInstance } from './instance.svelte.ts';
import { fieldOf } from './items.ts';
import type { LayoutComponent } from './layout-types.ts';

export class ItemInstance extends WidgetInstance {
	private readonly parent: WidgetInstance;
	private readonly item: () => unknown;
	private readonly repeat: string;

	constructor(parent: WidgetInstance, repeat: LayoutComponent, index: number, item: () => unknown) {
		const { widget, params, starter } = parent.parts;
		super(widget, params, `${parent.scope}/${repeat.id}/${index}`, starter, parent.within, parent.still, parent.samples);
		this.parent = parent;
		this.item = item;
		this.repeat = repeat.id;
	}

	/** Whether a control is one the Repeat repeats, holding a value per item: the Repeat is
	    among the containers it's in. */
	private inside(id: string): boolean {
		return untrack(() => {
			const list = this.components;
			let at = list.find((c) => c.id === id)?.parent;
			for (let n = 0; at && n < list.length; n++) {
				if (at === this.repeat) return true;
				at = list.find((c) => c.id === at)?.parent;
			}
			return false;
		});
	}

	override get wireScope(): string {
		return this.parent.wireScope;
	}

	override value(b: Binding | undefined): unknown {
		if (b?.kind === 'item') return fieldOf(this.item(), b.field);
		return super.value(b);
	}

	/** A Posts list inside the Repeat lists what it does outside it. */
	override posts(c: LayoutComponent): unknown[] {
		return this.parent.posts(c);
	}

	override result(source: string): FormResult | undefined {
		return this.parent.result(source);
	}

	override control(id: string): unknown {
		return this.inside(id) ? super.control(id) : this.parent.control(id);
	}

	override setControl(id: string, v: unknown): void {
		if (this.inside(id)) super.setControl(id, v);
		else this.parent.setControl(id, v);
	}

	override run(source: string, manual = true, fresh = false, asked = false): Promise<void> {
		return this.parent.run(source, manual, fresh, asked);
	}
}
