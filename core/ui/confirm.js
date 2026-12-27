// One dedicated POST form per action. Keep the buttons disabled until setup succeeds.
const dialog = document.getElementById('starter-confirm');
const notice = document.getElementById('starter-confirm-notice');
const buttons = [...document.querySelectorAll('button[data-starter-confirm]')];
const forms = new Map();
const title = dialog?.querySelector('.modal-title');
const description = dialog?.querySelector('.modal-body');
const cancel = dialog?.querySelector('.btn-secondary');
const accept = dialog?.querySelector('[data-confirm-accept]');
let defaults;
let selected;
let focusTrigger;
let authorized;

// A field named "action" or "method" can hide the native property on its form.
function property(form, key) {
    return Reflect.get(HTMLFormElement.prototype, key, form);
}

// Image submitters are excluded from form.elements. Scan once for the whole
// initial page, then recheck on opening and accepting the selected action.
function imageForms() {
    return new Set([...document.querySelectorAll('input[type="image"]')].map(image => image.form));
}

function valid(form, button, images = imageForms()) {
    if (!form || button.form !== form || !button.dataset.starterConfirm?.trim()) return false;
    if (property(form, 'method') !== 'post' || button.closest('fieldset:disabled')) return false;
    if (images.has(form)) return false;
    const controls = [...property(form, 'elements')];
    if (button.type === 'button') {
        return controls.every(control => control === button || control.type === 'hidden');
    }
    if (button.type !== 'submit' || (button.hasAttribute('formmethod') && button.formMethod !== 'post')) {
        return false;
    }
    return !controls.some(control => control !== button && control.type === 'submit');
}

function snapshot(form, button) {
    const submitter = button.type === 'submit' ? button : undefined;
    const payload = [...new FormData(form, submitter)];
    const settings = ['action', 'method', 'target', 'enctype', 'noValidate'].map(key => property(form, key));
    // Empty overrides and absent overrides can have identical DOM properties
    // but send to different destinations.
    settings.push(button.type, button.formAction, button.getAttribute('formaction'), button.formMethod,
        button.getAttribute('formtarget'), button.getAttribute('formenctype'),
        button.formNoValidate, button.dataset.starterConfirm);
    return {form, button, submitter, settings, payload};
}

function unchanged(original) {
    const {form, button, settings, payload} = original;
    if (!button.isConnected || button.disabled || !form.isConnected || !valid(form, button)) return false;
    const current = snapshot(form, button);
    return settings.every((value, i) => value === current.settings[i])
        && payload.length === current.payload.length
        && payload.every(([key, value], i) => {
            const [newKey, newValue] = current.payload[i];
            // Empty file inputs produce a new, unnamed File for each FormData.
            return key === newKey && (value === newValue ||
                (value instanceof File && newValue instanceof File && !value.name && !newValue.name));
        });
}

function unavailable(button) {
    button.disabled = true;
    notice.hidden = false;
}

function openDialog(form, button) {
    if (selected || button.disabled || dialog.classList.contains('show')) return;
    if (Element.prototype.matches.call(form, '[data-starter-submit-once][aria-busy="true"]')) return;
    if (!valid(form, button)) return unavailable(button);
    selected = snapshot(form, button);
    focusTrigger = button;
    accept.disabled = false;
    const data = button.dataset;
    title.textContent = data.confirmTitle || defaults.title;
    cancel.textContent = data.confirmCancel || defaults.cancel;
    accept.textContent = data.confirmAccept || defaults.accept;
    description.textContent = data.starterConfirm;
    accept.className = 'btn ' + ('confirmDanger' in data ? 'btn-danger' : 'btn-primary');
    modal.show();
    // This non-fading dialog opens synchronously. A prevented show emits no hidden event.
    if (selected && !dialog.classList.contains('show')) restoreFocus();
}

function restoreFocus() {
    const trigger = focusTrigger;
    focusTrigger = undefined;
    selected = undefined;
    const available = button => button?.isConnected && button.matches(':enabled') && button.getClientRects().length;
    const target = available(trigger) ? trigger : buttons.find(available);
    if (target) return target.focus();
    const main = document.querySelector('main');
    if (main) {
        if (!main.hasAttribute('tabindex')) main.tabIndex = -1;
        main.focus();
    }
}

function confirm() {
    if (!selected) return;
    const original = selected;
    modal.hide();
    if (selected) return; // A listener cancelled dismissal.
    const {form, button, submitter} = original;
    if (!unchanged(original)) return unavailable(button);
    // requestSubmit validates synchronously and may never dispatch a submit event.
    authorized = original;
    try {
        if (submitter) HTMLFormElement.prototype.requestSubmit.call(form, submitter);
        else HTMLFormElement.prototype.requestSubmit.call(form);
    } finally {
        authorized = undefined;
    }
}

function intercept(event) {
    const form = event.target;
    const button = forms.get(form);
    if (authorized?.form === form && authorized.submitter === (event.submitter ?? undefined)) {
        authorized = undefined;
        return;
    }
    if (!forms.has(form) && !event.submitter?.hasAttribute('data-starter-confirm')) return;
    // Capture before form and document submit handlers, including submit-once.
    event.preventDefault();
    event.stopImmediatePropagation();
    if (button?.type === 'submit' && (!event.submitter || event.submitter === button)) openDialog(form, button);
}

function initialize() {
    // Disabled controls alone cannot block a script calling requestSubmit().
    for (const button of buttons) {
        const form = button.form;
        forms.set(form, forms.has(form) ? null : button);
    }
    window.addEventListener('submit', intercept, true);
    if (!notice || !title || !description || !cancel || !accept) return;
    if (!window.bootstrap?.Modal || !HTMLFormElement.prototype.requestSubmit) return;
    try {
        modal = new bootstrap.Modal(dialog);
    } catch {
        return; // The initial notice and disabled state provide recovery.
    }
    dialog.hidden = false;
    if (getComputedStyle(dialog).display !== 'none') {
        dialog.hidden = true;
        return;
    }
    dialog.addEventListener('shown.bs.modal', () => cancel.focus());
    dialog.addEventListener('hidden.bs.modal', restoreFocus);
    dialog.addEventListener('keydown', event => {
        if (event.key === 'Escape') event.stopPropagation();
    });
    accept.addEventListener('click', confirm);
    window.addEventListener('pageshow', event => {
        // A user can open the dialog before the initial page finishes loading.
        if (!event.persisted || !focusTrigger) return;
        // A hide listener can veto dismissal. Keep only the focus destination.
        selected = undefined;
        accept.disabled = true;
        modal.hide();
        if (dialog.classList.contains('show')) cancel.focus();
    });
    const images = imageForms();
    defaults = {title: title.textContent, cancel: cancel.textContent, accept: accept.textContent};
    notice.hidden = true;
    for (const button of buttons) {
        const form = button.form;
        if (forms.get(form) !== button || !button.disabled || !valid(form, button, images)) {
            unavailable(button);
            continue;
        }
        if (button.type === 'button') button.addEventListener('click', () => openDialog(form, button));
        button.disabled = false;
    }
}

let modal;
initialize();
