%global nginx_user    nginx-filc
%global nginx_prefix  %{_datadir}/nginx-filc
%global filc_root     /opt/fil
%global filc_libdir   %{_libdir}/nginx-filc

# Fil-C objects carry no GNU build-id, so the distro debuginfo machinery cannot
# process them.  They also must not be stripped, since that can invalidate the
# Fil-C runtime metadata.
%global debug_package %{nil}
%global _build_id_links none
%global __strip /bin/true
%global __objcopy /bin/true

# The runtime libraries are bundled in a private directory and the binary is
# linked against them directly.  Do not let rpm generate dependencies on the
# system versions of libssl, libc, etc.
AutoReqProv: no

Name:              nginx-filc
Version:           1.31.9
Release:           1%{?dist}
Summary:           nginx web server compiled with the Fil-C memory-safe compiler

License:           BSD-2-Clause AND Apache-2.0 AND BSD-3-Clause AND Zlib AND LGPL-2.1-or-later
URL:               https://nginx.org

Source0:           nginx-1.31.9.tar.gz
Source1:           nginx-1.31.9.tar.gz.asc
Source3:           arut.key
Source4:           pluknet.key
Source5:           sb.key
Source6:           thresh.key

Source10:          nginx-filc.service
Source11:          nginx-filc.conf
Source12:          nginx-filc.logrotate
Source13:          nginx-filc.sysusers
Source14:          nginx-filc.tmpfiles

Source20:          LICENSE.fil-c
Source21:          LICENSE.openssl
Source22:          LICENSE.pcre2
Source23:          LICENSE.zlib
Source24:          LICENSE.libxcrypt
Source25:          LICENSE.glibc
Source26:          LICENSE.nginx

Patch0:            0001-remove-Werror-in-upstream-build-scripts.patch
Patch1:            0002-fix-PIDFile-handling.patch
Patch2:            0003-Add-SSL-passphrase-dialog.patch
Patch3:            0004-Disable-ENGINE-support.patch
Patch4:            0005-Compile-perl-module-with-O2.patch

BuildRequires:     make
BuildRequires:     patch
BuildRequires:     openpgpverify
BuildRequires:     systemd-rpm-macros
Requires:          systemd
%{?sysusers_requires_compat}

%description
This package contains nginx built with Fil-C, a memory-safe implementation
of C.  The nginx binary and its OpenSSL, PCRE2, zlib and C library
dependencies are compiled with Fil-C and run under the Fil-C runtime, so
memory-safety violations in nginx or those libraries terminate the process
with a Fil-C panic instead of allowing memory corruption.

This is an alternative to the regular nginx package.  It uses its own
configuration directory (/etc/nginx-filc), service (nginx-filc.service),
user (nginx-filc) and runtime libraries (/usr/lib64/nginx-filc).  Do not
enable it at the same time as the regular nginx service if both listen on
the same address.

%prep
cat %{S:3} %{S:4} %{S:5} %{S:6} > %{_builddir}/nginx.gpg
%{openpgpverify} --keyring='%{_builddir}/nginx.gpg' --signature='%{SOURCE1}' --data='%{SOURCE0}'
%autosetup -p1 -n nginx-%{version}

%build
# The rpm build macros export a set of GCC/annobin hardening flags.  They are
# not understood by Fil-C's clang-based toolchain and make its configure tests
# fail, so clear them; Fil-C provides its own instrumentation.
unset CFLAGS CXXFLAGS FFLAGS FCFLAGS LDFLAGS LT_SYS_LIBRARY_PATH

export PATH=%{filc_root}/bin:$PATH

if [ ! -x %{filc_root}/bin/filcc ]; then
    echo "error: Fil-C compiler not found at %{filc_root}/bin/filcc" >&2
    echo "Build this package in an environment with the Fil-C /opt/fil tree installed." >&2
    exit 1
fi

# Fil-C does not implement io_setup(2), so nginx file AIO cannot be used.
# PCRE2 JIT emits native code at runtime and is also disabled.  Modules that
# need libraries not shipped in /opt/fil (GeoIP, gd, libxslt, Perl,
# gperftools) are omitted.
./configure \
    --prefix=%{nginx_prefix} \
    --sbin-path=%{_sbindir}/nginx-filc \
    --modules-path=%{_libdir}/nginx-filc/modules \
    --conf-path=%{_sysconfdir}/nginx-filc/nginx.conf \
    --error-log-path=%{_localstatedir}/log/nginx-filc/error.log \
    --http-log-path=%{_localstatedir}/log/nginx-filc/access.log \
    --http-client-body-temp-path=%{_localstatedir}/lib/nginx-filc/tmp/client_body \
    --http-proxy-temp-path=%{_localstatedir}/lib/nginx-filc/tmp/proxy \
    --http-fastcgi-temp-path=%{_localstatedir}/lib/nginx-filc/tmp/fastcgi \
    --http-uwsgi-temp-path=%{_localstatedir}/lib/nginx-filc/tmp/uwsgi \
    --http-scgi-temp-path=%{_localstatedir}/lib/nginx-filc/tmp/scgi \
    --pid-path=/run/nginx-filc.pid \
    --lock-path=/run/lock/nginx-filc.lock \
    --user=%{nginx_user} \
    --group=%{nginx_user} \
    --with-cc=%{filc_root}/bin/filcc \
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

%make_build
make -f objs/Makefile manpage

# Relocate the Fil-C runtime from /opt/fil into the package's private
# library directory.
%{filc_root}/bin/patchelf \
    --set-interpreter %{filc_libdir}/ld-fil1-x86_64.so \
    --set-rpath %{filc_libdir} \
    objs/nginx

%install
%make_install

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

install -m 0644 %{SOURCE11} %{buildroot}%{_sysconfdir}/nginx-filc/nginx.conf

install -d -m 0755 %{buildroot}%{_sysconfdir}/nginx-filc/conf.d
install -d -m 0755 %{buildroot}%{_sysconfdir}/nginx-filc/default.d
install -d -m 0755 %{buildroot}%{_sysconfdir}/systemd/system/nginx-filc.service.d
install -d -m 0755 %{buildroot}%{_unitdir}/nginx-filc.service.d
install -d -m 0700 %{buildroot}%{_localstatedir}/lib/nginx-filc
install -d -m 0700 %{buildroot}%{_localstatedir}/lib/nginx-filc/tmp
install -d -m 0711 %{buildroot}%{_localstatedir}/log/nginx-filc

install -p -D -m 0644 %{SOURCE10} %{buildroot}%{_unitdir}/nginx-filc.service
install -p -D -m 0644 %{SOURCE12} %{buildroot}%{_sysconfdir}/logrotate.d/nginx-filc
install -p -D -m 0644 %{SOURCE13} %{buildroot}%{_sysusersdir}/nginx-filc.conf
install -p -D -m 0644 %{SOURCE14} %{buildroot}%{_tmpfilesdir}/nginx-filc.conf

# Install the generated man page under the package's own name so it does not
# conflict with the regular nginx package.
install -p -D -m 0644 objs/nginx.8 %{buildroot}%{_mandir}/man8/nginx-filc.8

install -d %{buildroot}%{_licensedir}/nginx-filc
install -m 0644 %{SOURCE20} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.fil-c
install -m 0644 %{SOURCE21} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.openssl
install -m 0644 %{SOURCE22} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.pcre2
install -m 0644 %{SOURCE23} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.zlib
install -m 0644 %{SOURCE24} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.libxcrypt
install -m 0644 %{SOURCE25} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.glibc
install -m 0644 %{SOURCE26} %{buildroot}%{_licensedir}/nginx-filc/LICENSE.nginx

%pre
%sysusers_create_compat %{SOURCE13}

%post
%systemd_post nginx-filc.service

%preun
%systemd_preun nginx-filc.service

%postun
%systemd_postun nginx-filc.service

%files
%license %{_licensedir}/nginx-filc/LICENSE.*
%doc CHANGES README.md
%{_sbindir}/nginx-filc
%{_mandir}/man8/nginx-filc.8*
%{_unitdir}/nginx-filc.service
%{_sysusersdir}/nginx-filc.conf
%{_tmpfilesdir}/nginx-filc.conf
%config(noreplace) %{_sysconfdir}/logrotate.d/nginx-filc
%dir %{_sysconfdir}/nginx-filc
%dir %{_sysconfdir}/nginx-filc/conf.d
%dir %{_sysconfdir}/nginx-filc/default.d
%config(noreplace) %{_sysconfdir}/nginx-filc/nginx.conf
%config(noreplace) %{_sysconfdir}/nginx-filc/fastcgi.conf
%config(noreplace) %{_sysconfdir}/nginx-filc/fastcgi.conf.default
%config(noreplace) %{_sysconfdir}/nginx-filc/fastcgi_params
%config(noreplace) %{_sysconfdir}/nginx-filc/fastcgi_params.default
%config(noreplace) %{_sysconfdir}/nginx-filc/koi-utf
%config(noreplace) %{_sysconfdir}/nginx-filc/koi-win
%config(noreplace) %{_sysconfdir}/nginx-filc/mime.types
%config(noreplace) %{_sysconfdir}/nginx-filc/mime.types.default
%config(noreplace) %{_sysconfdir}/nginx-filc/nginx.conf.default
%config(noreplace) %{_sysconfdir}/nginx-filc/scgi_params
%config(noreplace) %{_sysconfdir}/nginx-filc/scgi_params.default
%config(noreplace) %{_sysconfdir}/nginx-filc/uwsgi_params
%config(noreplace) %{_sysconfdir}/nginx-filc/uwsgi_params.default
%config(noreplace) %{_sysconfdir}/nginx-filc/win-utf
%dir %{_sysconfdir}/systemd/system/nginx-filc.service.d
%dir %{_unitdir}/nginx-filc.service.d
%dir %{nginx_prefix}
%dir %{nginx_prefix}/html
%{nginx_prefix}/html/*
%dir %{filc_libdir}
%{filc_libdir}/*.so*
%attr(770,%{nginx_user},root) %dir %{_localstatedir}/lib/nginx-filc
%attr(770,%{nginx_user},root) %dir %{_localstatedir}/lib/nginx-filc/tmp
%attr(711,root,root) %dir %{_localstatedir}/log/nginx-filc
%ghost %attr(640,%{nginx_user},root) %{_localstatedir}/log/nginx-filc/access.log
%ghost %attr(640,%{nginx_user},root) %{_localstatedir}/log/nginx-filc/error.log

%changelog
* Wed Nov 18 2026 Nginx Maintainer <nginx-maintainer@example.com> - 1.31.9-1
- Package nginx 1.31.9 built with Fil-C 0.687
- Bundle the Fil-C runtime and the OpenSSL, PCRE2, zlib, libxcrypt and
  libc libraries used by nginx in /usr/lib64/nginx-filc
- Ship a separate configuration, service, user, and log/state paths
