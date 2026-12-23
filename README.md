# Bioimpedance Bench Acquisition Prototype

## Scope and safety
This package is a **bench-only acquisition prototype** for a resistor phantom.
It is not a medical device, does not detect internal bleeding, and must never
be connected to a person or animal. Do not use it for diagnosis or treatment.

## Selected parts
- ESP32 DevKit V1
- ADS1115 16-bit ADC module
- AD620 instrumentation amplifier
- LM358 dual op-amp (for appropriately designed signal conditioning)
- Eight-electrode resistor phantom (not a person)
- A separately designed, current-limited low-voltage bench excitation source
- A measured shunt resistor for bench-current estimation

## ESP32 ↔ ADS1115 wiring
| ESP32 | ADS1115 |
|---|---|
| 3V3 | VDD |
| GND | GND |
| GPIO 21 | SDA |
| GPIO 22 | SCL |

Set ADS1115 ADDR to GND for address 0x48.

## Analog input allocation
| ADS1115 input | Signal |
|---|---|
| A0 | Conditioned AD620 output, including safe DC bias |
| A1 | Conditioned shunt-voltage output, including safe DC bias |

The analog outputs must remain within 0..3.3 V at all times. The AC waveform
must be biased so its full excursion stays inside those limits. Use suitable
buffering, gain, filtering and protection designed for the actual bench circuit.
Do not connect a raw negative-going AC signal directly to ADS1115.

## Critical circuit gaps
AD620 + LM358 + ADS1115 do not, by themselves, provide:
- an AC excitation/current source,
- verified current limiting and isolation,
- eight-electrode switching,
- a complete EIT acquisition sequence,
- or EIT image reconstruction.

This code reads two already-conditioned bench signals. It does not drive or
switch electrodes. Eight-electrode EIT needs a separately designed and
validated switching network and acquisition protocol. A meaningful spatial
heatmap cannot be generated from a single pair of ADC channels.

## Firmware setup
1. Install Arduino IDE.
2. Install the ESP32 board package.
3. Install the **Adafruit ADS1X15** library.
4. Open `firmware/bioimpedance_bench.ino`.
5. Verify the AD620 gain and shunt value in the source against measured bench
   values. Do not use example values as assumed hardware facts.
6. Upload to ESP32.

## Python setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r dashboard/requirements.txt
```
On Windows, activate with `.venv\\Scripts\\activate`.

Edit `PORT` in `dashboard/dashboard.py`, then run:
```bash
python dashboard/dashboard.py
```

## Serial commands
- Send `b` to set the current impedance estimate as the baseline.
- Data rows use: `RAW,millis,ad620_rms_V,shunt_rms_V,impedance_ohm,delta_percent`.

## Calibration
The impedance estimate uses:
- tissue voltage RMS = AD620 output RMS / AD620 gain
- current RMS = shunt voltage RMS / shunt resistance
- impedance = tissue voltage RMS / current RMS

This assumes the two measured channels represent the same stable periodic
bench signal and that the gain, shunt, filtering, phase relationship and
measurement topology have been validated. The ADS1115 multiplexes channels
rather than sampling them simultaneously, so this is a simplified low-frequency
bench demonstration, not precision bioimpedance instrumentation.
