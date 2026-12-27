CL65 ?= cl65
CA65 ?= ca65
PYTHON ?= python3
SLOT_SIZE ?= 32768
REU_WINDOW ?= 262144
BUILD ?= build/$(SLOT_SIZE)-$(REU_WINDOW)
BASE = $(shell echo $$((49152 - $(SLOT_SIZE))))

.PHONY: all package
all: $(BUILD)/C64UE.prg package

package:
	$(PYTHON) build_package.py

$(BUILD)/C64UE.prg: $(BUILD)/service.o $(BUILD)/uci.o $(BUILD)/fast.o
	$(CL65) -t c64 -Wl -D,__HIMEM__=$(BASE),-D,__STACKSIZE__=600 -o $@ $^

$(BUILD)/service.o: service.c ../mailbox-reu/uci.h Makefile
	mkdir -p $(BUILD)
	$(CL65) -t c64 -Os -I ../mailbox-reu -D MAIL_BASE=$(BASE)u -D SLOT_SIZE=$(SLOT_SIZE)u -D REU_WINDOW=$(REU_WINDOW)UL -c -o $@ $<

$(BUILD)/uci.o: ../mailbox-reu/uci.c ../mailbox-reu/uci.h Makefile
	mkdir -p $(BUILD)
	$(CL65) -t c64 -O -D FAST_UCI=1 -c -o $@ $<

$(BUILD)/fast.o: ../mailbox-reu/fast.s Makefile
	mkdir -p $(BUILD)
	$(CA65) -o $@ $<
