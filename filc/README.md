# Building nginx with Fil-C

This directory contains a reproducible build of nginx 1.31.9 using
[Fil-C](https://fil-c.org), a memory-safe C/C++ compiler. The result is the
same nginx source and Fedora downstream patches as the RPM, compiled with
`filcc` and linked against Fil-C's memory-safe libc and libraries.

The build uses the `/opt/fil` distribution of Fil-C 0.687, which already
includes memory-safe builds of OpenSSL, PCRE2, zlib, and libxml2. nginx is
linked against those Fil-C libraries, not the system ones.

## Build

From the repository root:

```sh
make filc
```

The target downloads `optfil-0.687-linux-x86_64.tar.xz` once, extracts the
`/opt/fil` tree into `build/filc-cache/`, and runs the build in a
`fedora:43` container. Output is written to `build/filc/`:

```
build/filc/sbin/nginx
build/filc/conf/nginx.conf
```

The cache and build output are ignored by git.

Requirements: Linux x86_64, Docker, ~2 GB free disk space, network access
for the first build.

## RPM packages

`make filc-rpm` builds a Fil-C version of the standard Fedora nginx package
set with the same `nginx.spec`, using `rpmbuild --with filc`. The Fil-C build
mode:

- applies the Fedora downstream patches and verifies the upstream tarball
  signature, like the regular package;
- bundles `ld-fil1-x86_64.so`, the Fil-C runtime, and the Fil-C versions of
  libc, OpenSSL, PCRE2, zlib and libxcrypt in `/usr/lib64/nginx-filc`;
- rewrites the binary's ELF interpreter and runpath with `patchelf` so it
  loads those libraries instead of `/opt/fil`;
- keeps the normal `nginx`, `nginx-core`, `nginx-filesystem` names, paths,
  user and service, so the packages replace Fedora's nginx;
- omits the dynamic module subpackages, whose libraries are not available in
  `/opt/fil`;
- disables automatic dependency generation for `nginx-core`, since the
  bundled libraries must not become dependencies on the system versions.

`nginx-mimetypes` is a noarch data subpackage of Fedora's `mailcap` source
package. It contains no compiled code, so `filc/build-rpm.sh` rebuilds the
Fedora 43 source package unchanged.

Output is written to `filc-rpm/`:

```
nginx-1.31.9-1.fc43.x86_64.rpm
nginx-core-1.31.9-1.fc43.x86_64.rpm
nginx-filesystem-1.31.9-1.fc43.noarch.rpm
nginx-mimetypes-2.1.54-9.fc43.noarch.rpm
```

```sh
make filc-rpm
sudo dnf install ./filc-rpm/nginx-*.rpm
```

The installed packages do not need `/opt/fil`; the build machine is the only
place that needs the Fil-C toolchain. This was verified in a clean
`fedora:43` container with no `/opt/fil`: `nginx -V` reports the Fil-C build,
`nginx -t` succeeds, and the server returns HTTP 200.

## Build configuration

The build mirrors the Fedora package's configure options as closely as the
Fil-C environment allows:

- HTTP/1.1, HTTP/2, HTTP/3, TLS, stream, mail, realip, addition, sub, DAV,
  FLV, MP4, gunzip, gzip-static, auth-request, random-index, secure-link,
  degradation, slice, stub-status
- system PCRE2, OpenSSL, and zlib from `/opt/fil`
- `--with-threads`, `--with-compat`

The following are intentionally disabled:

| Option | Reason |
| --- | --- |
| `--with-file-aio` | Fil-C does not implement the `io_setup(2)` syscall |
| `--with-pcre-jit` | PCRE2 JIT emits native code at runtime |
| GeoIP, image filter, XSLT, Perl, gperftools | Required libraries are not part of `/opt/fil` |

## Run

On a machine with Fil-C's `/opt/fil` installed (for example via
`sudo ./setup.sh` from the Fil-C release), create the runtime directories
and start nginx:

```sh
sudo mkdir -p /var/log/nginx-filc /var/lib/nginx-filc/tmp
sudo build/filc/sbin/nginx -p build/filc -c conf/nginx.conf
curl http://127.0.0.1:8080/
sudo build/filc/sbin/nginx -p build/filc -c conf/nginx.conf -s quit
```

Or run it in a container with the Fil-C tree mounted:

```sh
docker run --rm --network host \
    -v /opt/fil:/opt/fil:ro \
    -v "$PWD/build/filc:/opt/nginx-filc:ro" \
    fedora:43 \
    /opt/nginx-filc/sbin/nginx -p /opt/nginx-filc -c conf/nginx.conf \
        -g 'daemon off;'
```

The default config returns a test response on port 8080. Edit
`build/filc/conf/nginx.conf` for real use.

## Verifying the result

```sh
build/filc/sbin/nginx -V
```

The build line should report the Fil-C compiler:

```
built by clang 20.1.8 (Fil-C 0.687 git@github.com:pizlonator/fil-c ...)
```

`readelf -d` on the binary shows the Fil-C runtime (`libpizlo.so`,
`libc.so.6666`, `libyolocimpl.so`, `libyolomimpl.so`) and the Fil-C
OpenSSL/PCRE2/zlib. Its ELF interpreter is
`/opt/fil/lib/ld-fil1-x86_64.so`. (`ldd` uses the system loader and may
report the Fil-C libraries as "not found".) Any memory-safety violation in
nginx or in those libraries terminates the worker with a Fil-C panic instead
of allowing memory corruption.
