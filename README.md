# nginx 1.31.9 for Fedora 43

A Fedora 43 package for upstream nginx 1.31.9 (mainline), packaged as closely
as possible to the official Fedora 43 `nginx` package.

The spec is derived from Fedora 43's `nginx-1.30.6-2.fc43` source package.
The subpackage layout, file locations, scriptlets, systemd units, sysusers
and tmpfiles configuration, RPM macros, and configure options are unchanged.
Only the upstream version and the necessary downstream patch refreshes differ.

## Contents

| File | Purpose |
| --- | --- |
| `nginx.spec` | RPM spec file |
| `nginx-1.31.9.tar.gz` | Upstream source |
| `nginx-1.31.9.tar.gz.asc` | Upstream PGP signature |
| `*.key` | nginx upstream PGP keys used for source verification |
| `0001`..`0005*.patch` | Fedora downstream patches, refreshed for 1.31.9 |
| `nginx.service`, `nginx@.service` | systemd units |
| `nginx.conf`, `nginx.logrotate`, `nginx.sysusers`, `nginx.tmpfiles` | Default configuration |
| `nginx-upgrade`, `nginx-ssl-pass-dialog` | Fedora helper scripts |
| `macros.nginxmods.in`, `nginxmods.attr` | RPM macros/attributes for external modules |
| `README.dynamic`, `instance.conf`, `nginx-logo.png` | Documentation and data files |
| `sources` | SHA-512 checksums in dist-git `sources` format |
| `rpms/` | Prebuilt RPMs and SRPM |
| `filc/` | Build nginx with the Fil-C memory-safe compiler |

## Building with Fil-C

The `filc/` directory and the `make filc` target build the same nginx
source and Fedora patches with [Fil-C](https://fil-c.org) instead of GCC.
The build uses Fil-C's `/opt/fil` distribution and links nginx against
Fil-C-built OpenSSL, PCRE2, and zlib.

```sh
make filc
```

Output is written to `build/filc/`. See `filc/README.md` for the enabled
modules, the options that must be disabled (file AIO, PCRE2 JIT, modules
whose libraries are not in `/opt/fil`), and run instructions.

### The `nginx-filc` RPM

`make filc-rpm` builds a self-contained `nginx-filc` package from the same
source and flags used by `nginx-filc.spec`:

```sh
make filc-rpm
```

The result is written to `filc-rpm/`. The package installs the Fil-C runtime
and the Fil-C versions of OpenSSL, PCRE2, zlib, libxcrypt and the C library
into the private directory `/usr/lib64/nginx-filc`, so it does **not** need
`/opt/fil` on the target system. It uses its own binary, configuration,
service and paths:

| Item | Value |
| --- | --- |
| Package | `nginx-filc` |
| Binary | `/usr/bin/nginx-filc` |
| Config | `/etc/nginx-filc/nginx.conf` |
| Service | `nginx-filc.service` |
| User | `nginx-filc` |
| Logs | `/var/log/nginx-filc/` |
| State | `/var/lib/nginx-filc/` |
| Runtime libraries | `/usr/lib64/nginx-filc/` |

Install it with:

```sh
sudo dnf install ./filc-rpm/nginx-filc-1.31.9-1.fc43.x86_64.rpm
sudo systemctl enable --now nginx-filc
```

The regular `nginx` package can stay installed, but do not run both services
on the same addresses.

## Package layout

The package produces the same binary packages as Fedora 43:

- `nginx` — main package, default config, systemd units, helper scripts
- `nginx-core` — the nginx binary and core configuration files
- `nginx-filesystem` — directory layout and service user
- `nginx-all-modules` — meta package pulling in all dynamic modules
- `nginx-mod-http-geoip`, `nginx-mod-stream-geoip`
- `nginx-mod-http-image-filter`, `nginx-mod-http-perl`
- `nginx-mod-http-xslt-filter`, `nginx-mod-mail`, `nginx-mod-stream`
- `nginx-mod-devel` — headers, sources and RPM macros for building modules
- debuginfo/debugsource packages

`Epoch: 2` is retained from Fedora so this package upgrades cleanly over the
distribution's `nginx` package.

## Configure options

The configure command is identical to Fedora 43's, including:

- `--prefix=/usr/share/nginx`, `--user=nginx`, `--group=nginx`
- `--with-compat`, `--with-debug`, `--with-file-aio`, `--with-threads`
- HTTP/2 and HTTP/3, SSL, mail, stream, GeoIP (dynamic), image filter,
  XSLT filter, Perl, realip, secure-link, slice, stub-status, dav, flv,
  mp4, gunzip, gzip-static, addition, auth-request, random-index,
  sub, degradation
- `--with-pcre-jit`, `--with-openssl-opt=enable-ktls`, `--without-engine`

Verify the options of a built binary with `nginx -V`.

## Building

Docker (or a compatible runtime) is required. The build runs in a
`fedora:43` container and writes results to `rpms/`.

```sh
make          # build SRPM and binary RPMs
make srpm     # build only the SRPM
make clean    # remove rpms/
```

To build on a Fedora 43 host without Docker:

```sh
sudo dnf install rpm-build rpmdevtools dnf-plugins-core openpgpverify
dnf builddep nginx.spec
rpmbuild -ba nginx.spec
```

## Installing

On Fedora 43:

```sh
sudo dnf install $(find rpms -name '*.rpm' \
    ! -name '*.src.rpm' ! -name '*debuginfo*' ! -name '*debugsource*')
sudo systemctl enable --now nginx
```

To install only the server with the default configuration:

```sh
sudo dnf install ./rpms/nginx-1.31.9-1.fc43.x86_64.rpm \
                 ./rpms/nginx-core-1.31.9-1.fc43.x86_64.rpm \
                 ./rpms/nginx-filesystem-1.31.9-1.fc43.noarch.rpm
```

## Updating the package

1. Update `Version` in `nginx.spec`.
2. Download the new tarball and signature from <https://nginx.org/download/>.
3. Refresh `sources`, then refresh the downstream patches against the new
   source tree (apply each patch to a pristine tree and regenerate it).
4. Run `make` and check `nginx -V` / `nginx -t`.

The spec verifies `Source0` against `Source1` using the bundled upstream keys
during `%prep`; a bad or missing signature fails the build.
