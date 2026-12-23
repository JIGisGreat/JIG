/**
 * A long list drawn a page at a time as it's scrolled, as `IconGrid` and `MegaMenu` draw theirs:
 * the first page, then the next each time the end of what's drawn nears the view, through an
 * element put there with `{@attach paging.more}`. Unlike `VirtualList`, what's drawn stays drawn
 * and nothing is measured, so it suits a list whose items can't each be wrapped (a table's rows,
 * a grid's cards) and that's rarely scrolled through whole. A list shorter than `all_below` is
 * drawn whole, as it was.
 */
export class Paging {
    /** How many items are drawn. */
    limit = $state(0);

    readonly page: number;
    readonly all_below: number;
    /** The scrolling element to watch in; the nearest one around the end marker when not given. */
    readonly root: () => HTMLElement | null | undefined;

    constructor(page = 60, all_below = 150, root: () => HTMLElement | null | undefined = () => undefined) {
        this.page = page;
        this.all_below = all_below;
        this.root = root;
        this.limit = page;
    }

    /** Whether a list of `n` items is drawn a page at a time. */
    long = (n: number): boolean => n >= this.all_below;

    /** What's drawn of `items`: all of a short list, otherwise as far as `limit`, and at least as
        far as the item at `reach` (one chosen elsewhere, kept in reach). */
    slice<T>(items: T[], reach = -1): T[] {
        if (!this.long(items.length)) return items;
        return items.slice(0, reach < 0 ? this.limit : Math.max(this.limit, reach + 1 + this.page / 2));
    }

    /** Back to the first page (what's shown changed). */
    reset(): void {
        this.limit = this.page;
    }

    /** An attachment for the end of what's drawn: the next page once it nears the view, or once
        the view is past it (scrolled by its bar or a long jump, with more after the list). Made
        again for each page, so one that doesn't fill the view draws the next straight away. */
    more = (el: HTMLElement): (() => void) => {
        void this.limit;
        let root = this.root() ?? el.parentElement;
        while (root && !/(auto|scroll)/.test(getComputedStyle(root).overflowY)) root = root.parentElement;
        let done = false;
        const next = () => {
            if (done) return;
            done = true;
            this.limit += this.page;
        };
        const io = new IntersectionObserver(
            ([e]) => { if (e?.isIntersecting) next(); },
            { root, rootMargin: '0px 0px 200px 0px' }
        );
        io.observe(el);
        // Hidden (a closed panel, a search's other pages), it has no box, and waits.
        const passed = () => {
            const r = el.getBoundingClientRect();
            if (r.height && r.top < (root ? root.getBoundingClientRect().bottom : innerHeight)) next();
        };
        const scrolled = root ?? window;
        scrolled.addEventListener('scroll', passed, { passive: true });
        return () => {
            io.disconnect();
            scrolled.removeEventListener('scroll', passed);
        };
    };
}
