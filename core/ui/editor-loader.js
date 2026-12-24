// The ordinary textarea remains usable until the local module is ready.
const fields = document.querySelectorAll('textarea[data-rich-editor]:enabled:not([readonly])');
if (fields.length) {
    const module = import('./editor.js');
    for (const field of fields) {
        module.then(({ enhance }) => enhance(field)).catch(() => {
            const error = document.createElement('p');
            error.className = 'text-danger';
            error.role = 'alert';
            error.textContent = 'Could not load the editor. Your original HTML is shown below.';
            field.before(error);
        });
    }
}
