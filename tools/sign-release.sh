#!/bin/bash
# Dayo OS release signing helper (Phase 16).
#
# Signs SHA256SUMS and release-manifest.json with the maintainer's
# GPG key (detached, armored). Refuses loudly — and creates NOTHING —
# when gpg or a secret key is unavailable. It never generates keys,
# never touches the network, and never emits a fake signature.
#
#   tools/sign-release.sh OUTDIR [--key-id ID]
#   tools/sign-release.sh verify OUTDIR
#
# The maintainer's private key must NEVER be committed to this
# repository. Generate it offline, keep it offline, and publish
# only the public key + .asc files alongside release artifacts.
set -euo pipefail

fail() {
    echo "sign-release: ERROR: $*" >&2
    exit 1
}


mode=sign
outdir=""
key_id=""
while [ $# -gt 0 ]; do
    case "$1" in
        verify) mode=verify; shift ;;
        --key-id) key_id=$2; shift 2 ;;
        -h|--help)
            sed -n '2,20p' "$0"
            exit 0 ;;
        -*)
            fail "unknown option: $1" ;;
        *)
            [ -z "$outdir" ] || fail "unexpected argument: $1"
            outdir=$1; shift ;;
    esac
done

[ -n "$outdir" ] || fail "usage: sign-release.sh OUTDIR [--key-id ID] | verify OUTDIR"
[ -d "$outdir" ] || fail "output directory not found: $outdir"
sums="$outdir/SHA256SUMS"
manifest="$outdir/release-manifest.json"
[ -f "$sums" ] || fail "$sums missing — build the ISO first (./build-iso.sh)"
[ -f "$manifest" ] || fail "$manifest missing — build the ISO first"
command -v gpg >/dev/null 2>&1 || fail "gpg not found. Install gnupg on the signing machine (never sign from a random environment)."

if [ "$mode" = verify ]; then
    [ -f "$sums.asc" ] || fail "$sums.asc missing — nothing to verify (unsigned build)"
    gpg --verify "$sums.asc" "$sums" || fail "signature verification FAILED for SHA256SUMS"
    echo "signature OK: SHA256SUMS"
    if [ -f "$manifest.asc" ]; then
        gpg --verify "$manifest.asc" "$manifest" \
            || fail "signature verification FAILED for release-manifest.json"
        echo "signature OK: release-manifest.json"
    fi
    ( cd "$outdir" && sha256sum -c SHA256SUMS )
    echo "checksums OK"
    exit 0
fi

# Signing mode: a secret key MUST exist; we never create one here.
if [ -n "$key_id" ]; then
    gpg --list-secret-keys "$key_id" >/dev/null 2>&1 \
        || fail "no secret key matching --key-id $key_id. Generate/select the maintainer release key offline; never commit it."
else
    gpg --list-secret-keys >/dev/null 2>&1 \
        || fail "no GPG secret key available. Create the maintainer release key offline (gpg --full-generate-key), keep the private key off this repo/host backups, and publish only the public key."
fi

args=(--batch --yes --pinentry-mode loopback --detach-sign --armor)
[ -n "$key_id" ] && args+=(--local-user "$key_id")

gpg "${args[@]}" -o "$sums.asc" "$sums" \
    || fail "signing SHA256SUMS failed (wrong passphrase? key expired?)"
gpg "${args[@]}" -o "$manifest.asc" "$manifest" \
    || fail "signing release-manifest.json failed"

echo "signed: $sums.asc"
echo "signed: $manifest.asc"
echo "next: verify with: tools/sign-release.sh verify $outdir"
echo "publish: the .asc files + your public key — never the private key."
