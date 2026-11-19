SHELL   := /bin/bash
IMAGE   ?= fedora:43
OUTDIR  ?= rpms
HOSTUID := $(shell id -u)
HOSTGID := $(shell id -g)

FILC_VERSION ?= 0.687
FILC_ARCH    ?= $(shell uname -m | sed 's/^arm64$$/aarch64/')
FILC_CACHE   ?= build/filc-cache
FILC_OUT     ?= build/filc
FILC_RPM_OUT ?= filc-rpm
FILC_URL     := https://github.com/pizlonator/fil-c/releases/download/v$(FILC_VERSION)/optfil-$(FILC_VERSION)-linux-$(FILC_ARCH).tar.xz

DOCKER_RUN = docker run --rm \
	-v "$(CURDIR)":/pkg \
	-e HOSTUID=$(HOSTUID) \
	-e HOSTGID=$(HOSTGID) \
	$(IMAGE)

.PHONY: all srpm rpm filc filc-rpm filc-cache clean

all: rpm

# Build only the source RPM.
srpm:
	$(DOCKER_RUN) bash -lc '\
		set -euo pipefail; \
		dnf install -y rpm-build dnf-plugins-core >/dev/null; \
		top=$$(mktemp -d); \
		mkdir -p $$top/{SOURCES,SPECS,RPMS,SRPMS,BUILD,BUILDROOT}; \
		find /pkg -maxdepth 1 -type f -exec cp {} $$top/SOURCES/ \;; \
		cp /pkg/nginx.spec $$top/SPECS/; \
		rpmbuild -bs /pkg/nginx.spec --define "_topdir $$top"; \
		mkdir -p /pkg/$(OUTDIR); \
		cp $$top/SRPMS/*.rpm /pkg/$(OUTDIR)/; \
		chown -R $$HOSTUID:$$HOSTGID /pkg/$(OUTDIR)'

# Build the source and binary RPMs for the host architecture.
rpm:
	$(DOCKER_RUN) bash -lc '\
		set -euo pipefail; \
		dnf install -y rpm-build rpmdevtools dnf-plugins-core openpgpverify >/dev/null; \
		top=$$(mktemp -d); \
		mkdir -p $$top/{SOURCES,SPECS,RPMS,SRPMS,BUILD,BUILDROOT}; \
		find /pkg -maxdepth 1 -type f -exec cp {} $$top/SOURCES/ \;; \
		cp /pkg/nginx.spec $$top/SPECS/; \
		dnf builddep -y /pkg/nginx.spec >/dev/null; \
		rpmbuild -ba /pkg/nginx.spec --define "_topdir $$top"; \
		mkdir -p /pkg/$(OUTDIR); \
		cp $$top/SRPMS/*.rpm /pkg/$(OUTDIR)/; \
		cp $$top/RPMS/*/*.rpm /pkg/$(OUTDIR)/; \
		chown -R $$HOSTUID:$$HOSTGID /pkg/$(OUTDIR)'

# Download and unpack the Fil-C /opt/fil tree once.
filc-cache:
	@mkdir -p "$(FILC_CACHE)"
	@if [ ! -x "$(FILC_CACHE)/fil/bin/filcc" ]; then \
		echo "Downloading Fil-C $(FILC_VERSION) for $(FILC_ARCH)..."; \
		curl -fL --retry 3 -o "$(FILC_CACHE)/optfil.tar.xz" "$(FILC_URL)"; \
		tar -xf "$(FILC_CACHE)/optfil.tar.xz" -C "$(FILC_CACHE)"; \
		tar -xf "$(FILC_CACHE)/optfil-$(FILC_VERSION)-linux-$(FILC_ARCH)/fil.tar.xz" -C "$(FILC_CACHE)"; \
	fi

# Build nginx with the Fil-C memory-safe compiler.
filc: filc-cache
	@mkdir -p "$(FILC_OUT)"
	docker run --rm \
		-v "$(CURDIR)":/pkg:ro \
		-v "$(CURDIR)/$(FILC_CACHE)/fil":/opt/fil:ro \
		-v "$(CURDIR)/$(FILC_OUT)":/out \
		-e HOSTUID=$(HOSTUID) \
		-e HOSTGID=$(HOSTGID) \
		$(IMAGE) /pkg/filc/build.sh

# Build the nginx-filc RPM.
filc-rpm: filc-cache
	@mkdir -p "$(FILC_RPM_OUT)"
	docker run --rm \
		-v "$(CURDIR)":/pkg:ro \
		-v "$(CURDIR)/$(FILC_CACHE)/fil":/opt/fil:ro \
		-v "$(CURDIR)/$(FILC_RPM_OUT)":/out \
		-e HOSTUID=$(HOSTUID) \
		-e HOSTGID=$(HOSTGID) \
		$(IMAGE) bash -lc '\
			set -e; \
			dnf install -y rpm-build dnf-plugins-core make perl-interpreter python3 >/dev/null; \
			dnf builddep -y /pkg/nginx.spec >/dev/null; \
			/pkg/filc/build-rpm.sh'

clean:
	rm -rf $(OUTDIR) build $(FILC_RPM_OUT)
