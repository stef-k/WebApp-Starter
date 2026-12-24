# Maintaining WebApp-Starter

[Feature criteria](feature-admission.md) · [Past decisions](admission-v0.2.1.md)

## Alternative for starter contributors

To keep the starter history, Git accepts the destination as its last argument.
Run this from the parent directory with access to the repository.

```sh
git clone https://github.com/stef-k/WebApp-Starter.git office-orders
cd office-orders
git remote rename origin upstream
```

The rename keeps the starter as `upstream`. Add your own repository as
`origin` before pushing. Review the inherited release workflow first.

## Framework checks in the original starter only

From the project directory, use the Python interpreter in the build
environment. On Windows substitute `.\.venv\Scripts\python.exe` for
`.venv/bin/python`.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python tests/smoke_package.py
.venv/bin/python tests/smoke_services.py
```

The smoke checks extract the program, run it from another directory,
change settings across restarts and exercise authentication and backups.

The upstream workflow, `scripts/prepare_release.py` without `--app` and
`tests/test_prepare_release.py` expect both original IDs and all three
platforms. The upstream smoke checks also expect the original archive
names. Keep these checks in the starter. A local build needs no workflow.

## Maintainer release process

In the original starter, the Cross-platform quality workflow runs all source tests, native builds, the baseline/optional-service/inventory/named-account HTTP smoke checks, and the two-version upgrade exercise on Windows and Linux. A manual run on `main` with the optional `release_tag` input empty only qualifies; it does not publish. A maintainer can explicitly run it with an unused version tag to publish only after all three native jobs pass. The release step validates main and the six qualified archives, creates a new immutable tag at the tested commit, and publishes versioned assets plus SHA256SUMS. Existing tags are not overwritten. Tags starting with `v0.` are preview/prerelease releases. The workflow never changes repository visibility.

## Update Bootstrap

The [official distribution](https://getbootstrap.com/docs/5.3/getting-started/download/)
is pinned to **5.3.9**. The CSS and JavaScript bundle (including Popper) are
unmodified compiled files from the
[registry archive](https://registry.npmjs.org/bootstrap/-/bootstrap-5.3.9.tgz).
No package manager, CDN or network connection is needed to run the app.

1. Choose a stable Bootstrap 5 release. Download the matching registry
   archive and inspect the license and upstream release notes.
2. Copy `package/dist/css/bootstrap.min.css`, `package/dist/js/bootstrap.bundle.min.js`
   and `package/LICENSE` into `core/ui/` by basename. Verify the SHA-384
   digests against the official download page's integrity strings using
   `openssl dgst -sha384 -binary FILE | openssl base64 -A` for each asset.
3. Refresh the version, archive link and SHA-256 values below. Run the
   tests, build both apps and run the packaged smoke checks. Verify
   anonymous login, navigation, keyboard focus and both color modes
   offline in a real browser, including a narrow screen.

```text
bc0cd18d94c028f1c0b62ec9fdaddcb9921c1e07c29cf52dc7df8cca9daf2488  core/ui/LICENSE
4ad2ad30a7df1fa0a615c4cfeb1aeffbe92019a8dff0262c99464acbd56dca5c  core/ui/bootstrap.bundle.min.js
9caac977a0af0c2229abd397eee3345899c4020da2a1a0b711c1cc543fe3719d  core/ui/bootstrap.min.css
```

## Refresh the editor distribution

Only starter maintainers need Node.js and npm for this step. The starter
repository contains `scripts/editor/` with pinned Tiptap 3.35.3, esbuild
0.28.2 and a lockfile. A generated app receives the ready-to-use files
under `core/ui/`. Keep `tiptap-LICENSES.txt` beside `tiptap.min.js` when
redistributing. It contains the notices for Tiptap, ProseMirror and other
bundled libraries.

The base page loads a roughly 0.6 KB detector. The first marked field loads
another 464 KB of uncompressed JavaScript shared by all fields on the page.
The scripts and notices add about 148 KB compressed.

From a starter checkout, update the exact Tiptap versions together and
refresh the lockfile with `npm install --ignore-scripts` when changing pins.
To reproduce the checked-in assets with the current lockfile, run these commands.

```sh
cd scripts/editor
npm ci --ignore-scripts
node build.mjs
```

Review the generated module and notices. Build both native apps, run the
packaged smoke checks and repeat the [editor preview](../docs/richtext.md) offline in light and
dark themes at phone and desktop widths. Check pasted formatting, table
edits, keyboard focus, validation and reopening with image placeholders.

## HTTPS verification environment

The packaged inventory app ran in a Debian 12.15 QEMU guest with NGINX
1.22.1-9+deb12u12. Chrome 159.0.8154.112 on the Linux Mint 22.3 host
used an isolated NSS trust store with the test CA. A browser hostname
mapping sent the HTTPS connection to host `127.0.0.1:26482`, forwarded to
guest `10.0.2.15:443`. This exercised a virtual LAN between separate OS
instances. Physical office routing and firewall rules still need local checks.

TLS 1.3 succeeded with certificate validation enabled. All four login assets,
named login, protected list, CSRF edit/save, logout, login after a subsequent
protected GET, relative redirects and cookie attributes passed. The equivalent
forward to the guest interface on port 5003 returned no HTTP response and
`ss` confirmed the loopback binding.
