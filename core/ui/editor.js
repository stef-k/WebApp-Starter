import { Editor, Slice, StarterKit, TableKit, TextAlign } from './tiptap.min.js';
import { imageIntegration, localImage } from './editor-images.js';

function localOrWeb(url) {
    if (!url || /[\\\s\x00-\x1f\x7f]/.test(url)) return false;
    return /^\/(?!\/)/.test(url) || (/^https?:\/\//i.test(url) && URL.canParse(url));
}

function fragment(html) {
    // Template contents are inert, including images and style resources.
    const template = document.createElement('template');
    template.innerHTML = html;
    template.content.querySelectorAll('script,style,link,iframe,object,embed,svg,math,video,audio,source,template').forEach(el => el.remove());
    return template;
}

function prepare(html, paste = false) {
    const template = fragment(html);
    const root = template.content;
    for (const img of root.querySelectorAll('img')) {
        if (paste || !img.dataset.uploadId || img.hasAttribute('src') || img.hasAttribute('srcset')) {
            img.replaceWith(img.alt || '');
        }
    }
    for (const block of root.querySelectorAll('p,h1,h2,h3,h4,h5,h6')) {
        block.style.textAlign = block.dataset.align || block.style.textAlign || block.getAttribute('align');
    }
    return template.innerHTML;
}

function serialize(editor) {
    if (editor.isEmpty) return '';
    const template = fragment(editor.getHTML());
    const root = template.content;
    root.querySelectorAll('colgroup').forEach(el => el.remove());
    for (const el of root.querySelectorAll('table,td,th,a,ol,[style]')) {
        const align = el.style.textAlign;
        for (const name of el.getAttributeNames()) {
            if (name !== 'href' && name !== 'start') el.removeAttribute(name);
        }
        if (align) el.dataset.align = align;
    }
    return template.innerHTML;
}

function references(root) {
    return Array.from(root.querySelectorAll('img[data-upload-id]'),
        img => img.dataset.uploadId).join(',');
}

// Keep oversized edits available for correction. The server validates every submission.
function validationError(html, original) {
    if (new TextEncoder().encode(html).length > 256 * 1024) return 'Use at most 256 KiB of UTF-8 rich text.';
    const root = fragment(html).content;
    const elements = root.querySelectorAll('*');
    if (elements.length > 5000) return 'Reduce formatting to 5,000 elements.';
    for (const element of elements) {
        let depth = 1;
        for (let parent = element.parentElement; parent; parent = parent.parentElement) {
            if (++depth > 32) return 'Reduce formatting to 32 nesting levels.';
        }
    }
    if (original !== null && references(root) !== original) return 'Keep existing images while uploads are disabled. Use Undo to restore them.';
    return '';
}

function editLink(editor) {
    const href = prompt('Enter an HTTP, HTTPS or /local link. Leave blank to remove.', editor.getAttributes('link').href || '');
    if (href === null) return;
    const command = editor.chain().focus().extendMarkRange('link');
    if (!href) command.unsetLink().run();
    else if (localOrWeb(href)) command.setLink({ href }).run();
    else alert('Use an HTTP, HTTPS or /local link.');
}

function toolbar(editor) {
    const bar = document.createElement('div');
    bar.className = 'd-flex flex-wrap gap-1 p-2 border-bottom bg-body-tertiary';
    bar.role = 'group';
    bar.ariaLabel = 'Text formatting';
    const blocks = document.createElement('select');
    blocks.className = 'form-select form-select-sm w-auto m-0';
    blocks.ariaLabel = 'Paragraph style';
    blocks.add(new Option('Paragraph', '0'));
    for (let n = 1; n <= 6; n++) blocks.add(new Option('Heading ' + n, n));
    blocks.onchange = () => {
        const level = Number(blocks.value);
        const chain = editor.chain().focus();
        if (level) chain.setHeading({ level }).run();
        else chain.setParagraph().run();
    };
    bar.append(blocks);
    const actions = [
        ['Bold', 'B', 'toggleBold', 'bold'], ['Italic', 'I', 'toggleItalic', 'italic'],
        ['Underline', 'U', 'toggleUnderline', 'underline'], ['Strikethrough', 'S', 'toggleStrike', 'strike'],
        ['Bullet list', '• List', 'toggleBulletList', 'bulletList'],
        ['Numbered list', '1. List', 'toggleOrderedList', 'orderedList'],
        ['Blockquote', 'Quote', 'toggleBlockquote', 'blockquote'], ['Link', 'Link', () => editLink(editor), 'link'],
        ...['left', 'center', 'right', 'justify'].map(side =>
            ['Align ' + side, side, () => editor.chain().focus().setTextAlign(side).run(), { textAlign: side }]),
        ['Insert table', 'Table', () => editor.chain().focus().insertTable({ rows: 3, cols: 2 }).run()],
        ['Add row', '+ Row', 'addRowAfter'], ['Remove row', '− Row', 'deleteRow'],
        ['Add column', '+ Col', 'addColumnAfter'], ['Remove column', '− Col', 'deleteColumn'],
        ['Undo', '↶', 'undo'], ['Redo', '↷', 'redo'],
        ['Clear formatting', 'Clear', () => editor.chain().focus().unsetAllMarks().clearNodes().run()],
    ];
    const buttons = actions.map(([label, text, action]) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-sm btn-outline-secondary';
        button.textContent = text;
        button.ariaLabel = button.title = label;
        button.onmousedown = event => event.preventDefault();
        button.onclick = typeof action === 'function' ? action : () => editor.chain().focus()[action]().run();
        bar.append(button);
        return button;
    });
    function update() {
        blocks.value = String(editor.getAttributes('heading').level || 0);
        actions.forEach(([, , , mark], i) => {
            if (mark) buttons[i].ariaPressed = String(editor.isActive(mark));
        });
    }
    editor.on('transaction', update);
    update();
    return bar;
}

function editorOptions(field, element, images) {
    return {
        element, content: prepare(field.value), injectCSS: false,
        parseOptions: { preserveWhitespace: 'full' },
        extensions: [
            StarterKit.configure({
                code: false, codeBlock: false, horizontalRule: false, trailingNode: false,
                link: { openOnClick: false, autolink: false, linkOnPaste: false, isAllowedUri: localOrWeb },
            }),
            TextAlign.configure({ types: ['heading', 'paragraph'] }), TableKit, localImage(images),
        ],
        editorProps: {
            attributes: {
                role: 'textbox', 'aria-multiline': 'true', 'aria-required': String(field.required),
                'aria-label': field.getAttribute('aria-label') || field.labels[0]?.textContent.trim() || field.name,
            },
            transformPastedHTML: html => prepare(html, true),
            // Keep the first block's formatting instead of merging it into the cursor paragraph.
            transformPasted(slice) {
                const first = slice.content.firstChild;
                if (first?.attrs.textAlign || first?.type.name === 'heading') {
                    return new Slice(slice.content, 0, 0);
                }
                return slice;
            },
            handleDOMEvents: {
                paste: (_, event) => {
                    const data = event.clipboardData;
                    if (!data.files.length) return false;
                    images?.paste(data.files);
                    // An image-only HTML wrapper becomes empty on paste. Letting it
                    // replace the selection would lose edits even if the upload fails.
                    const html = data.getData('text/html');
                    // Check before prepare() replaces an image with its alt text.
                    const text = html ? fragment(html).content.textContent : data.getData('text/plain');
                    if (text.trim()) return false;
                    event.preventDefault();
                    return true;
                },
                drop: (view, event) => {
                    if (!event.dataTransfer.files.length) return false;
                    images?.drop(view, event);
                    event.preventDefault();
                    return true;
                },
            },
        },
    };
}

export function enhance(field) {
    const images = imageIntegration(field);
    const original = images ? null : references(fragment(field.value).content);
    const container = document.createElement('div');
    container.className = 'rich-editor border rounded bg-body';
    const surface = document.createElement('div');
    surface.className = 'richtext';
    const editor = new Editor(editorOptions(field, surface, images));
    const error = document.createElement('div');
    error.role = 'alert';
    error.className = 'text-danger';
    const bar = toolbar(editor);
    container.append(bar, surface, error);
    images?.install(editor, bar, sync);
    function sync() {
        const html = serialize(editor);
        const message = images?.pending() ? 'Finish or remove pending images before saving.' : validationError(html, original);
        field.value = html;
        field.setCustomValidity(message);
        error.textContent = message;
    }
    editor.on('update', sync);
    field.addEventListener('invalid', event => {
        event.preventDefault();
        error.textContent = field.validationMessage;
        editor.commands.focus();
    });
    field.addEventListener('focus', () => editor.commands.focus());
    // A click can run microtasks before the browser restores the textarea.
    field.form?.addEventListener('reset', event => setTimeout(() => {
        if (event.defaultPrevented) return;
        editor.commands.setContent(prepare(field.value), { parseOptions: { preserveWhitespace: 'full' } });
        sync();
    }));
    field.after(container);
    field.classList.add('visually-hidden');
    field.tabIndex = -1;
    field.setAttribute('aria-hidden', 'true');
}
