import { Node } from './tiptap.min.js';

function localURL(path) {
    if (typeof path !== 'string' || !/^\/(?!\/)/.test(path) || /[\\\s\x00-\x1f\x7f]/.test(path)) return null;
    return new URL(path, location.origin).href;
}

// Only the app and its upload response supply preview URLs. The node's HTML
// serializer never sees them, even when copying or undoing an edit.
export function localImage(images) {
    return Node.create({
        name: 'localImage', inline: true, group: 'inline', atom: true,
        addAttributes: () => ({
            'data-upload-id': {}, alt: {}, width: {}, 'data-align': {},
        }),
        parseHTML: () => [{ tag: 'img[data-upload-id]' }],
        renderHTML: ({ HTMLAttributes }) => ['img', HTMLAttributes],
        addNodeView: () => options => preview(options, images),
    });
}

function preview({ node, editor, getPos }, images) {
    const id = node.attrs['data-upload-id'];
    const url = localURL(images?.previews[id]);
    const dom = document.createElement(url ? 'img' : 'span');
    // Keep the loaded preview when only the size, alignment or alt text changes.
    function update(next) {
        if (next.attrs['data-upload-id'] !== id) return false;
        const attrs = next.attrs;
        if (url) {
            dom.alt = attrs.alt || '';
            if (attrs.width) dom.width = Number(attrs.width);
            else dom.removeAttribute('width');
            dom.dataset.align = attrs['data-align'] || 'left';
        } else {
            dom.className = 'rich-placeholder';
            dom.textContent = '[' + (attrs.alt || 'Local image') + ']';
        }
        return true;
    }
    update(node);
    if (url) {
        dom.onerror = () => { dom.alt = 'Image unavailable. Remove it or reload to check access.'; };
        dom.src = url;
    }
    if (images) dom.onclick = () => editor.commands.setNodeSelection(getPos());
    return { dom, update };
}

function imageControls(editor) {
    const panel = document.createElement('div');
    panel.className = 'rich-image-controls p-2 border-bottom';
    panel.innerHTML = `
        <label>Alternative text<input class="form-control form-control-sm"></label>
        <label>Image width<input type="range" min="1" max="4096" class="form-range"></label>
        <label>Image alignment<select class="form-select form-select-sm">
          <option value="left">Left</option><option value="center">Center</option><option value="right">Right</option>
        </select></label>
        <button type="button" class="btn btn-sm btn-outline-danger">Remove image</button>`;
    const [alt, width, align] = panel.querySelectorAll('input,select');
    panel.hidden = true;
    editor.on('transaction', () => {
        const { node, from } = editor.state.selection;
        panel.hidden = node?.type.name !== 'localImage';
        if (panel.hidden) return;
        alt.value = node.attrs.alt || '';
        // Use the entire slider for the visible column. A wider stored width
        // remains unchanged until the user actually moves the slider.
        const image = editor.view.nodeDOM(from);
        width.max = Math.min(4096, image.parentElement.clientWidth || editor.view.dom.clientWidth);
        width.value = node.attrs.width || image.clientWidth || 320;
        width.setAttribute('aria-valuetext', width.value + ' pixels');
        align.value = node.attrs['data-align'] || 'left';
    });
    const set = attrs => editor.chain().updateAttributes('localImage', attrs)
        .setNodeSelection(editor.state.selection.from).run();
    alt.oninput = () => set({ alt: alt.value });
    width.oninput = () => set({ width: width.value });
    align.onchange = () => set({ 'data-align': align.value });
    panel.querySelector('button').onclick = () => editor.chain().focus().deleteSelection().run();
    return panel;
}

async function upload(file, config) {
    const body = new FormData();
    body.append('file', file);
    body.append('draft', config.draft);
    const response = await fetch(config.url, {
        method: 'POST', body, redirect: 'error', headers: { 'X-CSRF-Token': config.csrf },
    });
    const result = await response.json();
    if (!response.ok) return { error: result.error || 'Upload rejected.' };
    if (!/^[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}$/.test(result.id) || !localURL(result.url)) {
        return { error: 'Invalid image response.' };
    }
    return result;
}

function queueImage(file, config, editor, jobs, pos, sync) {
    const row = document.createElement('div');
    row.className = 'p-2';
    row.innerHTML = `<span role="status"></span>
        <button type="button" class="btn btn-sm btn-outline-secondary">Retry</button>
        <button type="button" class="btn btn-sm btn-outline-danger">Remove</button>`;
    const [retry, remove] = row.querySelectorAll('button');
    const status = row.querySelector('span');
    jobs.append(row);
    // Keep a moving insertion point across edits instead of replacing the
    // user's current selection when the upload finishes.
    const move = ({ transaction }) => { pos = transaction.mapping.map(pos); };
    editor.on('transaction', move);
    function finish() {
        editor.off('transaction', move);
        row.remove();
        sync();
    }
    async function send() {
        retry.hidden = true;
        status.textContent = 'Uploading ' + file.name + '…';
        sync();
        try {
            const { id, url, error } = await upload(file, config);
            if (!row.isConnected) return;
            if (error) {
                status.textContent = error;
            } else {
                config.previews[id] = url;
                const attrs = { 'data-upload-id': id, alt: '', 'data-align': 'left' };
                const node = editor.schema.nodes.localImage.create(attrs);
                editor.view.dispatch(editor.state.tr.insert(pos, node));
                finish();
                return;
            }
        } catch {
            status.textContent = 'Image upload failed. Check your connection or sign in again.';
        }
        retry.hidden = false;
    }
    remove.onclick = finish;
    retry.onclick = send;
    send();
}

export function imageIntegration(field) {
    const { imageUpload, imageDraft, imagePreviews } = field.dataset;
    const url = localURL(imageUpload);
    const csrf = field.form?.elements.namedItem('_csrf')?.value;
    if (!document.documentElement.hasAttribute('data-uploads-enabled') || !url || !imageDraft || !csrf) return null;
    const config = { url, csrf, draft: imageDraft, previews: JSON.parse(imagePreviews || '{}') };
    const jobs = document.createElement('div');
    function install(editor, bar, sync) {
        const input = document.createElement('input');
        input.type = 'file';
        input.hidden = true;
        input.multiple = true;
        input.accept = 'image/jpeg,image/png,image/webp';
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-sm btn-outline-secondary';
        button.textContent = 'Insert image';
        button.onclick = () => input.click();
        bar.append(button, input);
        bar.after(jobs, imageControls(editor));
        config.add = (files, pos = editor.state.selection.to) => {
            for (const file of files) queueImage(file, config, editor, jobs, pos, sync);
        };
        input.onchange = () => {
            config.add(input.files);
            input.value = '';
        };
        // Bootstrap forms may skip native validation with novalidate or formnovalidate.
        field.form.addEventListener('submit', event => {
            if (jobs.childElementCount) {
                event.preventDefault();
                sync();
                editor.commands.focus();
            }
        }, true);
        field.form.addEventListener('reset', () => {
            for (const remove of jobs.querySelectorAll('button:last-child')) remove.click();
        });
    }
    return {
        previews: config.previews, install,
        pending: () => jobs.childElementCount > 0,
        paste: files => config.add(files),
        drop(view, event) {
            const coords = { left: event.clientX, top: event.clientY };
            config.add(event.dataTransfer.files, view.posAtCoords(coords)?.pos);
        },
    };
}
