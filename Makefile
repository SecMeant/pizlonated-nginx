SHELL   := /bin/bash
IMAGE   ?= fedora:43
OUTDIR  ?= rpms
HOSTUID := $(shell id -u)
HOSTGID := $(shell id -g)

DOCKER_RUN = docker run --rm \
	-v "$(CURDIR)":/pkg \
	-e HOSTUID=$(HOSTUID) \
	-e HOSTGID=$(HOSTGID) \
	$(IMAGE)

.PHONY: all srpm rpm clean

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

clean:
	rm -rf $(OUTDIR)
