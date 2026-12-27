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
    panel.setAttribute('aria-hidden', 'true');
    opener.addEventListener('click', () => {
        if (!document.querySelector('.modal.show')) modal.show(opener);
    });
    panel.addEventListener('shown.bs.modal', () => {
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
}

if (window.bootstrap?.Modal) {
    document.querySelectorAll('[data-starter-dialog]').forEach(enhance);
}
