# this is the what ends up in the RPM "Version" field and embedded in the --version CLI flag
VERSION ?= $(shell .ci/get_version_from_git.sh)
PREFIX ?= /usr
SBINDIR ?= $(PREFIX)/sbin
BINDIR ?= $(PREFIX)/bin
LIBDIR ?= $(PREFIX)/lib
LIBEXECDIR ?= $(PREFIX)/libexec
SHAREDIR ?= $(PREFIX)/share
TEMPLATEDIR ?= $(SHAREDIR)/hawk/templates
STATICDIR ?= $(SHAREDIR)/hawk/static
HAWKBINDIR ?= $(SHAREDIR)/hawk/bin
PAMDIR ?= /etc/pam.d
SYSTEMDUNITDIR ?= $(LIBDIR)/systemd/system

default: build test
build: tools
	go vet ./...
	go build -ldflags "-s -w -X main.version=$(VERSION)"
	go mod tidy
test: test-tools
	go test ./... -v
tools/common.h: tools/common.h.in Makefile
	sed -e 's|@LIBDIR@|$(LIBDIR)|g' \
	    -e 's|@BINDIR@|$(BINDIR)|g' \
	    -e 's|@SBINDIR@|$(SBINDIR)|g' \
	    -e 's|@WITHIN_VAGRANT@|0|g' $< > $@

tools/hawk-apiserver_chkpwd: tools/hawk_chkpwd.c
	$(CC) $(CPPFLAGS) $(CFLAGS) -fpie -pie $(LDFLAGS) -o $@ $< $(LDLIBS) -lpam

tools: tools/hawk-apiserver_chkpwd

test-tools:
	@set -e; binary=$$(mktemp); trap 'rm -f "$$binary"' EXIT; \
	$(CC) $(CPPFLAGS) $(CFLAGS) $(LDFLAGS) -o "$$binary" tools/hawk_chkpwd_test.c $(LDLIBS) -lpam; \
	"$$binary"

install: tools
	install -D -m 0644 tools/hawk-apiserver.pam "$(DESTDIR)$(PAMDIR)/hawk-apiserver"
	install -D -m 0755 hawk-apiserver "$(DESTDIR)$(SBINDIR)/hawk-apiserver"
	install -D -o root -g haclient -m 4750 tools/hawk-apiserver_chkpwd "$(DESTDIR)$(LIBEXECDIR)/hawk-apiserver_chkpwd"
	install -D -m 0755 tools/generate-ssl-certificate "$(DESTDIR)$(HAWKBINDIR)/generate-ssl-certificate"
	install -D -m 0644 tools/hawk-apiserver.service "$(DESTDIR)$(SYSTEMDUNITDIR)/hawk-apiserver.service"
	install -d "$(DESTDIR)$(TEMPLATEDIR)"
	install -m 0644 templates/* "$(DESTDIR)$(TEMPLATEDIR)/"
	install -d "$(DESTDIR)$(STATICDIR)"
	cp -R static/* "$(DESTDIR)$(STATICDIR)/"

clean:
	rm -f hawk-apiserver tools/hawk-apiserver_chkpwd tools/common.h

.PHONY: default build test test-tools tools install clean
