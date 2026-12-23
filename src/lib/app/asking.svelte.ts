/* A question the window asks before something is done, wherever it's asked from: whether to go
   on (`askFirst`: deleting what a site uses,
   docs/library/sites/building-a-site.md#what-a-site-uses) or a name for what's made (`askName`: a
   Simple Site's). `AskingDialog.svelte`, mounted once in the window, draws the one asked last;
   asking again answers the one before as cancelled. */

export interface Question {
	title: string;
	description: string;
	/** The button that goes on. */
	label: string;
	/** Asking for a name: the field's label and what's typed in it at first. */
	field?: { label: string; value: string };
	/** A deletion, drawn as one. */
	danger?: boolean;
	/** A second way to go on, beside the first (`askEither`): its button's label. */
	other?: string;
}

/** What `answer` is given when the other button is pressed. */
export const OTHER = '\u0000other';

export const asking = $state<{ question: Question | null; answer: ((typed: string | null) => void) | null }>({ question: null, answer: null });

function ask(q: Question): Promise<string | null> {
	asking.answer?.(null);
	return new Promise((resolve) => {
		asking.question = q;
		asking.answer = (typed) => {
			asking.question = null;
			asking.answer = null;
			resolve(typed);
		};
	});
}

/** Whether to go on, asked with what it does. */
export const askFirst = async (q: Omit<Question, 'field'>): Promise<boolean> => (await ask(q)) !== null;

/** Two ways to go on, or Cancel: `label`'s button gives 'first', `other`'s 'other'. A workflow
    changed elsewhere: Overwrite or Reload. */
export const askEither = async (q: Omit<Question, 'field'> & { other: string }): Promise<'first' | 'other' | null> => {
	const answer = await ask(q);
	return answer === null ? null : answer === OTHER ? 'other' : 'first';
};

/** A name typed for what's made, trimmed; null for Cancel. */
export const askName = async (q: Question & { field: { label: string; value: string } }): Promise<string | null> => {
	const typed = await ask(q);
	return typed === null ? null : typed.trim();
};
