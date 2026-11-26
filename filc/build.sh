#!/usr/bin/env bash
#
# Build nginx 1.31.9 with the Fil-C compiler.
#
# This script is meant to run inside a Fedora 43 container with the Fil-C
# /opt/fil runtime mounted at /opt/fil and the package sources mounted at
# /pkg.  It is invoked by "make filc".
#
set -euo pipefail

SRC=${SRC:-/pkg}
OUT=${OUT:-/out}

if [ ! -x /opt/fil/bin/filcc ]; then
    echo "error: /opt/fil/bin/filcc not found; mount the Fil-C /opt/fil tree at /opt/fil" >&2
    exit 1
fi

export PATH=/opt/fil/bin:$PATH

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

tar -xzf "$SRC/nginx-1.31.9.tar.gz" -C "$work"
cd "$work/nginx-1.31.9"

# Keep the build close to the Fedora package by applying its downstream
# patches.  They do not touch anything that conflicts with Fil-C.
for patch in "$SRC"/[0-9][0-9][0-9][0-9]-*.patch; do
    echo "applying $(basename "$patch")"
    patch -p1 -s < "$patch"
done

# Append -filc to the version banner so "nginx -v"/"-V" tells this build
# apart from a regular nginx build.
sed -i 's|^#define NGINX_VER\( *\)"nginx/" NGINX_VERSION|#define NGINX_VER\1"nginx/" NGINX_VERSION "-filc"|' src/core/nginx.h

# Fil-C does not support the io_setup(2) syscall used by nginx file AIO,
# and PCRE2's JIT emits native code at runtime, so both are disabled.
# Optional modules that need libraries not shipped in the Fil-C /opt/fil
# distribution (GeoIP, gd, libxslt, Perl, gperftools) are not built.
./configure \
    --prefix=/opt/nginx-filc \
    --sbin-path=/opt/nginx-filc/sbin/nginx \
    --conf-path=/opt/nginx-filc/conf/nginx.conf \
    --pid-path=/run/nginx-filc.pid \
    --lock-path=/run/lock/nginx-filc.lock \
    --error-log-path=/var/log/nginx-filc/error.log \
    --http-log-path=/var/log/nginx-filc/access.log \
    --http-client-body-temp-path=/var/lib/nginx-filc/tmp/client_body \
    --http-proxy-temp-path=/var/lib/nginx-filc/tmp/proxy \
    --http-fastcgi-temp-path=/var/lib/nginx-filc/tmp/fastcgi \
    --http-uwsgi-temp-path=/var/lib/nginx-filc/tmp/uwsgi \
    --http-scgi-temp-path=/var/lib/nginx-filc/tmp/scgi \
    --user=nobody \
    --group=nobody \
    --with-cc=/opt/fil/bin/filcc \
    --with-cc-opt="-O2 -g" \
    --with-ld-opt="" \
    --with-compat \
    --with-threads \
    --with-http_ssl_module \
    --with-http_v2_module \
    --with-http_v3_module \
    --with-http_realip_module \
    --with-http_addition_module \
    --with-http_sub_module \
    --with-http_dav_module \
    --with-http_flv_module \
    --with-http_mp4_module \
    --with-http_gunzip_module \
    --with-http_gzip_static_module \
    --with-http_auth_request_module \
    --with-http_random_index_module \
    --with-http_secure_link_module \
    --with-http_degradation_module \
    --with-http_slice_module \
    --with-http_stub_status_module \
    --with-mail \
    --with-mail_ssl_module \
    --with-stream \
    --with-stream_realip_module \
    --with-stream_ssl_module \
    --with-stream_ssl_preread_module \
    --with-pcre

make -j"$(nproc)"

install -d "$OUT/sbin" "$OUT/conf"
install -m 0755 objs/nginx "$OUT/sbin/nginx"
install -m 0644 "$SRC/filc/nginx.conf" "$OUT/conf/nginx.conf"

echo
echo "Built Fil-C nginx:"
"$OUT/sbin/nginx" -V 2>&1 | head -3

if [ -n "${HOSTUID:-}" ] && [ -n "${HOSTGID:-}" ]; then
    chown -R "$HOSTUID:$HOSTGID" "$OUT"
fi
