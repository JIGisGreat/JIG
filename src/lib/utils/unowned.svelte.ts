/* An object a store keeps after the component that asked for it has gone (B18). A `$derived` in
   a class belongs to the effect it's made in: made while a component sets up or renders, it's
   that component's, and once the component is destroyed it keeps its last value for good
   (Svelte's `derived_inert`). Made here, it belongs to a root effect nothing destroys. */

export function unowned<T>(make: () => T): T {
	let made: T | undefined;
	$effect.root(() => {
		made = make();
	});
	return made as T;
}
