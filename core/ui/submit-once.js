// Only reserve ordinary same-window POST navigation. Controls stay successful.
const pending = new Map();
const defaultLabel = document.querySelector('script[src="/_starter/submit-once.js"]')?.dataset.pendingLabel;

// Common field names like "method" can hide the form's own properties.
function attribute(form, name) {
    return Element.prototype.getAttribute.call(form, name);
}

function supported(form, button) {
    if (attribute(form, 'data-starter-submit-once') === null) return false;
    const method = button?.getAttribute('formmethod') ?? attribute(form, 'method');
    if (method?.toLowerCase() !== 'post') return false;
    // Even an empty submitter override replaces the form target before base lookup.
    const explicit = button?.getAttribute('formtarget') ?? attribute(form, 'target');
    const target = explicit || document.querySelector('base[target]')?.target || '_self';
    switch (target.toLowerCase()) {
        case '_self': return true;
        case '_parent': return window.parent === window;
        case '_top': return window.top === window;
        case '_blank': return false;
        default: return target === window.name;
    }
}

function restore(form, state) {
    pending.delete(form);
    state.status.remove();
    if (attribute(form, 'aria-busy') !== 'true') return;
    if (state.busy === null) Element.prototype.removeAttribute.call(form, 'aria-busy');
    else Element.prototype.setAttribute.call(form, 'aria-busy', state.busy);
}

function reserve(event) {
    const form = event.target;
    if (!event.cancelable || event.defaultPrevented || !(form instanceof HTMLFormElement)) return;
    if (!supported(form, event.submitter)) return;
    const previous = pending.get(form);
    if (previous) {
        if (!previous.event?.defaultPrevented) {
            event.preventDefault();
            event.stopImmediatePropagation();
            return;
        }
        restore(form, previous);
    }

    const status = document.createElement('span');
    status.role = 'status';
    const state = {event, status, busy: attribute(form, 'aria-busy')};
    pending.set(form, state);
    Element.prototype.setAttribute.call(form, 'aria-busy', 'true');
    // Keep the live region outside the busy subtree, including for hidden row forms.
    Element.prototype.after.call(form, status);

    // Microtasks can run between native event listeners. Check cancellation
    // in the next task, after even a late editor or application listener.
    setTimeout(() => {
        if (pending.get(form) !== state) return;
        if (state.event?.defaultPrevented) return restore(form, state);
        state.event = null;
        status.textContent = attribute(form, 'data-pending-label') || defaultLabel || 'Saving…';
    }, 0);
}

// Confirmation intercepts on window capture, before this reservation.
document.addEventListener('submit', reserve, true);
document.addEventListener('formdata', event => {
    // Native submission builds its payload after submit dispatch. A listener
    // building FormData during validation can still cancel the submission.
    const state = pending.get(event.target);
    if (state?.event?.eventPhase === Event.NONE && !state.event.defaultPrevented) {
        state.event = null;
    }
}, true);
window.addEventListener('pageshow', event => {
    // Initial pageshow follows load handlers, which may already have submitted.
    if (!event.persisted) return;
    for (const [form, state] of pending) restore(form, state);
});
