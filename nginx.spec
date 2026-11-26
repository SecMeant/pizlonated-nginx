# Fedora 43 compatible nginx package built from the upstream mainline
# release.  Packaging and configure options are kept in sync with the
# Fedora nginx dist-git package for Fedora 43.

%global  _hardened_build     1
%global  nginx_user          nginx

# Build nginx with the Fil-C memory-safe compiler instead of GCC.
# Enable with: rpmbuild --with filc ...
%bcond_with filc

%if %{with filc}
%global filc_root       /opt/fil
%global filc_libdir     %{_libdir}/nginx-filc
# Fil-C objects carry no GNU build-id, so the distro debuginfo machinery and
# strip helpers cannot process them.  Stripping can also invalidate Fil-C's
# runtime metadata.
%global debug_package   %{nil}
%global _build_id_links none
%global __strip         /bin/true
%global __objcopy       /bin/true
%endif

# Disable strict symbol checks in the link editor.
# See: https://src.fedoraproject.org/rpms/redhat-rpm-config/c/078af19
%undefine _strict_symbol_defs_build

%if 0%{?fedora} || 0%{?epel} == 8
%if %{with filc}
%bcond_with geoip
%else
%bcond_without geoip
%endif
%else
%bcond_with geoip
%endif

# nginx gperftools support should be disabled for RHEL >= 8
# see: https://bugzilla.redhat.com/show_bug.cgi?id=1931402
# Fil-C also does not ship gperftools.
%if 0%{?rhel} >= 8 || %{with filc}
%global with_gperftools 0
%else
# gperftools exists only on selected arches
# gperftools *detection* is failing on ppc64*, possibly only configure
# bug, but disable anyway.
%ifnarch s390 s390x ppc64 ppc64le
%global with_gperftools 1
%endif
%endif

%if %{with filc}
%global with_aio 0
%else
%global with_aio 1
%endif

%if 0%{?fedora} > 40 || 0%{?rhel} > 9
%bcond_with engine
%else
%bcond_without engine
%endif

%if 0%{?fedora} > 22
%global with_mailcap_mimetypes 1
%endif

# kTLS requires OpenSSL 3.0 (default in F36+ and EL9+, available in EPEL8)
%if 0%{?fedora} >= 36 || 0%{?rhel} >= 9 || 0%{?epel} >= 8
%global with_ktls 1
%endif

# Build against OpenSSL 3 on EL8
%if 0%{?epel} == 8
%global openssl_pkgversion 3
%endif

# Cf. https://www.nginx.com/blog/creating-installable-packages-dynamic-modules/
%global nginx_abiversion %{version}

%global nginx_moduledir %{_libdir}/nginx/modules
%global nginx_moduleconfdir %{_datadir}/nginx/modules
%global nginx_srcdir %{_usrsrc}/%{name}-%{version}-%{release}

# Do not generate provides/requires from nginx sources
%global __provides_exclude_from ^%{nginx_srcdir}/.*$
%global __requires_exclude_from ^%{nginx_srcdir}/.*$


Name:              nginx
Epoch:             2
Version:           1.31.9
Release:           1%{?dist}

Summary:           A high performance web server and reverse proxy server
%if %{with filc}
License:           BSD-2-Clause AND Apache-2.0 AND LGPL-2.1-or-later AND Zlib
%else
License:           BSD-2-Clause
%endif
URL:               https://nginx.org

Source0:           https://nginx.org/download/nginx-%{version}.tar.gz
Source1:           https://nginx.org/download/nginx-%{version}.tar.gz.asc
# Keys are found here: https://nginx.org/en/pgp_keys.html
Source3:           https://nginx.org/keys/arut.key
Source4:           https://nginx.org/keys/pluknet.key
Source5:           https://nginx.org/keys/sb.key
Source6:           https://nginx.org/keys/thresh.key
Source10:          nginx.service
Source11:          nginx.logrotate
Source12:          nginx.conf
Source13:          nginx-upgrade
Source15:          macros.nginxmods.in
Source16:          nginxmods.attr
Source17:          nginx-ssl-pass-dialog
Source18:          nginx@.service
Source19:          nginx.sysusers
Source20:          nginx.tmpfiles
Source102:         nginx-logo.png
Source200:         README.dynamic
Source220:         instance.conf

%if %{with filc}
Source30:          LICENSE.fil-c
Source31:          LICENSE.openssl
Source32:          LICENSE.pcre2
Source33:          LICENSE.zlib
Source34:          LICENSE.libxcrypt
Source35:          LICENSE.glibc
# The bundled Fil-C runtime and libraries must not generate dependencies on
# the system copies of libc, libssl, etc.
AutoReqProv:       no
%endif

# removes -Werror in upstream build scripts.  -Werror conflicts with
# -D_FORTIFY_SOURCE=2 causing warnings to turn into errors.
Patch0:            0001-remove-Werror-in-upstream-build-scripts.patch

# downstream patch - fix PIDFile race condition (rhbz#1869026)
# rejected upstream: https://trac.nginx.org/nginx/ticket/1897
Patch1:            0002-fix-PIDFile-handling.patch

# downstream patch - Add ssl-pass-phrase-dialog helper script for
# encrypted private keys with pass phrase decryption
Patch2:            0003-Add-SSL-passphrase-dialog.patch

# downstream patch - Disable ENGINE support by default for F41+
Patch3:            0004-Disable-ENGINE-support.patch

# downstream patch - Compile perl module with O2
Patch4:            0005-Compile-perl-module-with-O2.patch

%if %{with filc}
# Fil-C patches.  These fix undefined behaviour that Fil-C rejects but
# that conventional ABIs tolerate, so they are not applied to the regular
# GCC build.
#
# keep the rewrite if-code offset inside the code array when parsing the
# inner block reallocates it
Patch5:            0006-fix-rewrite-if-code-array-reallocation.patch

# adjust caller-held script code pointers by offset instead of by the
# distance between two allocations, for regex and complex-value code
Patch6:            0007-fix-script-code-array-reallocation.patch

# do not launder pointers through uintptr_t: Fil-C drops the capability
# when a pointer is stored as an integer and read back, so such a pointer
# panics with "null object" when dereferenced.  These keep the affected
# values in pointer-typed fields, or replace the stored pointer with an
# index.
Patch7:            0008-script-store-literal-text-as-pointer.patch
Patch8:            0009-variables-store-prefix-index.patch
Patch9:            0010-log-store-literal-text-as-pointer.patch

# keep shared-memory slab page links as pointers, and rebuild in-pool
# addresses from the capability of the shared mapping.  The slab used to
# store a page pointer with a type tag in uintptr_t, and to turn computed
# addresses into pointers by casting an integer.
Patch10:           0011-slab-keep-page-links-as-pointers.patch

# encode pointer-valued variable data for map, split_clients and the
# stream log literal text; the data field is uintptr_t, which loses the
# Fil-C capability on the roundtrip
Patch11:           0012-modules-encode-pointer-variable-data.patch
%endif

BuildRequires:     make
BuildRequires:     gcc
%if 0%{?fedora} > 42
BuildRequires:     openpgpverify
%else
BuildRequires:     gnupg2
%endif
%if 0%{?with_gperftools}
BuildRequires:     gperftools-devel
%endif
BuildRequires:     libxcrypt-devel
BuildRequires:     openssl%{?openssl_pkgversion}-devel
BuildRequires:     pcre2-devel
BuildRequires:     perl-podlators
%if 0%{?fedora} || 0%{?rhel} >= 10 || 0%{?epel} >= 9
BuildRequires:     zlib-ng-devel
%else
BuildRequires:     zlib-devel
%endif

Requires:          nginx-filesystem = %{epoch}:%{version}-%{release}
Requires:          system-logos-httpd

Provides:          webserver
Recommends:        logrotate
Requires:          %{name}-core = %{epoch}:%{version}-%{release}

BuildRequires:     systemd
BuildRequires:     systemd-rpm-macros
%{?systemd_requires}

%description
Nginx is a web server and a reverse proxy server for HTTP, SMTP, POP3 and
IMAP protocols, with a strong focus on high concurrency, performance and low
memory usage.

%package core
Summary: nginx minimal core
%if %{with filc}
AutoReqProv:       no
%endif
%if 0%{?with_mailcap_mimetypes}
Requires:          nginx-mimetypes
%endif
%if %{without filc}
Requires:          openssl%{?openssl_pkgversion}-libs
%endif
Requires(pre):     nginx-filesystem
Conflicts:         nginx < 1:1.20.2-4
# For external nginx modules
Provides:          nginx(abi) = %{nginx_abiversion}

%description core
nginx minimal core

%if %{without filc}
%package all-modules
Summary:           A meta package that installs all available Nginx modules
BuildArch:         noarch

%if %{with geoip}
Requires:          nginx-mod-http-geoip = %{epoch}:%{version}-%{release}
Requires:          nginx-mod-stream-geoip = %{epoch}:%{version}-%{release}
%endif
Requires:          nginx-mod-http-image-filter = %{epoch}:%{version}-%{release}
Requires:          nginx-mod-http-perl = %{epoch}:%{version}-%{release}
Requires:          nginx-mod-http-xslt-filter = %{epoch}:%{version}-%{release}
Requires:          nginx-mod-mail = %{epoch}:%{version}-%{release}
Requires:          nginx-mod-stream = %{epoch}:%{version}-%{release}

%description all-modules
Meta package that installs all available nginx modules.
%endif

%package filesystem
Summary:           The basic directory layout for the Nginx server
BuildArch:         noarch
# RHEL 9 compat, remove after RHEL 9 EOL
%{?sysusers_requires_compat}


%description filesystem
The nginx-filesystem package contains the basic directory layout
for the Nginx server including the correct permissions for the
directories.

%if %{without filc}
%if %{with geoip}
%package mod-http-geoip
Summary:           Nginx HTTP geoip module
BuildRequires:     GeoIP-devel
Requires:          nginx(abi) = %{nginx_abiversion}

%description mod-http-geoip
%{summary}.

%package mod-stream-geoip
Summary:           Nginx stream geoip module
BuildRequires:     GeoIP-devel
Requires:          nginx(abi) = %{nginx_abiversion}
Requires:          nginx-mod-stream = %{epoch}:%{version}-%{release}

%description mod-stream-geoip
%{summary}.
%endif

%package mod-http-image-filter
Summary:           Nginx HTTP image filter module
BuildRequires:     gd-devel
Requires:          nginx(abi) = %{nginx_abiversion}
Requires:          gd

%description mod-http-image-filter
%{summary}.

%package mod-http-perl
Summary:           Nginx HTTP perl module
BuildRequires:     perl-devel
BuildRequires:     perl-generators
BuildRequires:     perl(ExtUtils::Embed)
Requires:          nginx(abi) = %{nginx_abiversion}
Requires:          perl(constant)

%description mod-http-perl
%{summary}.

%package mod-http-xslt-filter
Summary:           Nginx XSLT module
BuildRequires:     libxslt-devel
Requires:          nginx(abi) = %{nginx_abiversion}

%description mod-http-xslt-filter
%{summary}.

%package mod-mail
Summary:           Nginx mail modules
Requires:          nginx(abi) = %{nginx_abiversion}

%description mod-mail
%{summary}.

%package mod-stream
Summary:           Nginx stream modules
Requires:          nginx(abi) = %{nginx_abiversion}

%description mod-stream
%{summary}.

%package mod-devel
Summary:           Nginx module development files
Requires:          nginx = %{epoch}:%{version}-%{release}
Requires:          make
Requires:          gcc
Requires:          gd-devel
%if 0%{?with_gperftools}
Requires:          gperftools-devel
%endif
%if %{with geoip}
Requires:          GeoIP-devel
%endif
Requires:          libxslt-devel
Requires:          openssl%{?openssl_pkgversion}-devel
Requires:          pcre2-devel
Requires:          perl-devel
Requires:          perl(ExtUtils::Embed)
%if 0%{?fedora} || 0%{?rhel} >= 10 || 0%{?epel} >= 9
BuildRequires:     zlib-ng-devel
%else
BuildRequires:     zlib-devel
%endif

%description mod-devel
%{summary}.
%endif


%prep
# Combine all keys from upstream into one file
cat %{S:3} %{S:4} %{S:5} %{S:6} > %{_builddir}/%{name}.gpg
%if 0%{?fedora} > 42
%{openpgpverify} --keyring='%{_builddir}/%{name}.gpg' --signature='%{SOURCE1}' --data='%{SOURCE0}'
%else
%{gpgverify} --keyring='%{_builddir}/%{name}.gpg' --signature='%{SOURCE1}' --data='%{SOURCE0}'
%endif
%autosetup -p1
cp %{SOURCE200} %{SOURCE10} %{SOURCE12} %{SOURCE18} %{SOURCE220} .

%if 0%{?openssl_pkgversion}
sed \
  -e 's|\(ngx_feature_path=\)$|\1%{_includedir}/openssl%{openssl_pkgversion}|' \
  -e 's|\(ngx_feature_libs="\)|\1-L%{_libdir}/openssl%{openssl_pkgversion} |' \
  -i auto/lib/openssl/conf
%endif

# Prepare template config for instances
sed -e '/^error_log /s|error\.log|@INSTANCE@_error.log|' \
    -e '/^pid /s|nginx\.pid|nginx-@INSTANCE@.pid|' \
    -e '/^ *access_log/s|access\.log|@INSTANCE@_access.log|' \
    nginx.conf >> instance.conf
touch -r %{SOURCE12} instance.conf

# Prepare sources for installation
cp -a ../%{name}-%{version} ../%{name}-%{version}-%{release}-src
mv ../%{name}-%{version}-%{release}-src .


%build
# nginx does not utilize a standard configure script.  It has its own
# and the standard configure options cause the nginx configure script
# to error out.
%if %{with filc}
# The rpm build macros export GCC/annobin hardening flags which Fil-C's
# clang-based toolchain does not understand.  Fil-C provides its own
# instrumentation instead.
unset CFLAGS CXXFLAGS FFLAGS FCFLAGS LDFLAGS LT_SYS_LIBRARY_PATH
export PATH=%{filc_root}/bin:$PATH

if [ ! -x %{filc_root}/bin/filcc ]; then
  echo "error: Fil-C compiler not found at %{filc_root}/bin/filcc" >&2
  echo "Build with the Fil-C /opt/fil tree mounted at /opt/fil." >&2
  exit 1
fi

# Append -filc to the version banner so "nginx -v"/"-V" tells this build
# apart from the regular package.
sed -i 's|^#define NGINX_VER\( *\)"nginx/" NGINX_VERSION|#define NGINX_VER\1"nginx/" NGINX_VERSION "-filc"|' src/core/nginx.h

# File AIO (io_setup) and PCRE2 JIT are unsupported by Fil-C.  GeoIP, image
# filter, Perl, XSLT and gperftools need libraries that /opt/fil does not
# ship, so those modules are omitted.  Mail and stream are built statically
# because this package set does not ship separate module subpackages.
if ! ./configure \
    --prefix=%{_datadir}/nginx \
    --sbin-path=%{_sbindir}/nginx \
    --modules-path=%{nginx_moduledir} \
    --conf-path=%{_sysconfdir}/nginx/nginx.conf \
    --error-log-path=%{_localstatedir}/log/nginx/error.log \
    --http-log-path=%{_localstatedir}/log/nginx/access.log \
    --http-client-body-temp-path=%{_localstatedir}/lib/nginx/tmp/client_body \
    --http-proxy-temp-path=%{_localstatedir}/lib/nginx/tmp/proxy \
    --http-fastcgi-temp-path=%{_localstatedir}/lib/nginx/tmp/fastcgi \
    --http-uwsgi-temp-path=%{_localstatedir}/lib/nginx/tmp/uwsgi \
    --http-scgi-temp-path=%{_localstatedir}/lib/nginx/tmp/scgi \
    --pid-path=/run/nginx.pid \
    --lock-path=/run/lock/subsys/nginx \
    --user=%{nginx_user} \
    --group=%{nginx_user} \
    --with-compat \
    --with-http_addition_module \
    --with-http_auth_request_module \
    --with-http_dav_module \
    --with-http_degradation_module \
    --with-http_flv_module \
    --with-http_gunzip_module \
    --with-http_gzip_static_module \
    --with-http_mp4_module \
    --with-http_random_index_module \
    --with-http_realip_module \
    --with-http_secure_link_module \
    --with-http_slice_module \
    --with-http_ssl_module \
    --with-http_stub_status_module \
    --with-http_sub_module \
    --with-http_v2_module \
    --with-http_v3_module \
    --with-mail \
    --with-mail_ssl_module \
    --with-pcre \
    --with-stream \
    --with-stream_realip_module \
    --with-stream_ssl_module \
    --with-stream_ssl_preread_module \
    --with-threads \
    --with-cc=%{filc_root}/bin/filcc \
    --with-cc-opt="-O2 -g" \
    --with-ld-opt=""; then
  : configure failed
  cat objs/autoconf.err
  exit 1
fi
%else
if ! ./configure \
    --prefix=%{_datadir}/nginx \
    --sbin-path=%{_sbindir}/nginx \
    --modules-path=%{nginx_moduledir} \
    --conf-path=%{_sysconfdir}/nginx/nginx.conf \
    --error-log-path=%{_localstatedir}/log/nginx/error.log \
    --http-log-path=%{_localstatedir}/log/nginx/access.log \
    --http-client-body-temp-path=%{_localstatedir}/lib/nginx/tmp/client_body \
    --http-proxy-temp-path=%{_localstatedir}/lib/nginx/tmp/proxy \
    --http-fastcgi-temp-path=%{_localstatedir}/lib/nginx/tmp/fastcgi \
    --http-uwsgi-temp-path=%{_localstatedir}/lib/nginx/tmp/uwsgi \
    --http-scgi-temp-path=%{_localstatedir}/lib/nginx/tmp/scgi \
    --pid-path=/run/nginx.pid \
    --lock-path=/run/lock/subsys/nginx \
    --user=%{nginx_user} \
    --group=%{nginx_user} \
    --with-compat \
    --with-debug \
%if 0%{?with_aio}
    --with-file-aio \
%endif
%if 0%{?with_gperftools}
    --with-google_perftools_module \
%endif
    --with-http_addition_module \
    --with-http_auth_request_module \
    --with-http_dav_module \
    --with-http_degradation_module \
    --with-http_flv_module \
%if %{with geoip}
    --with-http_geoip_module=dynamic \
    --with-stream_geoip_module=dynamic \
%endif
    --with-http_gunzip_module \
    --with-http_gzip_static_module \
    --with-http_image_filter_module=dynamic \
    --with-http_mp4_module \
    --with-http_perl_module=dynamic \
    --with-http_random_index_module \
    --with-http_realip_module \
    --with-http_secure_link_module \
    --with-http_slice_module \
    --with-http_ssl_module \
    --with-http_stub_status_module \
    --with-http_sub_module \
    --with-http_v2_module \
    --with-http_v3_module \
    --with-http_xslt_module=dynamic \
    --with-mail=dynamic \
    --with-mail_ssl_module \
%if 0%{?with_ktls}
    --with-openssl-opt=enable-ktls \
%endif
%if %{without engine}
    --without-engine \
%endif
    --with-pcre \
    --with-pcre-jit \
    --with-stream=dynamic \
    --with-stream_realip_module \
    --with-stream_ssl_module \
    --with-stream_ssl_preread_module \
    --with-threads \
    --with-cc-opt="%{optflags}" \
    --with-ld-opt="$RPM_LD_FLAGS"; then
  : configure failed
  cat objs/autoconf.err
  exit 1
fi
%endif

%make_build


%install
%make_install INSTALLDIRS=vendor

%if %{with filc}
# Relocate the Fil-C runtime and the libraries nginx uses into a private
# directory so the package does not depend on /opt/fil on the target system.
%{filc_root}/bin/patchelf \
    --set-interpreter %{filc_libdir}/ld-fil1-x86_64.so \
    --set-rpath %{filc_libdir} \
    %{buildroot}%{_sbindir}/nginx

install -d %{buildroot}%{filc_libdir}
for lib in \
    ld-fil1-x86_64.so \
    libc.so.6666 \
    libpizlo.so \
    libyolocimpl.so \
    libyolomimpl.so \
    libssl.so.3 \
    libcrypto.so.3 \
    libpcre2-8.so.0 \
    libz.so.1 \
    libcrypt.so.2
do
    install -m 0755 %{filc_root}/lib/$lib %{buildroot}%{filc_libdir}/$lib
done

install -d %{buildroot}%{_licensedir}/nginx-core
for lic in \
    %{SOURCE30}:LICENSE.fil-c \
    %{SOURCE31}:LICENSE.openssl \
    %{SOURCE32}:LICENSE.pcre2 \
    %{SOURCE33}:LICENSE.zlib \
    %{SOURCE34}:LICENSE.libxcrypt \
    %{SOURCE35}:LICENSE.glibc
do
    install -m 0644 "${lic%%:*}" %{buildroot}%{_licensedir}/nginx-core/"${lic##*:}"
done
%endif

find %{buildroot} -type f -name .packlist -exec rm -f '{}' \;
find %{buildroot} -type f -name perllocal.pod -exec rm -f '{}' \;
find %{buildroot} -type f -empty -exec rm -f '{}' \;
find %{buildroot} -type f -iname '*.so' -exec chmod 0755 '{}' \;

install -p -D -m 0644 ./nginx.service \
    %{buildroot}%{_unitdir}/nginx.service
install -p -D -m 0644 ./nginx@.service \
    %{buildroot}%{_unitdir}/nginx@.service
install -p -D -m 0644 %{SOURCE11} \
    %{buildroot}%{_sysconfdir}/logrotate.d/nginx

install -p -d -m 0755 %{buildroot}%{_sysconfdir}/systemd/system/nginx.service.d
install -p -d -m 0755 %{buildroot}%{_unitdir}/nginx.service.d

install -p -d -m 0755 %{buildroot}%{_sysconfdir}/nginx/conf.d
install -p -d -m 0755 %{buildroot}%{_sysconfdir}/nginx/default.d

install -p -d -m 0700 %{buildroot}%{_localstatedir}/lib/nginx
install -p -d -m 0700 %{buildroot}%{_localstatedir}/lib/nginx/tmp
install -p -d -m 0700 %{buildroot}%{_localstatedir}/log/nginx

install -p -d -m 0755 %{buildroot}%{_datadir}/nginx/html
install -p -d -m 0755 %{buildroot}%{nginx_moduleconfdir}
install -p -d -m 0755 %{buildroot}%{nginx_moduledir}

install -p -m 0644 ./nginx.conf \
    %{buildroot}%{_sysconfdir}/nginx

rm -f %{buildroot}%{_datadir}/nginx/html/index.html
rm -f %{buildroot}%{_datadir}/nginx/html/50x.html

ln -s ../../testpage/index.html \
      %{buildroot}%{_datadir}/nginx/html/index.html
install -p -m 0644 %{SOURCE102} \
    %{buildroot}%{_datadir}/nginx/html
ln -s nginx-logo.png %{buildroot}%{_datadir}/nginx/html/poweredby.png
mkdir -p %{buildroot}%{_datadir}/nginx/html/icons

# Symlink for the powered-by-$DISTRO image:
ln -s ../../../pixmaps/poweredby.png \
      %{buildroot}%{_datadir}/nginx/html/icons/poweredby.png

%if 0%{?rhel} >= 9
ln -s ../../pixmaps/system-noindex-logo.png \
      %{buildroot}%{_datadir}/nginx/html/system_noindex_logo.png
%endif

%if 0%{?with_mailcap_mimetypes}
rm -f %{buildroot}%{_sysconfdir}/nginx/mime.types
%endif

install -p -D -m 0644 %{_builddir}/nginx-%{version}/objs/nginx.8 \
    %{buildroot}%{_mandir}/man8/nginx.8

install -p -D -m 0755 %{SOURCE13} %{buildroot}%{_bindir}/nginx-upgrade
pod2man --section=8 --name=nginx-upgrade \
    --release="%{version}-%{release}" \
    --center="Nginx Zero-Downtime Upgrade Utility" \
    --date="$(sed -nE 's/# Last updated: (.+)/\1/p' %{SOURCE13})" \
    %{SOURCE13} > %{buildroot}%{_mandir}/man8/nginx-upgrade.8

for i in ftdetect ftplugin indent syntax; do
    install -p -D -m644 contrib/vim/${i}/nginx.vim \
        %{buildroot}%{_datadir}/vim/vimfiles/${i}/nginx.vim
done

%if %{without filc}
%if %{with geoip}
echo 'load_module "%{nginx_moduledir}/ngx_http_geoip_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/mod-http-geoip.conf
echo 'load_module "%{nginx_moduledir}/ngx_stream_geoip_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/zz-mod-stream-geoip.conf
%endif
echo 'load_module "%{nginx_moduledir}/ngx_http_image_filter_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/mod-http-image-filter.conf
echo 'load_module "%{nginx_moduledir}/ngx_http_perl_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/mod-http-perl.conf
echo 'load_module "%{nginx_moduledir}/ngx_http_xslt_filter_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/mod-http-xslt-filter.conf
echo 'load_module "%{nginx_moduledir}/ngx_mail_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/mod-mail.conf
echo 'load_module "%{nginx_moduledir}/ngx_stream_module.so";' \
    > %{buildroot}%{nginx_moduleconfdir}/mod-stream.conf

# Install files for supporting nginx module builds
## Install source files
mkdir -p %{buildroot}%{_usrsrc}
mv %{name}-%{version}-%{release}-src %{buildroot}%{nginx_srcdir}
## Install rpm macros
mkdir -p %{buildroot}%{_rpmmacrodir}
sed -e "s|@@NGINX_ABIVERSION@@|%{nginx_abiversion}|g" \
    -e "s|@@NGINX_MODDIR@@|%{nginx_moduledir}|g" \
    -e "s|@@NGINX_MODCONFDIR@@|%{nginx_moduleconfdir}|g" \
    -e "s|@@NGINX_SRCDIR@@|%{nginx_srcdir}|g" \
    %{SOURCE15} > %{buildroot}%{_rpmmacrodir}/macros.nginxmods
## Install dependency generator
install -Dpm0644 %{SOURCE16} %{buildroot}%{_fileattrsdir}/nginxmods.attr
%endif

# install http-ssl-pass-dialog
mkdir -p %{buildroot}%{_libexecdir}
install -m755 %{SOURCE17} \
        %{buildroot}%{_libexecdir}/nginx-ssl-pass-dialog

# install sysusers file
install -p -D -m 0644 %{SOURCE19} %{buildroot}%{_sysusersdir}/nginx.conf

# tmpfiles.d configuration
mkdir -p %{buildroot}%{_tmpfilesdir}
install -m 644 -p %{SOURCE20} %{buildroot}%{_tmpfilesdir}/nginx.conf


%pre filesystem
# RHEL 9 compat, remove after RHEL 9 EOL
%sysusers_create_compat %{SOURCE19}

%post
%systemd_post nginx.service

%preun
%systemd_preun nginx.service

%postun
%systemd_postun nginx.service

# Request zero-downtime upgrade upon installation of a new nginx binary or modules
# A reload is not sufficient here: https://blog.nginx.org/blog/nginx-dynamic-modules-how-they-work#upgradeMod
%transfiletriggerin -- %{_sbindir}/nginx %{nginx_moduleconfdir} %{nginx_moduledir}
if [ $1 -ge 1 ]; then
    test -f %{_sysconfdir}/nginx/rpm-disable-upgrade || /usr/bin/nginx-upgrade >/dev/null 2>&1 || :
fi


%files
%doc instance.conf
%{_datadir}/nginx/html/*
%{_bindir}/nginx-upgrade
%{_datadir}/vim/vimfiles/ftdetect/nginx.vim
%{_datadir}/vim/vimfiles/ftplugin/nginx.vim
%{_datadir}/vim/vimfiles/syntax/nginx.vim
%{_datadir}/vim/vimfiles/indent/nginx.vim
%if %{without filc}
%{_mandir}/man3/nginx.3pm*
%endif
%{_mandir}/man8/nginx.8*
%{_mandir}/man8/nginx-upgrade.8*
%{_unitdir}/nginx.service
%{_unitdir}/nginx@.service
%{_libexecdir}/nginx-ssl-pass-dialog
%config(noreplace) %{_sysconfdir}/logrotate.d/nginx

%files core
%license LICENSE
%doc CHANGES README.md README.dynamic
%{_sbindir}/nginx
%if %{with filc}
%dir %{filc_libdir}
%{filc_libdir}/*
%license %{_licensedir}/nginx-core/LICENSE.fil-c
%license %{_licensedir}/nginx-core/LICENSE.openssl
%license %{_licensedir}/nginx-core/LICENSE.pcre2
%license %{_licensedir}/nginx-core/LICENSE.zlib
%license %{_licensedir}/nginx-core/LICENSE.libxcrypt
%license %{_licensedir}/nginx-core/LICENSE.glibc
%endif
%config(noreplace) %{_sysconfdir}/nginx/fastcgi.conf
%config(noreplace) %{_sysconfdir}/nginx/fastcgi.conf.default
%config(noreplace) %{_sysconfdir}/nginx/fastcgi_params
%config(noreplace) %{_sysconfdir}/nginx/fastcgi_params.default
%config(noreplace) %{_sysconfdir}/nginx/koi-utf
%config(noreplace) %{_sysconfdir}/nginx/koi-win
%if ! 0%{?with_mailcap_mimetypes}
%config(noreplace) %{_sysconfdir}/nginx/mime.types
%endif
%config(noreplace) %{_sysconfdir}/nginx/mime.types.default
%config(noreplace) %{_sysconfdir}/nginx/nginx.conf
%config(noreplace) %{_sysconfdir}/nginx/nginx.conf.default
%config(noreplace) %{_sysconfdir}/nginx/scgi_params
%config(noreplace) %{_sysconfdir}/nginx/scgi_params.default
%config(noreplace) %{_sysconfdir}/nginx/uwsgi_params
%config(noreplace) %{_sysconfdir}/nginx/uwsgi_params.default
%config(noreplace) %{_sysconfdir}/nginx/win-utf
%attr(770,%{nginx_user},root) %dir %{_localstatedir}/lib/nginx
%attr(770,%{nginx_user},root) %dir %{_localstatedir}/lib/nginx/tmp
%{_tmpfilesdir}/nginx.conf
%ghost %attr(640,%{nginx_user},root) %{_localstatedir}/log/nginx/access.log
%ghost %attr(640,%{nginx_user},root) %{_localstatedir}/log/nginx/error.log
%dir %{nginx_moduledir}
%dir %{nginx_moduleconfdir}

%if %{without filc}
%files all-modules

%endif

%files filesystem
%dir %{_datadir}/nginx
%dir %{_datadir}/nginx/html
%dir %{_sysconfdir}/nginx
%dir %{_sysconfdir}/nginx/conf.d
%dir %{_sysconfdir}/nginx/default.d
%dir %{_sysconfdir}/systemd/system/nginx.service.d
%dir %{_unitdir}/nginx.service.d
%attr(711,root,root) %dir %{_localstatedir}/log/nginx
%{_sysusersdir}/nginx.conf

%if %{without filc}
%if %{with geoip}
%files mod-http-geoip
%{nginx_moduleconfdir}/mod-http-geoip.conf
%{nginx_moduledir}/ngx_http_geoip_module.so

%files mod-stream-geoip
%{nginx_moduleconfdir}/zz-mod-stream-geoip.conf
%{nginx_moduledir}/ngx_stream_geoip_module.so
%endif

%files mod-http-image-filter
%{nginx_moduleconfdir}/mod-http-image-filter.conf
%{nginx_moduledir}/ngx_http_image_filter_module.so

%files mod-http-perl
%{nginx_moduleconfdir}/mod-http-perl.conf
%{nginx_moduledir}/ngx_http_perl_module.so
%dir %{perl_vendorarch}/auto/nginx
%{perl_vendorarch}/nginx.pm
%{perl_vendorarch}/auto/nginx/nginx.so

%files mod-http-xslt-filter
%{nginx_moduleconfdir}/mod-http-xslt-filter.conf
%{nginx_moduledir}/ngx_http_xslt_filter_module.so

%files mod-mail
%{nginx_moduleconfdir}/mod-mail.conf
%{nginx_moduledir}/ngx_mail_module.so

%files mod-stream
%{nginx_moduleconfdir}/mod-stream.conf
%{nginx_moduledir}/ngx_stream_module.so

%files mod-devel
%{_rpmmacrodir}/macros.nginxmods
%{_fileattrsdir}/nginxmods.attr
%{nginx_srcdir}/
%endif


%changelog
* Wed Nov 18 2026 Nginx Maintainer <nginx-maintainer@example.com> - 2:1.31.9-1
- Update to upstream mainline release 1.31.9
- Rebase downstream patches for 1.31.9
- Packaging and configure options follow the Fedora 43 nginx package
