# Forms and visitors

> Status: Implemented (`sites/inbound.py`, `operations/forms.py`, `sites/forms.js`, `moves.js`).

A published page runs no workflow, so a visitor can't make JIG do work. This page covers the one way a visitor reaches JIG, a Form sent to the public server, its limits and what to trust in it, and what else on a page a visitor can use.

## Forms

A **Form** is a container in the Layout Editor (Layout › Panels): the controls inside it, and a button to send them.

- **In a widget,** its button fires **Submit**, which runs what it's set to, as a Button's Press does.
- **On a published page,** it's how a visitor reaches JIG, and the only way. It's a plain HTML form, sent to the public server, left in a folder, and taken by the engine into the site's **submissions table**, a record each, which fires **Form Submitted** triggers.

**Its properties:**

- **Name**: what its records and triggers know it by;
- **Button**: its button's label;
- **Thank You**: shown under it once it's sent;
- **Then Go To**: where the visitor goes instead.

**Then Go To is kept by page,** as a [Link](publishing.md#links-to-the-sites-pages) is: a target picked (`page:<layout key>`), or a web address, or an address in the site typed, as before targets.

- A target is drawn as the address its page has now (`/thanks/`), which the public server sends the visitor on to, under the site's own path.
- The page keeps it in its `links`, so when that page moves, the spans' pass draws the form's page again.
- One not published goes nowhere: the Thank You shows, and Unlinked names it.
- An http(s) address is sent on to whole. Anything else is refused at publishing.

**What it sends.** The publish page draws each control a page can send as the browser's own field, in the theme's look, named by its Label (`PageField.svelte`, `page-forms.ts`): a Text Field (text, an email or a web address), Text Area, Number Field, Slider, Select, Radio Buttons, Checkboxes, Switch, Date, Time and Phone.

- Two with one Label are told apart as `Email 2`. `form`, `page`, `received` and `website` are taken.
- The browser checks Required, an email address, and a number's range before it sends.
- What else is in a Form is drawn still.
- The page tells the engine what each Form takes, its fields, kinds, options and bounds, kept with the page in the site's document.

## Sending a form

**Sending.** A page with a Form is linked to the site's forms script (`sites/forms.js`).

1. As the page opens, it asks the public server for a **challenge** (`GET <site>/_form`), signed by a key the server makes as it starts.
2. On sending, the browser finds a number whose SHA-256, after the challenge, starts with 18 bits of zero: about 260,000 tries, and under a second.
3. It sends the form as an ordinary `POST <site>/_form`.

A form needs script to be sent: one that's sent without it is refused.

**What the public server takes** (`sites/inbound.py`):

- a form a page has, sent as a form's body of 64 KB at most;
- its challenge signed for this site, asked for three seconds to two hours before, proved, and never used before;
- its trap empty: a field off the page that a person never fills in;
- its fields right for their kinds (a line at most 1,000 characters, text 10,000), what it doesn't take left out;
- at most five from one visitor in ten minutes, and from a hundred visitors to a site an hour. A visitor is an address, from a proxy in `JIG_TRUSTED_PROXIES`, or for IPv6 its /64, the network a home or a server is given;
- at most a hundred to one form in an hour, and a thousand to a site in a day, from however many visitors;
- none while the site's submissions are full ([below](#limits-and-trust)).

**Back to the page.** What's taken is written whole into `data/forms/<site>/`, at most a thousand waiting, with no address of the visitor's. The visitor is sent back to the page at `#jig-sent-<id>`, which shows its Thank You by CSS alone, or on to its page. One that isn't taken goes back to `#jig-failed-<id>`, saying to try again later, with no reason a bot could learn from.

**What the engine does** (`operations/forms.py`). Every two seconds, and first as it starts, so nothing sent while it was stopped is lost:

1. It takes each one waiting into the site's submissions table: a record of the fields by name, with its **form**, **page** and when it was **received**, made by *a visitor* in the log.
2. It fires each enabled **Form Submitted** trigger whose sites (any, when none are chosen) and form name match ([triggers.md](../../automation/triggers.md#kinds)).

The run gets the record, the **Fields**, the form, page, site and time, so an automation can send a reply, notify, or hand it to an agent. A record already taken before JIG stopped isn't taken twice. While the database can't be reached, what's waiting stays in the inbox and is taken once it can.

**At scale:** writing one into the inbox takes about half a millisecond. The engine takes 500 into the table in about 0.6 s, and looking in an empty inbox costs under a millisecond. In the browser, the proof takes about 0.1 s for every 65,000 tries on a desktop, so about 0.4 s, longer on an old phone.

### Limits and trust

**The site's limit is a trade-off.** It counts visitors, not submissions, so a few visitors can't use it up for everyone else. A visitor counted already in the hour is still taken, up to their own five in ten minutes, and a new one is refused once a hundred have sent one. So it takes a hundred addresses, or a hundred IPv6 /56 networks (a home's own, counted as one however many /64s it has; a visitor's own five in ten minutes is counted at the /64), to stop a site's forms for new visitors for an hour, and the inbox's thousand waiting keeps a flood from piling up while the engine takes them. What's refused is refused, and nothing already taken is lost. A form that matters more than that is better on a site of its own.

**A site keeps 10,000 submissions at most.** Once its table has that many, the engine marks its inbox full: a visitor's form is answered with a plain page saying the site isn't taking forms just now, the owner is told in Info and the tray, and what was waiting stays until some are deleted. These limits, and why, are in [safeguards/automated-attacks.md](../../architecture/safeguards/automated-attacks.md#forms).

**What a visitor sends is anyone's text.** An automation that hands it to an agent with tools hands it to whoever filled in the form, who can write instructions for the agent in it. Give such an agent only the tools its reply needs, and treat what it was sent as the visitor's words, not the user's.

## What a visitor can use

A published page runs no workflow, so a widget on it **shows what its workflow gave when it was published, or what runs in the visitor's browser**.

Settled (November 2026): the site's script moves Tabs, Accordions and Carousels; every other control stays as it starts; the widgets a page shows run theirs as it's published; and the Layout Editor marks what a page can't use, but never refuses it.

**When it's published,** its data sources that run on load or on a timer run first ([Filling](../../editors/layout-editor/running-and-rendering.md#filling)).

- So do those of the widgets its Widget and Repeat components show, however deep, a level at a time. Each is given its parameters by what holds it, and a Repeat's widget runs once for each item.
- There are 200 runs at most, past which a widget is drawn without running its own, as the log says.
- A timer's source runs then and not again: the page shows what it gave until it's published again, which an automation can do on a schedule.
- One that only a control or Refresh runs never runs, and what it feeds is empty.

**In the visitor's browser:** a **Tab**, an **Accordion**'s sections and a **Carousel**'s slides work, by a script of the site's own (`moves.js`), linked from the pages that have one, as [search](posts.md#search)'s is.

- Every tab and section is drawn when the page is, those not shown hidden. So a page without the script shows the first tab and the sections opened at first.
- The script shows and hides them, one section open at a time unless Several Open, and slides a Carousel by its buttons, by touch or by a trackpad.
- A **Search** and the controls in a **Form** work too.
- Any other control does nothing, since what it would change needs a workflow or the widget's own runtime. It's drawn as it starts, and named in **Still**, Publish Page's output, as are the sources that never run, with the widget each is in.

**Shown and hidden by a control:** a **Switch** or a **Choice** that a component's [Visible](../../editors/layout-editor/layout.md#visible) is bound to works too.

- What it shows is in the page, hidden while it's off, and `moves.js` shows and hides it as the visitor changes the control, by the browser's own inputs. It compares a Choice's option with the binding's Is, as the editor does.
- A component hidden by anything else isn't in the page at all.
- A Select or Checkboxes bound so is drawn as it starts, as their pickers need JIG's runtime.

**The Layout Editor says so** ([layout-editor.md](../../editors/layout-editor/web-pages.md#on-a-published-page)), in a Page or a Web Template:

- a mark on each such control in the component tree, and a note in its panel;
- a note on each source that runs once or never;
- on a widget it shows or offers (the Add menu's Widget, the Widget picker), what of it does nothing.

It marks and never refuses: a page can hold anything, drawn as it starts.

**At scale:** a Repeat of 100 items, each a widget with a data source, ran its 100 runs in about 0.07 s with a workflow that adds ten, most of a page's time being its workflows'. `moves.js` is about 4 KB.
