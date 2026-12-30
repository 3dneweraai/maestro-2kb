// Runs maestro in simavr and prints what it says on its serial port. After it,
// on lines that start with "#", what was measured on the way.
//
//   run_simavr maestro.elf SECONDS KNOB_MILLIVOLTS [ms:what ...]
//
// `what` is a number to type, or more, less, another: a button, held 100 ms.
// Or a key of the keypad and for how long: key4,300 is the fifth, 300 ms.

#include <simavr/avr_adc.h>
#include <simavr/avr_ioport.h>
#include <simavr/avr_uart.h>
#include <simavr/sim_avr.h>
#include <simavr/sim_elf.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static avr_t *avr;
static uint64_t since, longest, total, times;

static void heard(struct avr_irq_t *irq, uint32_t value, void *param) { putchar(value); }

// The light on the board is on while it thinks.
static void light(struct avr_irq_t *irq, uint32_t value, void *param) {
    if (value) {
        since = avr->cycle;
    } else if (since) {
        uint64_t took = avr->cycle - since;
        if (took > longest) longest = took;
        total += took;
        times++;
    }
}

// simavr waits on the clock of the computer while the chip sleeps. Not here.
static void hurry(avr_t *chip, avr_cycle_count_t cycles) { (void)chip, (void)cycles; }

static void pull(const char *pin, int up) {
    uint8_t bit = pin[1] - '0';
    // Told to the port too, which says it again each time the chip writes there.
    static uint8_t mask[4], value[4];
    uint8_t *m = &mask[pin[0] - 'A'], *v = &value[pin[0] - 'A'];
    *m |= 1 << bit;
    *v = (*v & ~(1 << bit)) | up << bit;
    avr_ioport_external_t outside = {.name = pin[0], .mask = *m, .value = *v};
    avr_ioctl(avr, AVR_IOCTL_IOPORT_SET_EXTERNAL(pin[0]), &outside);
    avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ(pin[0]), bit), up);
}

static int key = -1; // the key that is held

// A key joins its row and its column: the column falls when the chip pulls
// that row to ground.
static void rows(struct avr_irq_t *irq, uint32_t direction, void *param) {
    static const char *columns[] = {"D7", "B0", "B2", "B3"};
    if (key >= 0) pull(columns[key % 4], !(direction >> (2 + key / 4) & 1));
}

static void press(const char *what, int is_down) {
    if (!strncmp(what, "key", 3)) {
        key = atoi(what + 3);
        rows(0, 0, 0);
        if (!is_down) key = -1;
    } else {
        pull(!strcmp(what, "more") ? "C1" : !strcmp(what, "less") ? "C2" : "B4", !is_down);
    }
}

int main(int argc, char **argv) {
    static elf_firmware_t firmware;
    if (argc < 4 || elf_read_firmware(argv[1], &firmware)) return 2;
    avr = avr_make_mcu_by_name("atmega328p");
    avr_init(avr);
    firmware.frequency = 16000000;
    avr_load_firmware(avr, &firmware);
    avr->sleep = hurry;
    avr->vcc = avr->avcc = avr->aref = 5000;
    uint32_t flags = 0;
    avr_ioctl(avr, AVR_IOCTL_UART_GET_FLAGS('0'), &flags);
    flags &= ~(AVR_UART_FLAG_STDIO | AVR_UART_FLAG_POLL_SLEEP);
    avr_ioctl(avr, AVR_IOCTL_UART_SET_FLAGS('0'), &flags);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_OUTPUT), heard, 0);
    avr_irq_register_notify(avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('B'), 5), light, 0);
    avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_ADC_GETIRQ, ADC_IRQ_ADC0), atoi(argv[3]));
    // Nobody holds anything: every input is pulled up.
    const char *ups[] = {"B0", "B2", "B3", "B4", "C1", "C2", "D7"};
    for (int n = 0; n < 7; n++) pull(ups[n], 1);
    avr_irq_register_notify(
        avr_io_getirq(avr, AVR_IOCTL_IOPORT_GETIRQ('D'), IOPORT_IRQ_DIRECTION_ALL), rows, 0);

    uint64_t end = strtod(argv[2], 0) * 16e6;
    unsigned deepest = 0x8ff;
    int next = 4, is_down = 0;
    size_t letter = 0;
    uint64_t sent = 0;
    while (avr->cycle < end) {
        int state = avr_run(avr);
        if (state == cpu_Done || state == cpu_Crashed) {
            printf("# it stopped at 0x%x\n", (unsigned)avr->pc);
            return 1;
        }
        unsigned sp = avr->data[R_SPL] | avr->data[R_SPH] << 8;
        if (sp > 0x100 && sp < deepest) deepest = sp;
        if (next >= argc) continue;
        char *what = strchr(argv[next], ':') + 1;
        uint64_t at = strtoull(argv[next], 0, 10) * 16000;
        const char *comma = strchr(what, ',');
        if (avr->cycle < at) continue;
        if (what[0] >= '0' && what[0] <= '9') {
            // One letter each 200 µs, and the end of the line.
            if (avr->cycle < sent + 3200) continue;
            sent = avr->cycle;
            size_t count = strlen(what);
            char c = letter < count ? what[letter] : '\n';
            avr_raise_irq(avr_io_getirq(avr, AVR_IOCTL_UART_GETIRQ('0'), UART_IRQ_INPUT), c);
            if (letter++ == count) {
                letter = 0;
                next++;
            }
        } else if (!is_down) {
            press(what, is_down = 1);
        } else if (avr->cycle >= at + 16000 * (comma ? strtoull(comma + 1, 0, 10) : 100)) {
            press(what, is_down = 0);
            next++;
        }
    }
    unsigned used = firmware.datasize + firmware.bsssize;
    printf("\n# variables %u bytes, stack at most %u, never used %u\n", used, 0x8ff - deepest,
           2048 - used - (0x8ff - deepest));
    printf("# thinking: %llu times, %llu cycles on average, %llu at most\n",
           (unsigned long long)times, (unsigned long long)(times ? total / times : 0),
           (unsigned long long)longest);
    return 0;
}
