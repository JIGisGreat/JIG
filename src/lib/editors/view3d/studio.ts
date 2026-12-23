/* Solid shading's studio light (docs/editors/3d-viewer.md#shading): a sky above and a key light
   from the viewer's upper left, turning with the view. The 3D Viewer's, and its thumbnails'
   (`thumbnail-draw.ts`). */

import { DirectionalLight, HemisphereLight, type Object3D } from 'three';
import { basis, type Pose } from './view3d-view.ts';

export class Studio {
	readonly sky = new HemisphereLight(0xffffff, 0x404040, 1.6);
	readonly key = new DirectionalLight(0xffffff, 1.8);

	constructor() {
		this.sky.position.set(0, 0, 1);
	}

	/** What's added to a scene to light it. */
	get lights(): Object3D[] {
		return [this.sky, this.key, this.key.target];
	}

	set visible(on: boolean) {
		this.sky.visible = this.key.visible = on;
	}

	/** The key light placed for a view: from its upper left, at what it looks at. */
	aim(p: Pose): void {
		const { right, up, back } = basis(p.az, p.el);
		this.key.position.set(...([0, 1, 2].map((i) => p.target[i] - right[i] + up[i] * 1.5 + back[i]) as [number, number, number]));
		this.key.target.position.set(...p.target);
		this.key.target.updateMatrixWorld();
	}
}
