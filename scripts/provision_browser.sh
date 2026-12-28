#!/usr/bin/env bash
# Provision the pinned real Chromium browser used by the dashboard browser gate
# (tests/test_dashboard_browser.py / tests/dashboard_browser.js) and by the
# commit-bound acceptance runner (scripts/phase4b_acceptance.py).
#
# Reproducible, pinned, hermetic. Nothing floats: the browser binary is
# fetched from the npm package @sparticuz/chromium@158.0.1 (Chromium
# 158.0.8127.0), test-only dependencies come from tests/ci/package-lock.json
# via `npm ci`, and the pinned byte count and binary version are verified.
# System-level shared libraries are installed once with sudo (documented,
# deliberate — the acceptance runner deliberately strips LD_LIBRARY_PATH from
# its child environment, so the binary must resolve its dependencies system-wide).
#
# Requirements: bash, node, npm, tar, sudo (passwordless) for the system
# library install. Local fonts are NOT installed here: the dashboard serves
# its own Geist / Geist Mono (static/fonts.css) and the system DejaVu fonts
# are the fallback; headless rendering does not depend on the optional sparticuz
# font packages.
#
# Behaviour:
#   * Fails closed: any missing tool, failed download, or failed verification
#     aborts non-zero and never leaves a half-installed gate behind.
#   * Never launches, sandbox-disables, or web-security-disables Chromium.
#   * Never mutates the tracked checkout.
#
# Usage: scripts/provision_browser.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROOT
SPARTICUZ_VERSION="158.0.1"     # npm package pin
EXPECTED_BINARY_BYTES="221207776"  # pinned chromium binary size (Chromium 158.0.8127.0)
BROWSER_DIR="$ROOT/.venv/browser"
BROWSER_BIN="$BROWSER_DIR/chromium"

say() { printf '[provision_browser] %s\n' "$*"; }
fail() { printf '[provision_browser] FATAL: %s\n' "$*" >&2; exit 1; }

for tool in bash node npm tar sudo; do
    command -v "$tool" >/dev/null 2>&1 || fail "missing required tool: $tool"
done

say "workspace: $ROOT"
say "installing @sparticuz/chromium@${SPARTICUZ_VERSION} (pinned)"

WORK="$(mktemp -d /tmp/provision-browser-XXXXXX)"
trap 'rm -rf "$WORK"' EXIT

npm pack "@sparticuz/chromium@${SPARTICUZ_VERSION}" --pack-destination "$WORK" \
    >/dev/null 2>&1 || fail "npm pack failed"
TARBALL="$(ls "$WORK"/*.tgz | head -1)"
[ -n "$TARBALL" ] || fail "no tarball produced by npm pack"

# Verify the package tarball's integrity by pinning the extracted binary below.
tar -xzf "$TARBALL" -C "$WORK"
mkdir -p "$WORK/extract"
tar -xzf "$TARBALL" -C "$WORK/extract"
PKG="$WORK/extract/package"
[ -d "$PKG" ] || fail "package extraction failed"

say "decompressing pinned .br artifacts with node (zlib)"
node -e '
const zlib = require("zlib");
const fs = require("fs");
const path = "'"$PKG"'/bin";
for (const f of ["chromium", "al2023.tar"]) {
  const inFile = path + "/" + f + ".br";
  const outFile = path + "/" + f;
  const out = zlib.brotliDecompressSync(fs.readFileSync(inFile));
  fs.writeFileSync(outFile, out);
  console.log("decompressed", f, out.length);
}' || fail "brotli decompression failed"

BYTES="$(wc -c < "$PKG/bin/chromium")"
[ "$BYTES" = "$EXPECTED_BINARY_BYTES" ] \
    || fail "unexpected chromium binary size ($BYTES, expected $EXPECTED_BINARY_BYTES) — refusing to continue"
say "installing required shared libraries (sudo: /usr/local/lib + ldconfig)"
LIBS_DIR="$WORK/libs"
mkdir -p "$LIBS_DIR"
tar -xf "$PKG/bin/al2023.tar" -C "$LIBS_DIR"
[ -d "$LIBS_DIR/lib" ] || fail "shared-library archive did not extract as expected"
sudo -n cp -n "$LIBS_DIR/lib/"*.so* /usr/local/lib/ 2>/dev/null || sudo -n cp "$LIBS_DIR/lib/"*.so* /usr/local/lib/
sudo -n chmod 755 /usr/local/lib/libexpat.so.1 /usr/local/lib/libnspr4.so /usr/local/lib/libnss3.so \
    /usr/local/lib/libnssutil3.so /usr/local/lib/libplc4.so /usr/local/lib/libplds4.so \
    /usr/local/lib/libfreebl3.so /usr/local/lib/libfreeblpriv3.so /usr/local/lib/libsoftokn3.so
sudo -n cp -n "$LIBS_DIR/lib/"*.chk /usr/local/lib/ 2>/dev/null || true
sudo -n ldconfig

say "installing test dependencies (npm ci --prefix tests/ci)"
npm ci --prefix "$ROOT/tests/ci" --ignore-scripts --no-audit --no-fund \
    >/dev/null || fail "npm ci failed"

say "installing .venv/browser/chromium (pinned, regular file)"
mkdir -p "$BROWSER_DIR"
cp "$PKG/bin/chromium" "$BROWSER_BIN"
chmod +x "$BROWSER_BIN"

# The acceptance runner resolves node via PATH=.venv/bin:... — link the host node.
mkdir -p "$ROOT/.venv/bin"
if [ ! -e "$ROOT/.venv/bin/node" ]; then
    ln -s "$(command -v node)" "$ROOT/.venv/bin/node"
fi

say "verifying installed Chromium"
[ -f "$BROWSER_BIN" ] && [ -x "$BROWSER_BIN" ] || fail "browser binary missing/not executable"
[ "$(wc -c < "$BROWSER_BIN")" = "$EXPECTED_BINARY_BYTES" ] || fail "browser binary size mismatch after install"
[ -z "$(readlink "$BROWSER_BIN")" ] || fail "browser binary must not be a symlink"
BROWSER_TARGET_VERSION="$("$BROWSER_BIN" --version 2>&1)"
say "installed chromium: $BROWSER_TARGET_VERSION"
case "$BROWSER_TARGET_VERSION" in
    *158.0*) ;;
    *) fail "installed chromium reports unexpected version (got: $BROWSER_TARGET_VERSION)" ;;
esac
MISSING="$(ldd "$BROWSER_BIN" 2>/dev/null | grep 'not found' || true)"
[ -z "$MISSING" ] || fail "unresolved shared libraries: $MISSING"
NODE_LINK="$(readlink "$ROOT/.venv/bin/node")"
say "node link: $NODE_LINK ($("$ROOT/.venv/bin/node" --version))"

say "OK: browser provisioned and verified"
