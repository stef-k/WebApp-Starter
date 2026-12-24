// Maintainers only. Ship the vendor module with its exact dependency notices.
import { build } from "esbuild";
import { readFileSync, readdirSync, writeFileSync } from "node:fs";

const ui = "../../core/ui/";
const result = await build({
    stdin: {
        resolveDir: process.cwd(),
        contents: `
          export { Editor, Node } from "@tiptap/core";
          export { Slice } from "@tiptap/pm/model";
          export { StarterKit } from "@tiptap/starter-kit";
          export { TableKit } from "@tiptap/extension-table";
          export { TextAlign } from "@tiptap/extension-text-align";
        `,
    },
    format: "esm",
    bundle: true,
    minify: true,
    supported: { "template-literal": false }, // Escape literal hard breaks in the distributable.
    metafile: true,
    outfile: ui + "tiptap.min.js",
});

const packages = new Set();
for (const path of Object.keys(result.metafile.inputs)) {
    const name = path.match(/^node_modules\/((?:@[^/]+\/)?[^/]+)/);
    if (name) packages.add(name[1]);
}
const notices = new Map();
for (const name of [...packages].sort()) {
    const folder = "node_modules/" + name + "/";
    const { version } = JSON.parse(readFileSync(folder + "package.json"));
    const license = readdirSync(folder).find(file => /^LICENSE(\.md)?$/i.test(file));
    const text = readFileSync(folder + license, "utf8").replaceAll("\r\n", "\n").trim();
    if (!notices.has(text)) notices.set(text, []);
    notices.get(text).push(name + " " + version);
}
const sections = Array.from(notices, ([text, names]) => names.join("\n") + "\n\n" + text);
writeFileSync(ui + "tiptap-LICENSES.txt", sections.join("\n\n") + "\n");
