import os
os.environ.setdefault("LG_WD", "/tmp")

import fcntl
import subprocess
import time
import lgpio

# pHAT BEAT APA102 Pins (BCM)
DATA_PIN = 23
CLOCK_PIN = 24
NUM_LEDS = 16
MPD_FIFO = "/tmp/mpd.fifo"
FIFO_PATH = "/tmp/cava_vu.fifo"
CAVA_CONF = os.path.expanduser("~/.config/cava/phatbeat.conf")
F_SETPIPE_SZ = 1031

# Tuning Settings
BRIGHTNESS = 4       # 1 to 31 (4 is bright without blinding)
NOISE_GATE = 20      # 0 to 255 (raise if bottom LEDs flicker during silence)

# 8-Step Rainbow Gradient (Bottom -> Top of each 8-LED bar)
RAINBOW_COLORS = [
    (148, 0, 211),   # 0: Violet
    (0, 0, 255),     # 1: Blue
    (0, 180, 255),   # 2: Cyan
    (0, 255, 80),    # 3: Spring Green
    (120, 255, 0),   # 4: Lime
    (255, 220, 0),   # 5: Yellow
    (255, 100, 0),   # 6: Orange
    (255, 0, 0),     # 7: Red
]

h = lgpio.gpiochip_open(0)
lgpio.gpio_claim_output(h, DATA_PIN)
lgpio.gpio_claim_output(h, CLOCK_PIN)

def write_byte(byte):
    for bit in range(7, -1, -1):
        lgpio.gpio_write(h, DATA_PIN, (byte >> bit) & 1)
        lgpio.gpio_write(h, CLOCK_PIN, 1)
        lgpio.gpio_write(h, CLOCK_PIN, 0)

def show_leds(pixels, brightness=BRIGHTNESS):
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

def shrink_pipe(path, size=4096):
    if os.path.exists(path):
        try:
            tmp_fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            fcntl.fcntl(tmp_fd, F_SETPIPE_SZ, size)
            os.close(tmp_fd)
        except OSError:
            pass

def main():
    if not os.path.exists(FIFO_PATH):
        os.mkfifo(FIFO_PATH)

    shrink_pipe(MPD_FIFO, 4096)
    shrink_pipe(FIFO_PATH, 4096)

    cava_proc = subprocess.Popen(["cava", "-p", CAVA_CONF])
    fd = None

    try:
        fd = os.open(FIFO_PATH, os.O_RDONLY | os.O_NONBLOCK)
        fcntl.fcntl(fd, F_SETPIPE_SZ, 4096)
        last_audio_time = time.time()

        while True:
            try:
                chunk = os.read(fd, 1024)
            except BlockingIOError:
                if time.time() - last_audio_time > 0.3:
                    show_leds([(0, 0, 0)] * NUM_LEDS)
                time.sleep(0.01)
                continue

            if len(chunk) < 2:
                time.sleep(0.01)
                continue

            last_audio_time = time.time()

            left_byte = chunk[-2] if chunk[-2] > NOISE_GATE else 0
            right_byte = chunk[-1] if chunk[-1] > NOISE_GATE else 0

            left_level = int((left_byte / 255.0) * 8)
            right_level = int((right_byte / 255.0) * 8)

            pixels = [(0, 0, 0)] * NUM_LEDS

            # Channel 0 (LEDs 0-7)
            for i in range(left_level):
                pixels[i] = RAINBOW_COLORS[i]

            # Channel 1 (LEDs 8-15 - reversed so both bars grow from the same side)
            for i in range(right_level):
                pixels[15 - i] = RAINBOW_COLORS[i]

            show_leds(pixels)
            time.sleep(0.025)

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
