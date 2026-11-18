#!/usr/bin/env bash
#
# Build the nginx-filc RPM.
#
# Runs inside a Fedora container with:
#   /pkg   - this repository (read-only)
#   /opt/fil - Fil-C 0.687 /opt/fil tree (read-only)
#   /out   - output directory for RPMs
#
set -euo pipefail

SRC=${SRC:-/pkg}
OUT=${OUT:-/out}

top=$(mktemp -d)
trap 'rm -rf "$top"' EXIT
mkdir -p "$top"/{SOURCES,SPECS,RPMS,SRPMS,BUILD,BUILDROOT}

cp "$SRC/nginx-filc.spec" "$top/SPECS/"

cp "$SRC/nginx-1.31.9.tar.gz" \
   "$SRC/nginx-1.31.9.tar.gz.asc" \
   "$SRC/arut.key" \
   "$SRC/pluknet.key" \
   "$SRC/sb.key" \
   "$SRC/thresh.key" \
   "$SRC"/000*.patch \
   "$top/SOURCES/"

cp "$SRC/filc/nginx-filc.service" \
   "$SRC/filc/nginx-filc.conf" \
   "$SRC/filc/nginx-filc.logrotate" \
   "$SRC/filc/nginx-filc.sysusers" \
   "$SRC/filc/nginx-filc.tmpfiles" \
   "$SRC/filc/licenses"/* \
   "$top/SOURCES/"

rpmbuild -ba "$top/SPECS/nginx-filc.spec" --define "_topdir $top"

mkdir -p "$OUT"
cp "$top"/RPMS/*/*.rpm "$OUT"/
cp "$top"/SRPMS/*.rpm "$OUT"/

if [ -n "${HOSTUID:-}" ] && [ -n "${HOSTGID:-}" ]; then
    chown -R "$HOSTUID:$HOSTGID" "$OUT"
fi

echo
echo "Built RPMs:"
ls -lh "$OUT"/*.rpm
