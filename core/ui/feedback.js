// Bootstrap closes non-fading alerts synchronously. Capture the focus target before removal.
function dismiss(alert, button) {
    const target = alert.closest('.modal.show, dialog[open], [role="dialog"]') || document.querySelector('main');
    const focused = document.activeElement === button;
    bootstrap.Alert.getOrCreateInstance(alert).close();
    if (focused && !alert.isConnected && target) {
        if (!target.hasAttribute('tabindex')) target.tabIndex = -1;
        target.focus();
    }
}

function schedule(alert) {
    if (document.hidden || alert.matches(':hover, :focus-within')) return;
    const controller = new AbortController();
    const options = {signal: controller.signal};
    const cancel = () => {
        clearTimeout(timer);
        controller.abort();
    };
    const timer = setTimeout(() => {
        cancel();
        if (!document.hidden && !alert.matches(':hover, :focus-within')) {
            bootstrap.Alert.getOrCreateInstance(alert).close();
        }
    }, 10000);
    alert.addEventListener('pointerenter', cancel, options);
    alert.addEventListener('focusin', cancel, options);
    alert.addEventListener('closed.bs.alert', cancel, options);
    document.addEventListener('visibilitychange', cancel, options);
}

if (window.bootstrap?.Alert) {
    for (const button of document.querySelectorAll('[data-starter-close-alert]')) {
        const alert = button.parentElement;
        // Bootstrap supplies the close icon. Keep the text alone if its stylesheet is missing.
        if (!getComputedStyle(alert).getPropertyValue('--bs-alert-bg')) continue;
        button.addEventListener('click', () => dismiss(alert, button));
        button.hidden = false;
        if (alert.hasAttribute('data-auto-dismiss')) schedule(alert);
    }
}
