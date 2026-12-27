// Each search owns its input and result rows for the lifetime of the page.
const searches = [];

// Bootstrap can close a dropdown during document capture, before Escape
// reaches our bubbling listener. Remember who owned the key at dispatch.
const overlayKeys = new WeakSet();
window.addEventListener('keydown', event => {
    if (event.key === 'Escape' && document.querySelector(
        // Responsive drawers use .offcanvas-md etc. without the base .offcanvas class.
        ':is(dialog:modal, .modal.show, .modal[aria-modal="true"], [class*="offcanvas"][aria-modal="true"], .dropdown-menu.show)'
    )) {
        overlayKeys.add(event);
    }
}, true);

window.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || event.defaultPrevented || event.isComposing || overlayKeys.has(event)) return;
    const focus = document.activeElement;
    let search = searches.find(item => item.input === focus);
    if (!search) {
        if (focus?.isContentEditable || focus?.matches('textarea, select')) return;
        if (focus instanceof HTMLInputElement && !['button', 'submit', 'reset', 'image'].includes(focus.type)) return;
        search = searches.length === 1 ? searches[0] : searches.find(item => item.container.contains(focus));
    }
    if (!search || search.input.disabled) return;
    event.preventDefault();
    search.input.value = '';
    search.apply();
    search.input.focus();
});

/** Filter a fully loaded table or grid. Call refresh after changing its data. */
export function bindTableSearch(input, container, notice, options = {}) {
    if (searches.some(item => item.input === input || item.container === container)) {
        throw new Error('Each search needs its own input and results.');
    }
    const {normalize = text => text.toLowerCase()} = options;
    let records = [];

    function normalized(text) {
        const result = normalize(text);
        if (typeof result !== 'string') throw new TypeError('Expected normalized text.');
        return result;
    }

    function update(rebuild) {
        try {
            if (rebuild) {
                for (const {row} of records) {
                    if (!row.hasAttribute('data-search-row')) row.hidden = false;
                }
                records = Array.from(container.querySelectorAll('[data-search-row]'), row => ({
                    row,
                    cells: Array.from(row.querySelectorAll('[data-search-cell]'), cell => normalized(cell.textContent)),
                }));
            }
            const query = normalized(input.value.trim());
            for (const {row, cells} of records) {
                const hide = query !== '' && !cells.some(value => value.includes(query));
                if (row.hidden !== hide) row.hidden = hide;
            }
            input.disabled = false;
            notice.hidden = true;
        } catch {
            // A rebuild can fail halfway through indexing newly inserted rows.
            for (const row of container.querySelectorAll('[data-search-row]')) row.hidden = false;
            input.disabled = true;
            notice.hidden = false;
        }
    }

    function apply() {
        if (!input.disabled) update(false);
    }

    function refresh() {
        update(true);
    }

    searches.push({input, container, apply});
    input.addEventListener('input', apply);
    // Browser history can restore form values after pageshow.
    window.addEventListener('pageshow', () => setTimeout(apply, 0));
    refresh();
    return {refresh};
}
