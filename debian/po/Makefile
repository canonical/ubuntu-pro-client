.PHONY: all build check

all: build

POS=$(wildcard *.po)
MOS=$(POS:.po=.mo)

%.mo: %.po
	mkdir -p usr/share/locale/$*/LC_MESSAGES
	msgfmt --check-format $< -o usr/share/locale/$*/LC_MESSAGES/ubuntu-pro.mo

build: $(MOS)

check:
	@status=0; \
	for po in $(POS); do \
		echo "Checking $$po"; \
		msgfmt --check-format -o /dev/null $$po || status=1; \
	done; \
	exit $$status
