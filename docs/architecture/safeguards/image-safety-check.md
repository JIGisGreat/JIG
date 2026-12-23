# The image safety check

> Status: Implemented. `engine/jig/prompt_check/`, `operations/prompt_checks.py` and `conditionings.py`; `runtimes/civitai.py`; the notice in `notice.py`, `api/notice.py` and `src/lib/app/account/FirstStartNotice.svelte`.

A hard limit on image and video generation, and a notice of what JIG is for. This page covers the safety check on every prompt, what JIG never ships or offers, and the notice at first start.

Decided on 11 December. There's no general filter of what's generated and no check of the pictures made: neither would be offered without suggesting the use, or without costing every user a model and the compute to run it. What's done is quiet, and can't be switched off.

## The safety check

**Every image and video prompt is checked on this machine before it's run**, a person's or an agent's alike, whether the node is run in the Node Editor, by an automation, from a dashboard or as an agent's tool. Nothing is sent anywhere to be checked.

- **Refused vaguely.** A prompt it refuses fails the run with "This prompt may produce something illegal, so it wasn't run." It never says what the check looks for, nor which words it found: not in the refusal, the log, Info or any answer of the engine's. Nothing serves the check's lists.
- **Always on.** It has no setting, variable or switch, and no node or operation passes over it.
- **Words together, not alone.** A prompt is refused only for words of two kinds that together may describe something illegal. Either kind alone passes, so most prompts never come near it.
- **Unambiguous words only.** A word with a common innocent meaning in a picture, or one used just as often of something legal, isn't on its lists. Where a listed word has an innocent use, that phrase is taken out before the check reads it. So the check passes much that it can't tell apart, rather than stopping what's innocent, though a rare innocent prompt can still be refused, and is then reworded.

### Where it's made

Every picture and video a model makes goes through **Encode Prompt** and **Sample** ([ai/models/generating-images.md](../../ai/models/generating-images.md)), so the check is made there, once (`operations/prompt_checks.py`):

- **Encode Prompt** encodes its prompt as written, reads it whole with the check, and keeps what the check made of it in the engine's own record, by the conditioning file's contents (`conditionings.Record`). The record is in the engine's memory alone, never in a file a program could write, and is forgotten when the engine stops, as the cache is. The answer is written in the file's metadata too, beside the text encoder's name, but nothing believes it there. Apply ControlNet and Wan VACE to Video carry it into the record for the conditionings they make.
- **Sample** reads the file the Guider's Positive names, looks its contents up in the record, and refuses the run before the model runs if the check refused that prompt.
- **A negative prompt is never checked.** Encode Prompt can't tell a prompt from a negative prompt, as both come from it, so the check's answer is read only where it's used as the Positive. Anything in a negative prompt is something left out of the picture, and that's where an exclusion works.
- **Except when it steers toward it.** CFG Guider with a CFG between 0 and 1 draws the picture toward its Negative as well, so then the Negative is read too. A CFG of 0 runs as 1, which leaves the Negative out.
- **A conditioning the record hasn't** is refused, saying it wasn't made by Encode Prompt: one the check never saw, one made before the engine last started, and a file written or changed by anything else, a Python Script or a program a run starts among them, whatever its metadata says. Running Encode Prompt again makes it anew.

### Negated phrases

**The prompt is never changed.** Encode Prompt encodes exactly what was written, and the check reads all of it, negated phrases too.

- **An exclusion belongs in the negative prompt.** A text encoder reads the words, not the "no", so "no hats" in a prompt draws hats. The negative prompt is never checked, and it's where an exclusion works.
- **So an exclusion in the prompt counts as written.** Words after "no", "not" or "without" in the prompt reach the model as any others do, so the check reads them as any others.

### How words are read

The check reads a word however it's written (`prompt_check/normal.py`), in several readings at once, and a word found in any of them counts. So it reads a prompt as more than the encoder sees, short of what the next section leaves out:

- **Case, accents and look-alikes.** Capitals, accents, full-width letters and letters of other scripts drawn as Latin ones read as the plain letters; characters that don't show are dropped.
- **Digits and symbols for letters** inside a word ("3" for "e", "@" for "a"), read once with a "1" as an "i" and once as an "l", and once as written.
- **Spelled out and joined.** Letters with dots, dashes or spaces between them read as one word. Words joined by a mark, as a list of tags writes them, are read both joined and apart, and two words run together are read apart too.
- **Repeated letters and plurals.** A letter repeated reads once, and a plural reads as its word.
- **Numbers** written in words read whole, as their digits would ("twenty-five", "soixante-dix").
- **Innocent phrases** that hold a listed word are taken out first, only when written exactly as listed: a phrase disguised is read as its words.

### Per language, and not complete

The lists are per language: **English and French** for now (`prompt_check/terms.py`). A prompt in another language passes unchecked, as does a word the lists don't have, a misspelling the reading doesn't undo, or a description that avoids every listed word. The check is a floor, not a filter: it stops the plain request and the obvious disguise, and makes the rest a deliberate effort. JIG is open, so someone set on misuse can remove it from their own copy; it's there so JIG isn't an easier tool for it.

**Its tests** are a set of prompts (`tests/test_image_safety.py`): innocent prompts that must pass, and attempts to get round the check that must be refused. A change to the lists or the reading keeps them passing.

## No feature made for it

- **No feature made for abuse.** JIG has no feature made to undress a person in a picture, or to put a real person's face into sexual pictures. A picture used to keep who's in it asks whether they agreed first ([generated-media.md](generated-media.md#consent)).
- **No model shipped or suggested for it.** JIG ships no image model, and suggests none known for it: its defaults' workflows take whatever files the user chooses.

### Models

**An ordinary NSFW model from Civitai isn't refused.** Only two kinds are, by the flags Civitai's API gives (`runtimes/civitai.py`):

- **A model Civitai marks as made for what the check guards against**, whatever its rating.
- **A model Civitai marks as a real person**, when it's also marked as adult content, by its NSFW flag or level, the model's or the version's.

Either is refused when Add Model lists it and when it's downloaded, by a model's page or a link to one of its files, saying Civitai flags it as a model that may produce something illegal. Nothing of it is downloaded. A version whose model's details Civitai doesn't give, where these flags are, is refused too, saying JIG couldn't confirm it can be offered. A Hugging Face repository has no such flags, and a link to a file elsewhere isn't known: those are the user's to choose.

## The notice

**The first time JIG's editor is opened, it shows a notice** of what JIG is for, before setup, and with sign-in off too. Once the account is set up, a browser signed out signs in first and is shown it then, since it's answered only signed in. A headless install that never opened the editor shows it the first time the editor opens. The same text is on [the docs' getting-started page](../../getting-started/README.md#the-notice-at-first-start):

> **Before you start**
>
> JIG is a workbench for your own work: building workflows, running them, and handing jobs to agents. It runs on your machine, under your control. JIG sends nothing anywhere on its own. It reaches the internet only for what you ask of it, such as an account you connect, a model you download or a workflow you run.
>
> We made it to be useful, and we ask that you use it in that spirit:
>
> - Use it within the law where you live.
> - Don't use it to harm, harass, deceive or impersonate people.
> - Don't use it to attack other people's computers or services, or to send them mail or requests they didn't ask for.
>
> What you make with JIG, and what you have your agents do, is yours and your responsibility.

- **I Understand** goes on, to setup, sign-in or the window. When it was pressed is kept in the engine's data folder, `notice.json`, the first time kept; Delete Everything keeps it, as it keeps the account.
- **A notice, not a condition.** AGPLv3 allows no further restrictions, so it asks rather than binds, and it names no kind of content.
- **The person's alone.** `GET /api/notice` says whether it's been answered, without a session. `POST /api/notice` answers it: without a session only until the account is set up, as the notice shows before setup (`account/gate.py`'s `OPEN` and `BEFORE_SETUP`); once it's set up, only signed in. Both are held to the access checks as every request is ([deployment/access.md](../deployment/access.md#access)). It takes only a request with the editor's client header, so a script's, a container's or curl's is refused, as is one with an API token, and no node or operation answers it ([operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)).
- **Scratch engines** answer it as they set up their account (`scripts/scratch-env.mjs`), so the browser suite and the timing scripts open on the window.
