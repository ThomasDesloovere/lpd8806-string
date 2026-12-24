# Wiring, power and bring-up

This guide covers the default build: an **ESP32 DevKit V1** driving a **5 V LPD8806
RGB LED string** (60 LEDs) from a **5 V / 6 A** supply. It applies equally to an
integrated LPD8806 strip and to a chain of discrete LPD8806 driver ICs with two
RGB LEDs per driver.

> **Part number note:** `LPD88065` does not match any LED driver in distributor
> searches. This project assumes the part is the **LPD8806** (sometimes written
> with a stray “5” for the 5 V version). If you actually have a different IC,
> check its protocol before wiring.

![Wiring and power diagram](wiring.svg)

*The diagram is logical, not to scale. Connector pin order and wire colours vary
between strips — always go by the pad labels (`DI`, `CI`, `DO`, `CO`, `+5V`,
`GND`) and the arrows printed on the strip.*

## 1. Bill of materials (default 60-LED build)

| Qty | Item | Notes |
|---:|---|---|
| 1 | ESP32 DevKit V1 (ESP32-WROOM-32, 30- or 38-pin) | The default `esp32dev` board target. Other ESP32 boards work with pin changes. |
| 1 | LPD8806 5 V RGB LED string, 60 LEDs | 30 × LPD8806 drivers embedded in the strip (one per 2 LEDs) or 30 discrete drivers + 2 RGB LEDs each. Check for the **input** end (`DI`/`CI`). |
| 1 | 74AHCT125 quad buffer (DIP-14 or SOIC-14) | 3.3 V → 5 V level shifter for data and clock. A ready-made 74AHCT125 breakout is fine. |
| 1 | 5 V / 6 A regulated PSU (30 W) | External supply; see §3 for other LED counts. |
| 1 | 5 A fuse + holder | On the 5 V feed from the PSU. Use a fuse rated at or below the PSU/wire rating. |
| 1 | 1000 µF, ≥10 V low-ESR electrolytic capacitor | Across +5 V and GND at the strip input. |
| 2 | 100 nF ceramic capacitors | One at the strip input, one across the 74AHCT125 supply pins (pin 14 to pin 7). |
| 2 | 100 Ω resistors | Series damping on data (DI) and clock (CI), close to the 74AHCT125 outputs. |
| — | Wire: 18 AWG for 5 V/GND; 22–24 AWG for signals | Silicone wire is easy to work with. Keep signal wires short. |
| — | USB data cable | For flashing and serial logs on the bench only. |

> The 1000 µF capacitor is essential. Hot-plugging a strip that has no bulk
> capacitance can kill the first LPD8806 even when the PSU voltage is correct.
> Always power down before connecting or disconnecting the strip.

## 2. Connections

### 2.1 Logic and signal path

| From | To | Notes |
|---|---|---|
| ESP32 `GPIO23` | 74AHCT125 `1A` (pin 2) | Data, 3.3 V logic. |
| 74AHCT125 `1Y` (pin 3) | 100 Ω resistor `R1` → strip `DI` | 5 V data into the strip **input** end. |
| ESP32 `GPIO18` | 74AHCT125 `2A` (pin 5) | Clock, 3.3 V logic. |
| 74AHCT125 `2Y` (pin 6) | 100 Ω resistor `R2` → strip `CI` | 5 V clock into the strip **input** end. |
| 74AHCT125 `VCC` (pin 14) | +5 V rail | Add 100 nF from pin 14 to pin 7, close to the IC. |
| 74AHCT125 `GND` (pin 7) | Common GND | |
| 74AHCT125 `1OE#`, `2OE#`, `3OE#`, `4OE#` (pins 1, 4, 10, 13) | GND | Output enables are active-low; tie all four low. |
| 74AHCT125 `3A` (pin 9), `4A` (pin 12) | GND | Unused inputs must not float. Leave outputs `3Y` (pin 8) and `4Y` (pin 11) unconnected. |

`GPIO23`/`GPIO18` are the ESP32 VSPI pins and are free on a standard devkit.
They are set in the YAML substitutions `data_pin` and `clock_pin`.

### 2.2 Power path

| From | To | Notes |
|---|---|---|
| PSU `+5 V` | Fuse `F1` (5 A) | Fuse close to the PSU. |
| After fuse | 5 V rail | Feeds the strip `+5V`, 74AHCT125 `VCC`, and the ESP32 `5V` pin. |
| PSU `GND` | Common GND rail | Feeds ESP32 `GND`, 74AHCT125 `GND`, strip `GND`. |
| 5 V rail / GND rail at strip input | 1000 µF capacitor | Watch polarity: stripe/negative to GND. Add 100 nF in parallel. |

**The grounds must be common.** Whether the ESP32 is powered from the same 5 V
supply or from USB, the ESP32, 74AHCT125, strip and PSU must share GND.

**Powering the ESP32.**

- **Bench/flashing:** connect the ESP32 by USB only. Power the strip from the
  external 5 V PSU. Tie PSU GND to an ESP32 GND pin. Do **not** also connect the
  PSU +5 V to the ESP32 `5V` pin while USB is plugged in.
- **Standalone:** unplug USB and feed the ESP32 `5V` pin from the fused 5 V rail
  (common ground). Use the pin labeled `5V`, not `VIN` (on most devkits `VIN`
  feeds the regulator input and drops voltage). Some clone boards lack a
  protection diode between USB VBUS and the 5 V pin, so never connect both at
  once unless the board documentation confirms it is safe.

### 2.3 Why a level shifter?

The LPD8806 accepts a supply `VCC` of 3.3–5.5 V, but its logic input thresholds
scale with `VCC`. At `VCC = 5 V`, the minimum input high voltage is around
0.7 × VDD ≈ 3.5 V, which is above the ESP32’s 3.3 V output. Many strips work
directly at short lengths, but it is out of specification and unreliable with
long wires, temperature changes or different batches.

A **74AHCT125 powered at 5 V** has TTL-compatible inputs (`VIH` ≈ 2.0 V) and
drives full 5 V outputs, so it cleanly bridges 3.3 V logic to a 5 V LPD8806.
Do **not** substitute a BSS138-based “bidirectional I²C level shifter” module:
those are far too slow for a 2 MHz clocked interface.

> Using 74HCT125 (not AHCT) also works, but 74AHCT125 is the common part and is
> faster. 74LVC125A powered at 5 V is **not** suitable (its inputs are not
> 5 V-safe / its thresholds are wrong for this use). Verify the part marking.

### 2.4 Strip input end

LPD8806 data flows one way only: **DI/CI → first driver → DO/CO → next DI/CI**.
Wire to the end labeled `DI`/`CI` (or the input arrows). The other end is
`DO`/`CO` and cannot drive the strip backwards. Factory connectors are sometimes
soldered to the output end — follow the silkscreen and arrows, not the connector.
Pad labels vary; common colour conventions (green wire = DI, yellow = CI) are
not universal.

## 3. Power budget

### 3.1 LPD8806 numbers

- Each **LPD8806** has 6 constant-current outputs and drives **two common-anode
  RGB LEDs** (one RGB LED = 3 channels).
- Nominal constant current is **18 mA per channel** (default, no external
  current-setting resistor). That is ≈ 54 mA per RGB LED at full white.
- Adafruit rates these strips at **120 mA per 2.5 in / 6.2 cm segment** (two
  LEDs at full white) = **60 mA per RGB LED** worst case. Plan the power supply
  around this conservative number.
- Each LED is **7-bit PWM per channel** (128 levels; 21-bit colour per pixel).
  FastLED maps the 8-bit light values down to 7 bits.
- Clock is specified up to **20 MHz**; this project runs at **2 MHz** for margin
  on wires. Data is latched by 64+ clock pulses of zero, which FastLED handles.

### 3.2 Default 60-LED build

| Item | Value |
|---|---:|
| LEDs / LPD8806 drivers | 60 / 30 |
| Estimated strip draw, full white (`3 × 18 mA + 1 mA` per LED) | **3.30 A** |
| Conservative spec draw (`60 mA` per LED) | 3.60 A |
| ESP32 budget | 0.50 A |
| Worst-case total | 4.10 A |
| Recommended PSU (≥ 25 % headroom) | **5 V / 6 A** |
| Fuse on 5 V feed | **5 A** |
| Firmware LED ceiling (`max_current_ma`) | **4000 mA** |
| Power injection | 1 feed at strip input |

The firmware current cap is implemented by ESPHome’s `power_estimation` block.
Before **every** frame — solid colours, fades and all effects — ESPHome estimates
the raw buffer current and scales all channels down uniformly if needed. With
`max_current_ma: 4000`, the LED strip stays at or below ~4 A, leaving the ESP32
and margin inside the 6 A supply. The model uses 18 mA per channel and 1 mA idle
per LED; **measure your strip** and adjust `ma_per_channel` / `idle_ma_per_led`
if you want a tighter budget.

### 3.3 Common strip sizes

Generated with `python3 tools/power_budget.py --table`; the script assumes the
60 mA/LED worst case, 0.5 A ESP32, 25 % PSU headroom, and calculates the cap
using the 18 mA/channel + 1 mA idle model.

| LEDs | LPD8806 ICs | Est. strip full white | Worst case incl. ESP32 | PSU (≥25% headroom) | Fuse | Firmware cap |
|---:|---:|---:|---:|---:|---:|---:|
| 30 | 15 | 1.65 A | 2.30 A | 5 V / 3 A | 3 A | 2.00 A |
| 60 | 30 | 3.30 A | 4.10 A | 5 V / 6 A | 5 A | 4.00 A |
| 120 | 60 | 6.60 A | 7.70 A | 5 V / 10 A | 10 A | 7.50 A |
| 160 | 80 | 8.80 A | 10.10 A | 5 V / 15 A | 12 A | 9.50 A |
| 240 | 120 | 13.20 A | 14.90 A | 5 V / 20 A | 20 A | 14.00 A |
| 300 | 150 | 16.50 A | 18.50 A | 5 V / 30 A | 25 A | 17.00 A |

Use the calculator for your own count and PSU:

```sh
python3 tools/power_budget.py --leds 160 --psu-amps 15
python3 tools/power_budget.py --leds 60 --yaml
```

- 30 LEDs/m × 5 m = 160 LEDs (the classic LPD8806 reel) and 60 LEDs/m × 5 m =
  300 LEDs are both far beyond what one end connection can carry. Distribute
  power.
- If you deliberately use a smaller PSU than recommended, the script reduces the
  firmware cap to keep the total draw within it. Full-white brightness will then
  be limited automatically; that is expected behaviour. A `--psu-amps` value
  below what the strip needs also produces warnings about worst-case draw and
  fuse rating.

### 3.4 Power injection, wire and fuse

- **Do not power the strip through the ESP32 board or a USB cable.** Feed the
  strip from the PSU bus with 18 AWG (or thicker) wire; feed the ESP32 in
  parallel from the same fused rail only when USB is unplugged.
- **Inject power every ~60 LEDs (about 1 m at 60 LEDs/m)** and at **both ends**
  of any run longer than 60 LEDs. Use separate 18 AWG (or thicker) +5 V and GND
  wires from the PSU bus to each injection point. Both ends of a strip can be
  powered; data still enters only at `DI`/`CI`.
- **Fuse the feed.** A 5 A fuse on the 5 V bus protects the wiring and is below
  the 6 A PSU rating for the default build. Never fit a fuse with a higher
  current rating than the PSU or the wire can deliver continuously. If your PSU
  has a lower rating than the recommended fuse, use a smaller PSU fuse or a PSU
  with a built-in current limit.
- **Decoupling:** 1000 µF low-ESR electrolytic + 100 nF at the strip input (and
  at each distant injection point for long runs). Observe capacitor polarity.
- **Do not hot-plug** the strip with the PSU on.
- **PSU voltage:** set/verify 5.0 V under no load. LPD8806 strips must not exceed
  6 V; many LEDs and drivers are damaged by 12 V. Use a regulated 5 V supply
  with a true current rating (avoid “5 V 10 A” marketing labels on tiny adapters
  without checking reviews/teardown; a mean-well-style or reputable LED PSU is
  safer).

## 4. Discrete LPD8806 driver chains

If you are not using an integrated strip but have a string of LPD8806 drivers
and RGB LEDs, the firmware is identical — it only cares about the number of RGB
LEDs (`num_leds`).

- One LPD8806 drives **two RGB LEDs**. Chain **DO → next DI** and **CO → next
  CI**. Data and clock enter only at the first driver.
- Typical channel order is **GRB** (green, red, blue), matching the default
  `rgb_order: GRB`. Change to `RGB`, `BRG`, etc. if your LEDs are wired
  differently.
- Supply **3.3–5.5 V** to LPD8806 `VCC` for 5 V LEDs; the LED anodes connect to
  the 5 V rail as shown in the datasheet. If you are driving higher-voltage LED
  strings from a 12 V rail, the LPD8806 VCC logic supply still stays at 5 V (and
  the 74AHCT125 stays powered from 5 V only). Check the datasheet’s
  external-transistor/higher-voltage configuration before doing this — never
  put 12 V on the ESP32, the 74AHCT125, or the LPD8806 logic pins.
- Add **100 nF + 10 µF decoupling per driver IC**, close to VCC/GND, and 100 Ω
  series resistors at each driver output. Keep clock/data wires short with a
  ground return alongside; LPD8806 regenerates the clock at each stage, so long
  chains are supported (datasheet claims > 2000 pixels).
- Consider a 3.3 V→5 V level shifter at the start of the chain for the same
  reason as above. If the chain is short and all ICs are on one board at 5 V,
  the 74AHCT125 still gives the most reliable margin.
- Firmware `num_leds` must equal the actual RGB LED count. Strip cut lines are
  every 2 LEDs, so even counts are normal; a leftover half-driven IC just leaves
  its second LED unlit. `tools/power_budget.py` warns if the count is odd and
  reports the number of driver ICs for an even count.

## 5. Bring-up procedure

1. **Power off.** Inspect for solder bridges and reversed polarity.
2. **Continuity checks:** PSU +5 V rail to ESP32 `5V`, 74AHCT125 pin 14 and
   strip `+5V`; PSU GND to ESP32 `GND`, 74AHCT125 pin 7 and strip `GND`. Check
   there is **no short** between +5 V and GND. Confirm 74AHCT125 pins 1, 4, 10,
   13 (and 9, 12) go to GND.
3. **Set the PSU to 5.0 V** before connecting the strip (ideally verify with a
   current-limited bench supply or a multimeter). Do not connect the PSU yet.
4. **Flash over USB:** create `secrets.yaml`, run `esphome run
   lpd8806-string.yaml` from `esphome/`, and select the serial port. Confirm the
   device boots and joins Wi-Fi. Unplug USB.
5. **Connect the PSU** with the strip connected at its input end. The light
   should boot OFF; turn it on in Home Assistant or the local web page. First
   turn-on runs **Aurora**.
6. **Check colour order:** set the light to red, then green, then blue. If red
   and green are swapped, change `rgb_order` (try `RGB`, `BRG`, `BGR`) and
   re-flash. LPD8806 strips are usually `GRB`.
7. **Check effects:** try Next Effect / Previous Effect and confirm each one
   animates across the whole strip. Slight 7-bit stepping on very slow fades is
   normal for LPD8806.
8. **Measure current:** set full white at 100 % brightness and measure the 5 V
   current at the PSU. Update `ma_per_channel`, `idle_ma_per_led` and
   `max_current_ma` with `tools/power_budget.py` if your strip differs from the
   model. Confirm the PSU is not overloaded and the 5 V at the far end stays
   reasonable (ideally ≥ 4.6–4.7 V at full white; if not, add injection).
9. **Thermal check:** after 15–30 minutes on a bright effect, check the PSU,
   fuse holder, strip and linear regulator/board temperature. Nothing should be
   too hot to touch.
10. **Only then** consider enclosures or unattended operation. Fuse the feed,
    strain-relieve all wires and keep the PSU ventilated.

## 6. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Nothing lights; status LED/web UI works | Strip wired to `DO`/`CO` end, DI/CI swapped, OE# pins not grounded, no common ground, or 5 V missing at strip | Re-check input end and labels; tie 74AHCT125 OE# pins to GND; verify 5 V and GND at strip pads. |
| Nothing lights; ESP32 not booting/connecting | 5 V pin back-fed while USB connected, PSU current limit/collapse, or GPIO23/18 conflict on a non-devkit board | Unplug USB before feeding 5 V; measure rail; use the default pins or update substitutions. |
| First LED(s) flicker, rest work or show garbage | Clock/data too fast for wiring, missing/faulty level shifter, long unshielded signal wires, no common ground, first driver damaged | Lower `data_rate` to `1MHz` (or `500kHz` for long runs); shorten DI/CI wires with a ground return; verify 74AHCT125 wiring; check input cap; replace strip if first IC was damaged. |
| Random flicker when Wi-Fi transmits or brightness changes | Voltage drop / insufficient PSU, thin wires, missing bulk capacitor, ground bounce | Add/verify 1000 µF at strip input, thicker/shorter power wires, power injection, larger PSU, keep data wires away from power wires. |
| Far end is dimmer or shifts red at full white | 5 V voltage drop along the strip | Inject 5 V/GND at both ends and every ~60 LEDs; use thicker wire. |
| Red and green are swapped | Colour order differs from `GRB` | Change `rgb_order` to `RGB` or `BRG` and re-flash. |
| Colours look dull/stepped on slow fades | LPD8806 has 7-bit PWM per channel (128 steps) | Expected hardware limit. Keep `gamma_correct: 2.8`, avoid very slow single-channel fades, or calibrate with `color_correct`. |
| Brightness drops automatically at full white | Firmware power cap is active (`max_current_ma`) | Check `Estimated LED Current` in HA; use a larger PSU and update `max_current_ma` per `tools/power_budget.py`, or adjust the per-channel mA model after measuring. |
| ESP32 reboots or USB disconnects when lights go bright | Strip is drawing power through the ESP32/USB or PSU is undersized | Power the strip directly from the PSU bus; never through the devkit; use a 6 A PSU for 60 LEDs. |
| Compile error about framework / missing `power_estimation` | Using ESP-IDF or an older ESPHome | Keep `framework: type: arduino` (required by `fastled_spi`); update to ESPHome 2026.12 or newer. |
| Web page unreachable, HA shows offline | Wi-Fi credentials wrong / AP fallback active, or router down (`reboot_timeout: 0s` keeps the show running) | Join `lpd8806-string Fallback` AP and captive portal to fix Wi-Fi, or power-cycle after the network returns. |
| `esphome run` OTA fails | Web server OTA is disabled on purpose; encrypted ESPHome OTA needs the API key from `secrets.yaml` | Run from `esphome/` so `secrets.yaml` is found, keep host and device on the same LAN, or flash over USB. |

## 7. Design notes and sources

- **`fastled_spi` with `chipset: LPD8806`** is ESPHome’s supported LPD8806
  driver. It requires the Arduino framework; `fastled_spi` lists LPD8806 and the
  choices are compiled into FastLED’s `LPD8806Controller`. Data order defaults to
  `GRB` here because FastLED’s examples note “GRB ordering is typical” for
  LPD8806 strips.
- **Protocol:** 2 wires (data + clock), 3 bytes per LED, high bit set on each
  colour byte, 7 data bits per channel, zero-byte latch. FastLED sends latch
  zeros and handles the 7-bit conversion.
- **Power estimation:** ESPHome’s addressable-light `power_estimation` scales
  every frame to `max_current_ma`; the template sensors read
  `get_estimated_current_ma()` after limiting.
- **Sources consulted (December 2026):**
  - [Adafruit LPD8806 32 LED/m strip product page](https://www.adafruit.com/product/306)
    — electrical/mechanical specs, 5 V only, 2 LEDs + 1 LPD8806 per 6.2 cm segment,
    120 mA per segment max, 7-bit PWM, input/output end labels.
  - [Adafruit LPD8806 wiring guide](https://learn.adafruit.com/digital-led-strip/wiring)
    and [power guide](https://learn.adafruit.com/digital-led-strip/power) —
    input-end wiring, 60 mA per LED peak, inject every metre, 1 m ≈ 2 A.
  - [LPD8806 datasheet (English)](https://cdn-shop.adafruit.com/datasheets/lpd8806+english.pdf)
    — 6 constant-current channels, 18 mA default, 3.3–5.5 V VCC, up to 20 MHz
    clock, 2 RGB LEDs per driver, data regeneration and cascading.
  - [ESPHome FastLED light documentation](https://esphome.io/components/light/fastled/)
    — `fastled_spi`, LPD8806 chipset, Arduino-only requirement, `rgb_order`,
    `data_rate`.
  - [ESPHome Light component documentation](https://esphome.io/components/light/)
    — addressable `power_estimation`, `get_estimated_current_ma()`, effects.
  - [FastLED source (`chipsets.h`, `fl/chipsets/lpd880x.h`)](https://github.com/FastLED/FastLED)
    — LPD8806 GRB examples, 12 MHz default, latch padding.
