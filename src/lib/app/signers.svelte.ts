/* Trusted Signers (docs/library/sharing/signing.md#trusted-signers): the keys whose packages JIG
   trusts, listed in Preferences › Connections › SSH Keys beside the known hosts, removed there, and
   added only by the user: there, by a public line and the fingerprint its owner gave, or from the
   Import dialog, a package's signer confirmed. Trusting has no node and no callable operation
   (docs/architecture/operations/how-it-works.md#the-exceptions): `POST /api/ssh/signers` takes only
   this tab's client header and `confirm`. The requests are thrown for the caller to show. */

import { engineCallOrThrow as call, onDataChange } from './engine.svelte.ts';
import { message } from './errors.ts';
import { reconcile } from '#lib/utils/reconcile.ts';

export interface TrustedSigner {
	name: string;
	/** The key's type, as its public line has it: `ssh-ed25519`, `ssh-rsa`. */
	type: string;
	key: string;
	fingerprint: string;
	/** Its public line, as `authorized_keys` and `github.com/<user>.keys` give it. */
	public_key: string;
	/** UTC, ISO 8601. */
	added: string;
}

export const signers = $state<{ list: TrustedSigner[]; loaded: boolean; error: string | null }>({
	list: [],
	loaded: false,
	error: null
});

export async function loadSigners(): Promise<void> {
	try {
		// Only what changed is changed, so a list of hundreds isn't drawn again for one more.
		const got = (await call<{ signers: TrustedSigner[] }>('GET', '/api/ssh/signers')).signers;
		signers.list = reconcile(signers.list, got) as TrustedSigner[];
		signers.error = null;
	} catch (e) {
		signers.error = message(e);
	} finally {
		signers.loaded = true;
	}
}

/** Trust a key to sign packages, once the user has confirmed its fingerprint: the engine refuses
    one that isn't the key's. An empty name is the key's comment. */
export async function trustSigner(public_key: string, fingerprint: string, name: string): Promise<TrustedSigner> {
	const made = await call<TrustedSigner>('POST', '/api/ssh/signers', { public_key, fingerprint, name, confirm: true });
	await loadSigners();
	return made;
}

/** Stop trusting a key: what it signs is then from an unknown signer. */
export async function removeSigner(fingerprint: string): Promise<void> {
	await call('DELETE', `/api/ssh/signers?${new URLSearchParams({ fingerprint })}`);
	signers.list = signers.list.filter((s) => s.fingerprint !== fingerprint);
}

// Removed by a node, or changed in another tab: read again if shown.
onDataChange((c) => {
	if (signers.loaded && ['trusted_signers', '*'].includes(c.what)) void loadSigners();
});
