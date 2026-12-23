(() => {
    const key = 'theme:' + document.documentElement.dataset.app;
    const dark = window.matchMedia('(prefers-color-scheme: dark)');
    let preference = 'auto';
    try {
        const saved = localStorage.getItem(key);
        if (saved === 'dark' || saved === 'light') preference = saved;
    } catch {
        // Storage can be disabled. The selector still works for this page.
    }

    function apply() {
        const system = dark.matches ? 'dark' : 'light';
        document.documentElement.dataset.bsTheme = preference === 'auto' ? system : preference;
    }
    apply();
    dark.addEventListener('change', apply);
    document.addEventListener('DOMContentLoaded', () => {
        const picker = document.getElementById('theme');
        if (!picker) return;
        picker.value = preference;
        picker.addEventListener('change', () => {
            preference = picker.value;
            apply();
            try {
                localStorage.setItem(key, preference);
            } catch {
                // Keep the current selection even if it cannot be saved.
            }
        });
    });
})();
