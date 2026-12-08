import os
os.environ.setdefault("LG_WD", "/tmp")

import subprocess
import time
import lgpio

# pHAT BEAT APA102 Pins (BCM)
DATA_PIN = 23
CLOCK_PIN = 24
NUM_LEDS = 16
FIFO_PATH = "/tmp/cava_vu.fifo"
CAVA_CONF = os.path.expanduser("~/.config/cava/phatbeat.conf")

h = lgpio.gpiochip_open(0)
lgpio.gpio_claim_output(h, DATA_PIN)
lgpio.gpio_claim_output(h, CLOCK_PIN)

def write_byte(byte):
    for bit in range(7, -1, -1):
        lgpio.gpio_write(h, DATA_PIN, (byte >> bit) & 1)
        lgpio.gpio_write(h, CLOCK_PIN, 1)
        lgpio.gpio_write(h, CLOCK_PIN, 0)

def show_leds(pixels, brightness=4):
    for _ in range(4):
        write_byte(0x00)
    header = 0xE0 | (brightness & 0x1F)
    for r, g, b in pixels:
        write_byte(header)
        write_byte(b)
        write_byte(g)
        write_byte(r)
    for _ in range(4):
        write_byte(0xFF)

def get_vu_color(index):
    if index < 4:
        return (0, 255, 0)      # Green
    elif index < 6:
        return (255, 180, 0)    # Yellow/Amber
    else:
        return (255, 0, 0)      # Red

def main():
    if not os.path.exists(FIFO_PATH):
        os.mkfifo(FIFO_PATH)

    cava_proc = subprocess.Popen(["cava", "-p", CAVA_CONF])
    fd = None

    try:
        fd = os.open(FIFO_PATH, os.O_RDONLY | os.O_NONBLOCK)
last_audio_time = time.time()
        last_levels = (-1, -1)

        while True:
            try:
                chunk = os.read(fd, 1024)
            except BlockingIOError:
                if time.time() - last_audio_time > 0.3 and last_levels != (0, 0):
                    show_leds([(0, 0, 0)] * NUM_LEDS)
                    last_levels = (0, 0)
                time.sleep(0.03)
                continue

            if len(chunk) < 2:
                time.sleep(0.03)
                continue

            last_audio_time = time.time()

            left_byte = chunk[-2] if chunk[-2] > NOISE_GATE else 0
            right_byte = chunk[-1] if chunk[-1] > NOISE_GATE else 0

            left_level = int((left_byte / 255.0) * 8)
            right_level = int((right_byte / 255.0) * 8)

            # Only push SPI data to LEDs if bar levels actually changed
            if (left_level, right_level) != last_levels:
                pixels = [(0, 0, 0)] * NUM_LEDS

                for i in range(left_level):
                    pixels[i] = RAINBOW_COLORS[i]

                for i in range(right_level):
                    pixels[15 - i] = RAINBOW_COLORS[i]

                show_leds(pixels)
                last_levels = (left_level, right_level)

            time.sleep(0.04)  # 25 FPS cap
    except KeyboardInterrupt:
        pass
    finally:
        if fd is not None:
            os.close(fd)
        show_leds([(0, 0, 0)] * NUM_LEDS)
        cava_proc.terminate()
        lgpio.gpiochip_close(h)

if __name__ == "__main__":
    main()
