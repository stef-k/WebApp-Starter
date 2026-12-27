// Keep the same inline fields and ordinary POST form when enhancement is unavailable.
function enhance(opener) {
    const panel = document.getElementById(opener.getAttribute('aria-controls'));
    panel.classList.add('modal');
    if (!getComputedStyle(panel).getPropertyValue('--bs-modal-width')) {
        panel.classList.remove('modal');
        return;
    }
    const modal = new bootstrap.Modal(panel);
    const cancel = panel.querySelector('.modal-footer [data-bs-dismiss]');
    const error = panel.querySelector('[data-starter-dialog-error]');
    panel.setAttribute('aria-hidden', 'true');
    function open() {
        if (!document.querySelector('.modal.show')) modal.show(opener);
    }
    opener.addEventListener('click', open);
    panel.addEventListener('shown.bs.modal', () => {
        if (error) return error.focus();
        const fields = panel.querySelectorAll(
            '.modal-body :is(input:not([type=button], [type=reset]), select, textarea):enabled:not([readonly]), .modal-body [contenteditable="true"]'
        );
        const first = Array.from(fields).find(field =>
            field.getClientRects().length && getComputedStyle(field).visibility === 'visible'
        );
        (first || cancel).focus();
    });
    panel.addEventListener('hidden.bs.modal', () => opener.focus());
    cancel.hidden = false;
    opener.hidden = false;
    if (error && error === document.querySelector('[data-starter-dialog-error]')) open();
}

if (window.bootstrap?.Modal) {
    document.querySelectorAll('[data-starter-dialog]').forEach(enhance);
}
