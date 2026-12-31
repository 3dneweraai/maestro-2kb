# Everything runs in a container, so all it takes is Docker:
#
#     make tools      the container, once
#     make            maestro.hex, from maestro.c
#     make prove      runs it in simavr and compares every note with the reference
#     make taste      whether the two buttons change what it composes
#     make numbers    measures it and writes the numbers in the README and the drawings
#     make train      trains it again from nothing, and writes the weights in maestro.c
#
# On a computer that has avr-gcc, simavr and numpy, add IN= to use those.
# TUNES=my.txt trains it on tunes of your own: see model/README.md.
IN ?= docker run --rm -v "$(CURDIR):/work" -u "$$(id -u):$$(id -g)" maestro-tools
CC = avr-gcc -mmcu=atmega328p -DF_CPU=16000000UL -Os -g -std=gnu11 -Wall -Wextra -Werror
TUNES ?= model/data/tunes.txt
STEPS ?= 4000

all: maestro.hex

tools:
	docker build -t maestro-tools tools

build:
	mkdir -p build

build/maestro.elf: maestro.c | build
	$(IN) $(CC) -o $@ $<

# The same with the multiplication in plain C, to prove the two are one.
build/plain.elf: maestro.c | build
	$(IN) $(CC) -DPLAIN -o $@ $<

maestro.hex: build/maestro.elf
	$(IN) avr-objcopy -O ihex -R .eeprom $< $@

build/run_simavr: tests/run_simavr.c | build
	$(IN) gcc -O2 -Wall -o $@ $< -lsimavr -lelf

prove: maestro.hex build/plain.elf build/run_simavr
	$(IN) python3 tests/prove.py

taste:
	$(IN) python3 tests/taste.py

numbers: prove
	$(IN) python3 tools/measure.py

train:
	$(IN) python3 model/train.py --tunes $(TUNES) --steps $(STEPS) --seed 2
	$(IN) python3 model/export.py

.PHONY: all tools prove taste numbers train
