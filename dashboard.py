"""
Python live dashboard for the ESP32 bioimpedance BENCH prototype.

Install:
    python -m pip install -r requirements.txt

Run:
    python dashboard.py

Select the ESP32 serial port in PORT below (examples: COM5 on Windows,
or /dev/ttyUSB0 or /dev/ttyACM0 on Linux).

This displays measured impedance, baseline-relative change, raw channel
RMS values, and a scrolling trend. The "heatmap" is intentionally omitted:
a meaningful 8-electrode EIT heatmap requires a verified electrode scan
sequence and reconstruction model, neither of which is present in the
selected parts list.
"""

import time
import serial
import serial.tools.list_ports
from collections import deque

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

PORT = "/dev/ttyUSB0"   # Change this to your ESP32 port.
BAUD = 115200
MAX_POINTS = 300

ser = None
times = deque(maxlen=MAX_POINTS)
impedances = deque(maxlen=MAX_POINTS)
deltas = deque(maxlen=MAX_POINTS)
ad620_values = deque(maxlen=MAX_POINTS)
shunt_values = deque(maxlen=MAX_POINTS)

start_time = time.time()
latest = {"z": float("nan"), "delta": float("nan"),
          "ad620": float("nan"), "shunt": float("nan")}

def connect():
    global ser
    try:
        ser = serial.Serial(PORT, BAUD, timeout=0.05)
        time.sleep(2)
        ser.reset_input_buffer()
        print(f"Connected to {PORT}")
    except serial.SerialException as exc:
        print(f"Could not open {PORT}: {exc}")
        print("Available ports:")
        for p in serial.tools.list_ports.comports():
            print(" ", p.device, p.description)
        raise

def read_serial():
    global latest
    if ser is None or not ser.is_open:
        return
    # Drain a few lines so the UI uses the newest available sample.
    for _ in range(20):
        line = ser.readline().decode("utf-8", errors="ignore").strip()
        if not line:
            break
        if not line.startswith("RAW,"):
            continue
        parts = line.split(",")
        if len(parts) != 6:
            continue
        try:
            _, millis, ad_rms, shunt_rms, z, delta = parts
            latest = {
                "z": float(z),
                "delta": float(delta),
                "ad620": float(ad_rms),
                "shunt": float(shunt_rms),
            }
            t = time.time() - start_time
            times.append(t)
            impedances.append(latest["z"])
            deltas.append(latest["delta"])
            ad620_values.append(latest["ad620"])
            shunt_values.append(latest["shunt"])
        except ValueError:
            continue

def set_baseline(event):
    if ser and ser.is_open:
        ser.write(b"b")

connect()

plt.style.use("default")
fig, (ax_z, ax_delta, ax_raw) = plt.subplots(3, 1, figsize=(10, 8))
fig.suptitle("Bioimpedance Bench Monitor — Experimental Prototype")

line_z, = ax_z.plot([], [], label="Impedance (ohm)")
line_delta, = ax_delta.plot([], [], label="Change from baseline (%)")
line_ad, = ax_raw.plot([], [], label="AD620 output RMS (V)")
line_sh, = ax_raw.plot([], [], label="Shunt output RMS (V)")

ax_z.set_ylabel("Ohms")
ax_z.grid(True)
ax_z.legend(loc="upper left")
ax_delta.set_ylabel("ΔZ (%)")
ax_delta.grid(True)
ax_delta.legend(loc="upper left")
ax_raw.set_ylabel("RMS volts")
ax_raw.set_xlabel("Time (s)")
ax_raw.grid(True)
ax_raw.legend(loc="upper left")

status = fig.text(0.10, 0.01, "Press 'b' in the ESP32 serial monitor or dashboard button to reset baseline.")
button_ax = fig.add_axes([0.78, 0.015, 0.16, 0.05])
from matplotlib.widgets import Button
baseline_button = Button(button_ax, "Set baseline")
baseline_button.on_clicked(set_baseline)

def update(_frame):
    read_serial()
    if not times:
        status.set_text("Waiting for ESP32 data...")
        return line_z, line_delta, line_ad, line_sh, status

    x = list(times)
    line_z.set_data(x, list(impedances))
    line_delta.set_data(x, list(deltas))
    line_ad.set_data(x, list(ad620_values))
    line_sh.set_data(x, list(shunt_values))

    for ax in (ax_z, ax_delta, ax_raw):
        ax.relim()
        ax.autoscale_view()

    status.set_text(
        f"Z: {latest['z']:.2f} ohm | ΔZ: {latest['delta']:.2f}% | "
        f"AD620 RMS: {latest['ad620']:.4f} V | Shunt RMS: {latest['shunt']:.4f} V"
    )
    return line_z, line_delta, line_ad, line_sh, status

ani = FuncAnimation(fig, update, interval=200, blit=False, cache_frame_data=False)
plt.tight_layout(rect=[0, 0.07, 1, 0.95])
plt.show()

if ser and ser.is_open:
    ser.close()
