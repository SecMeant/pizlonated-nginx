#!/usr/bin/env bash
#
# Build the Fil-C nginx package set:
#
#   nginx, nginx-core, nginx-filesystem
#   nginx-mimetypes
#
# Runs inside a Fedora container with:
#   /pkg    - this repository (read-only)
#   /opt/fil - Fil-C 0.687 /opt/fil tree (read-only)
#   /out    - output directory for RPMs
#
set -euo pipefail

SRC=${SRC:-/pkg}
OUT=${OUT:-/out}
RPMBUILD=${RPMBUILD:-rpmbuild}

top=$(mktemp -d)
trap 'rm -rf "$top"' EXIT
mkdir -p "$top"/{SOURCES,SPECS,RPMS,SRPMS,BUILD,BUILDROOT}

cp "$SRC/nginx.spec" "$top/SPECS/"

cp "$SRC/nginx-1.31.9.tar.gz" \
   "$SRC/nginx-1.31.9.tar.gz.asc" \
   "$SRC/arut.key" \
   "$SRC/pluknet.key" \
   "$SRC/sb.key" \
   "$SRC/thresh.key" \
   "$SRC"/[0-9][0-9][0-9][0-9]-*.patch \
   "$SRC/nginx.service" \
   "$SRC/nginx@.service" \
   "$SRC/nginx.conf" \
   "$SRC/nginx-upgrade" \
   "$SRC/nginx-ssl-pass-dialog" \
   "$SRC/nginx.logrotate" \
   "$SRC/nginx.sysusers" \
   "$SRC/nginx.tmpfiles" \
   "$SRC/nginx-logo.png" \
   "$SRC/README.dynamic" \
   "$SRC/instance.conf" \
   "$SRC/macros.nginxmods.in" \
   "$SRC/nginxmods.attr" \
   "$SRC"/filc/licenses/LICENSE.* \
   "$top/SOURCES/"

rpmbuild -ba "$top/SPECS/nginx.spec" \
    --define "_topdir $top" \
    --with filc

# nginx-mimetypes is a noarch data subpackage of Fedora's mailcap.  It
# contains no compiled code, so rebuild the Fedora source package unchanged
# rather than compiling it with Fil-C.
cd "$top"
dnf download --source mailcap
rpmbuild --rebuild "$top"/mailcap-*.src.rpm --define "_topdir $top"

mkdir -p "$OUT"
cp "$top"/RPMS/*/nginx-[0-9]*.rpm "$OUT"/
cp "$top"/RPMS/*/nginx-core-*.rpm "$OUT"/
cp "$top"/RPMS/*/nginx-filesystem-*.rpm "$OUT"/
cp "$top"/RPMS/*/nginx-mimetypes-*.rpm "$OUT"/
cp "$top"/SRPMS/nginx-*.src.rpm "$OUT"/

if [ -n "${HOSTUID:-}" ] && [ -n "${HOSTGID:-}" ]; then
    chown -R "$HOSTUID:$HOSTGID" "$OUT"
fi

echo
echo "Built RPMs:"
ls -lh "$OUT"/*.rpm
