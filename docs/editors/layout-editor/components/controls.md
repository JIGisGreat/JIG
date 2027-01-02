# Controls

> Status: Implemented.

The other controls, how typed values are checked, and file fields.

## The other controls

The design system's other controls:

- **Icon Button** (Controls › Actions): only an icon. Its Label is its tooltip and its name. It fires **Press**, or goes to its [Link](links.md#links). Plain at first.
- **Button Group** and **Split Button** (Controls › Actions): a Button Group's Buttons side by side, joined or apart; a Split Button's Label with a Menu of others beside it. Each fires **Press** and holds the label of the one pressed, so the data sources it runs can read which. Their buttons are separated by commas, or a list of text, or items with a Label and an Icon.
- **Theme Switch** (Controls › Actions): a published page's button between its site's light and dark sides ([Light and dark](../../../library/sites/publishing-basics.md#light-and-dark)).
- **Language Switcher** (Controls › Navigation): links to a published page's versions in its site's other languages ([The Language Switcher](../../../library/sites/languages.md#the-language-switcher)).
- **Search** (Controls › Text): words to search for. It fires Change once typing settles or on Enter, as a list's search sends them. On a published page, it searches the site's posts ([library/sites/posts.md](../../../library/sites/posts.md#search)).
- **Colour** (Controls › Choice): a colour picked or typed, as `#rrggbb`.
- **Options** of a Select, Multi-select, Choice and Checkboxes, and the values a list control holds: separated by commas, or a list of text or of items (`display-items.ts`).
  - Each item is read by its Value (or ID, Key) and its Label (or Title, Name, Text), either standing for the other. So List Models' Models gives its models' values and names.
  - Each value is offered once.
  - An item with neither is left out, and in the Layout Editor the control says how many were.
- **Stepper** and **Pagination** (Controls › Navigation): a Stepper's Steps one under another (text, or items with a Label and a Description), those before the current one done; and a Pagination's page numbers. Each holds a number from 1, the current step or the page shown, set by clicking one, and fires Change.

## Checking what's typed

**Each control checks what its kind and properties imply** (`checks.ts`):

- an Email's shape (`name@example.com`);
- a Web Address's (`http://` or `https://`, or none);
- a Number Field's or a Counter's Min and Max and Whole Numbers;
- a Date's or a Calendar Month's real day, as `YYYY-MM-DD`;
- a Time's `HH:MM`;
- a Phone's whole number with its country's code;
- a Colour's `#rrggbb`;
- a Code's length and characters.

**Required.** A control that can hold nothing has **Required** too, after its own properties: a Switch must be on, a Rating given a star, a list given an item. Those that always hold something don't: a Slider, a Range, a Number Field, a Colour, the buttons, a Stepper and Pagination. Nor does Search, since an empty search is still a search.

**Showing what's wrong.** It shows under the control, in both forms, once the control is touched: once the user leaves it or fires its event, or an event that reads it waits for it. An empty Required field doesn't start out red. Where the control's design-system component takes an `error`, its field is outlined too.

**An event waits while a control it reads is wrong.** That's the control firing it, the controls given to the data sources it runs, and those given by the widget's outputs, which its [answer](../../chat/widgets.md#answering) and its [wires](../../dashboard/apps.md) carry. Nothing runs and nothing is sent, and each wrong control shows why. This is for the user, not for safety, which stays where values are used: a workflow still checks what it's given, and a value bound from elsewhere isn't held back.

## File fields

The Image Field and File Field hold a file's path, as a node's path input does. The file is either:

- chosen with the file dialog (a picture from the files or the image resources); or
- brought from the user's computer, by its button, by its drop zone while none is chosen (the design system's Dropzone, which Drop Zone turns off), or by a drop anywhere on it. It goes into a folder in the files folder (Uploads To, *Uploads* at first), its name numbered if it's taken.

The Image Field shows the picture.
