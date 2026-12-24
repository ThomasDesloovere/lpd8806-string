# LPD8806 6-Channel LED String — ESPHome controller

ESPHome firmware for **10 × LPD8806 drivers with one 6-channel (6-in-1) LED per
driver** (assumed **RGBWYUV / RGBWA+UV**: R, G, B, W, Y/amber, UV). It runs on
either a **LOLIN S2 Mini (ESP32-S2)** or a **WEMOS/LOLIN D1 mini (ESP8266)** —
pick the YAML file that matches the board you have.

> **Status:** both board configs validate and compile with **ESPHome 2026.12.2**
> (S2 Mini on ESP-IDF, D1 mini on ESP8266 Arduino); **not yet run on physical
> hardware** in this repo. See [Verification](#verification).
>
> **Channel meaning:** this project treats the six channels per LED as
> `R, G, B, W, Y (amber/yellow), U (UV)`. If your LED's sixth die is not UV or
> your fifth is not amber/yellow, tell me the exact die list and I’ll rename
> /remap it. Physical channel order is configurable with `channel_order`.

## What you get

- **One Home Assistant light (`LED String`)** with colour wheel, white channel
  (the dedicated W emitter), brightness, transitions and **15 effects** across
  the 10 LEDs.
- **Amber Yellow Level** and **UV Level** sliders for the 5th and 6th emitters
  (applied globals, scaled by master brightness; six-channel effects can drive
  Y/UV per LED).
- **Firmware current limiter across all six channels** (RGBW + Y + UV), unlike
  ESPHome’s built-in four-channel `power_estimation`.
- **Channel ID diagnostic effect** that steps R → G → B → W → Y → UV so you can
  verify `channel_order` against your LED wiring.
- Buttons (Next Effect, Previous Effect, All Off), estimated LED current/power
  sensors, Wi-Fi signal, uptime and status.
- Wi-Fi fallback AP + captive portal, encrypted API, encrypted ESPHome OTA.
- Power-budget calculator for your exact LED count and PSU.

No FastLED or Arduino is needed on the S2 Mini: the driver is a small local
ESPHome external component that uses ESPHome’s SPI bus (ESP-IDF or Arduino).

## The hardware this targets

| Item | Assumption / default |
|---|---|
| LEDs | **10 × 6-channel 6-in-1 LEDs** (assumed RGBWYUV), one per LPD8806 driver |
| Drivers | **10 × LPD8806** in a chain, 6 constant-current outputs each (60 channels total) |
| MCU (choose one) | **LOLIN S2 Mini** (`lpd8806-string-s2mini.yaml`) **or WEMOS/LOLIN D1 mini** (`lpd8806-string-d1mini.yaml`) |
| Logic level | Both boards are 3.3 V; 74AHCT125 at 5 V shifts data/clock to 5 V |
| LED supply | **5 V / 3 A** PSU, **2 A** fuse on the 5 V feed |
| Decoupling | 100 nF + 10 µF at **each** LPD8806 VCC/GND, 1000 µF at the string input |
| Firmware cap | `max_current_ma: 2000` (all six channels, LED-only) |
| Data format | Clocked SPI mode 0, 2 MHz, 6 bytes per driver, 7-bit PWM per channel |

### Pinout per board

| Board | Data → 74AHCT125 `1A` | Clock → 74AHCT125 `2A` | 5 V in | USB / flashing |
|---|---|---|---|---|
| **LOLIN S2 Mini** (ESP32-S2) | **IO11** (`GPIO11`, default MOSI) | **IO7** (`GPIO7`, default SCK) | `5V` / `VBUS` pin | Native USB-C (USB CDC logs). Unplug USB before feeding the 5 V pin. |
| **D1 mini** (ESP8266) | **D7** (`GPIO13`, hardware MOSI) | **D5** (`GPIO14`, hardware SCLK) | `5V` pin | CH340 USB-serial. Unplug USB before feeding the 5 V pin. |

Both boards: `74AHCT125 1Y` → 100 Ω → first LPD8806 `SDI` (strip `DI`), `2Y` →
100 Ω → first LPD8806 `SCLK1` (strip `CI`), `VCC` pin 14 → +5 V rail, `GND` pin 7
→ common ground, all `OE#` pins (1, 4, 10, 13) → GND, unused inputs `3A` (9) and
`4A` (12) → GND. The LEDs must be wired **common-anode** to +5 V with their
cathodes on `OUT1..OUT6` (LPD8806 sinks current). See [`docs/wiring.md`](docs/wiring.md)
and the diagram:

![Wiring diagram](docs/wiring.svg)

> **Not a normal RGB strip:** a standard LPD8806 strip puts two RGB LEDs (2 × 3
> channels) on each driver. Your setup puts **one 6-channel LED on all six
> outputs** of each driver — the firmware in this project is built for that.

## Why a custom component?

An LPD8806 always consumes **6 bytes per driver** (`OUT1..OUT6`). With one
6-channel LED per driver, that is 10 pixels × 6 channels = 60 channels. ESPHome’s
stock addressable light model (`AddressableLight` / `Color`) carries at most
**four** channels (RGBW) per pixel, and FastLED supports only 3 bytes per pixel
for LPD8806. So [`esphome/components/lpd8806_hex/`](esphome/components/lpd8806_hex/)
adds a purpose-built platform that:

1. Presents **10 addressable RGBW pixels** to ESPHome/Home Assistant (all 15
   effects, normal colour and white control, transitions, restore state).
2. Keeps **Y (amber/yellow) and UV** as extra per-LED channels:
   - two global number entities give a uniform Y/UV wash for manual/native
     effects;
   - custom effects can set per-pixel Y/UV with
     `esphome::lpd8806_hex::set_extra(it, index, y, uv)`.
3. Applies gamma + master brightness to all six channels, enforces
   `max_current_ma` across all 60 channels before every frame, maps semantic
   channels to physical `OUT1..OUT6` using `channel_order`, and sends 6 bytes per
   LED over SPI followed by latch zero bytes.

The component uses only ESPHome’s public `AddressableLight`, `Number` and `SPI`
APIs and was compiled for both ESP32-S2 (ESP-IDF) and ESP8266 (Arduino).

## Quick start

Requirements: **ESPHome 2026.12 or newer**, Python 3 for the helper script, and
the external component already included in this repo (no download needed).

```sh
# 1. Install ESPHome (skip if you use the Home Assistant add-on / existing env)
python3 -m venv .venv && . .venv/bin/activate
pip install -U "esphome>=2026.12.0"

# 2. Create secrets
cd esphome
cp secrets.example.yaml secrets.yaml
python3 -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
#    Paste the key into secrets.yaml as api_encryption_key, and set Wi-Fi credentials.

# 3. Pick the file for the board you have:
#    LOLIN S2 Mini (ESP32-S2):
esphome config lpd8806-string-s2mini.yaml
esphome run lpd8806-string-s2mini.yaml
#    WEMOS/LOLIN D1 mini (ESP8266):
# esphome config lpd8806-string-d1mini.yaml
# esphome run lpd8806-string-d1mini.yaml
```

- **S2 Mini:** connect USB-C; select the `/dev/ttyACM*` (Linux/macOS) or `COMx`
  port. Logs use USB CDC (`logger.hardware_uart: USB_CDC`). If esptool cannot
  connect automatically, hold **0/BOOT**, tap **RST**, then release and retry.
- **D1 mini:** connect USB; install the CH340 driver if needed; select
  `/dev/ttyUSB*` or the COM port. `restore_from_flash: true` is set so light
  state and the Amber/UV sliders survive a power cycle.
- **Do not connect the external 5 V rail to the board while USB is plugged in.**
  Flash over USB, unplug it, then power the board from the fused 5 V rail (or
  keep USB for bench tests and power only the LEDs from the PSU with common
  ground).
- **Both configs use `name: lpd8806-string`.** Flash whichever board you are
  using; don’t run both on the same network with that name at once (change
  `name`/`friendly_name` if you want both online).

Home Assistant normally discovers the device automatically. Add it under
**Settings → Devices & services → ESPHome** with the API key from `secrets.yaml`.
If Wi-Fi fails, join the fallback AP **`lpd8806-string Fallback`** (password in
`secrets.yaml`) and use the captive portal. OTA updates use the same API key via
encrypted ESPHome OTA (`esphome run ...` from `esphome/`).

## Configure it for your build

All user settings are `substitutions:` at the top of the board file
([S2 Mini](esphome/lpd8806-string-s2mini.yaml) / [D1 mini](esphome/lpd8806-string-d1mini.yaml)):

| Substitution | S2 Mini default | D1 mini default | Meaning |
|---|---|---|---|
| `name` | `lpd8806-string` | `lpd8806-string` | Hostname / mDNS name (lowercase, no spaces). |
| `friendly_name` | `LPD8806 Hex String` | `LPD8806 Hex String` | Display name in Home Assistant. |
| `num_leds` | `"10"` | `"10"` | Number of 6-channel LEDs (= number of LPD8806 drivers). |
| `data_pin` | `GPIO11` | `GPIO13` | ESP32-S2 GPIO11 (IO11) / ESP8266 GPIO13 (D7) → 74AHCT125 `1A`. |
| `clock_pin` | `GPIO7` | `GPIO14` | ESP32-S2 GPIO7 (IO7) / ESP8266 GPIO14 (D5) → 74AHCT125 `2A`. |
| `data_rate` | `2MHz` | `2MHz` | Lower to `1MHz`/`500kHz` if data is unreliable on long wires. |
| `channel_order` | `RGBWYU` | `RGBWYU` | Semantic → physical mapping for `OUT1..OUT6` (see below). |
| `ma_per_channel` | `"18.0"` | `"18.0"` | Current model per channel; measure and calibrate. |
| `idle_ma_per_led` | `"1.0"` | `"1.0"` | Idle estimate per LED. |
| `max_current_ma` | `"2000"` | `"2000"` | LED-only cap across all six channels. |

Shared entities, effects and the component config live in
[`esphome/packages/common.yaml`](esphome/packages/common.yaml). Board files add
the MCU platform, logger and pins, and include `packages/common.yaml`.

### Channel order — verify with “Channel ID”

`channel_order` lists what is physically connected to LPD8806 outputs
**OUT1, OUT2, OUT3, OUT4, OUT5, OUT6**, in that order. Letters:
`R`=red, `G`=green, `B`=blue, `W`=white, `Y`=yellow/amber, `U`=UV. The default
`RGBWYU` assumes OUT1=R, OUT2=G, OUT3=B, OUT4=W, OUT5=Y, OUT6=UV.

1. Flash with `channel_order: RGBWYU`.
2. Turn the light on and select the **Channel ID** effect. It cycles through six
   1.2 s slots, 0.9 s on + 0.3 s gap per slot, in this order:
   **R, G, B, W, Y, UV**.
3. Note which emitter actually lights in each slot. Example: if slot “R” lights
   the green die and slot “G” lights the red die, the LED board is wired
   OUT1=G, OUT2=R — so write `channel_order: GRBWYU`.
4. UV is faint or nearly invisible to the eye. Verify it with a phone camera
   (many show violet) or a fluorescent/white paper target, and don’t stare into
   the emitter.

If the LEDs are wired OUT1..OUT6 = R, G, B, W, Y, UV, no change is needed. The
semantic fifth/sixth channels are treated as amber/yellow and UV; if your LED
uses different dies, tell me their names/order and I’ll adjust presets/labels.

### Power budget

| Item | Default (10 LEDs) |
|---|---:|
| Channels | 10 × 6 = **60** |
| Estimated strip draw, all channels full (`6 × 18 mA + 1 mA` per LED) | **1.09 A** |
| Spec-maximum strip draw (`20 mA/channel`) | 1.20 A |
| MCU budget (S2 Mini or D1 mini + Wi-Fi) | 0.50 A |
| Worst-case total | 1.70 A |
| Recommended PSU (≥ 25 % headroom) | **5 V / 3 A** |
| Fuse on the 5 V feed | **2 A** |
| Firmware LED cap (`max_current_ma`) | **2000 mA** |
| Default full white at 100 % brightness | ~1.09 A (below the cap; not clipped) |

The 2 A fuse protects the 5 V feed and is below the 3 A PSU rating. The firmware
cap of 2 A leaves 0.5 A for the MCU inside the 3 A supply.

Use the calculator for other LED counts or PSUs:

```sh
python3 tools/power_budget.py                     # 10 LEDs, default PSU 3 A
python3 tools/power_budget.py --leds 20 --psu-amps 5
python3 tools/power_budget.py --leds 10 --yaml    # paste-ready substitutions
python3 tools/power_budget.py --table
```

| LEDs | LPD8806 ICs | Est. strip full white | Worst case incl. MCU | PSU (≥25% headroom) | Fuse | Firmware cap |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0.11 A | 0.62 A | 5 V / 2 A | 1 A | 1.00 A |
| 5 | 5 | 0.55 A | 1.10 A | 5 V / 2 A | 1.5 A | 1.00 A |
| 10 | 10 | 1.09 A | 1.70 A | 5 V / 3 A | 2 A | 2.00 A |
| 20 | 20 | 2.18 A | 2.90 A | 5 V / 4 A | 4 A | 3.00 A |
| 30 | 30 | 3.27 A | 4.10 A | 5 V / 6 A | 5 A | 4.00 A |

If you give the script a smaller PSU than it recommends, it lowers the firmware
cap so the LEDs stay inside the PSU budget and warns you that full white will be
dimmed automatically. The script also flags fuses above the PSU rating and
recommends power injection (about every 20 six-channel LEDs; both ends on longer
runs). If a 30-LED run has to stay on one feed, use thick wire and verify there
is no colour shift at the far end.

> **High-power LED warning:** many 6-in-1 stage LEDs are rated at 1 W or more
> **per die** and need 300–700 mA per channel. An LPD8806 in its default
> constant-current mode only sinks **18 mA per channel** (≈ 1/20 of that). The
> LEDs will light, but not at full power. Use the LPD8806 in external-driver
> mode with suitable transistor/MOSFET drivers (or a different constant-current
> driver) if you need the LED’s rated current; this project only changes the
> firmware, not the hardware current. Also check that your LEDs are common-anode
> and that `PMODE` on each LPD8806 is high or floating (six independent outputs);
> `PMODE = 0` pairs OUT1/OUT2, OUT3/OUT4 and OUT5/OUT6.

## Home Assistant entities

| Entity | Type | Notes |
|---|---|---|
| LED String | Light (RGBW) | Colour wheel + white slider + brightness + 15 effects. Boots OFF; restores colour/brightness/effect; first turn-on runs **Aurora**. |
| Amber Yellow Level | Number 0–100 % | Global intensity of the Y/amber emitter for manual mode and native/RGBW effects. Scaled by master brightness/gamma. Persisted. |
| UV Level | Number 0–100 % | Same for the UV emitter. Persisted. |
| Next Effect / Previous Effect / All Off | Buttons | Cycle effects (turns the light on) / turn all channels off. |
| Estimated LED Current | Sensor (mA) | Last transmitted frame, all six channels + idle, after limiting. |
| Estimated LED Power | Sensor (W) | LED estimate only at nominal 5.0 V; excludes MCU and PSU losses. |
| WiFi Signal / Uptime / Status | Diagnostics | Standard connectivity entities. |

Turning the main light off turns **all** channels off (including Y/UV sliders).
The Amber/UV sliders stay at their stored values for the next turn-on.

### Effects

| Effect | Type | Y/UV behaviour | Description |
|---|---|---|---|
| Aurora | RGBW lambda | Global sliders add | Default first-run effect: slow teal/violet/green curtains. |
| Rainbow | native `addressable_rainbow` | Global sliders add | One colour wheel across the 10 LEDs. |
| Holiday Wipe | native `addressable_color_wipe` | Global sliders add | Red/green/gold gradient wipe with a dark gap. |
| Scanner | native `addressable_scan` | Global sliders add | 2-LED scanner in the active RGBW colour. |
| Fireworks | native `addressable_fireworks` | Global sliders add | Random-colour spark showers fading out. |
| Starfield | native `addressable_random_twinkle` | Global sliders add | Sparse multicolour twinkle. |
| Theater Chase | RGBW lambda | Global sliders add | Classic 1-in-3 marquee in the active RGBW colour. |
| Comet | RGBW lambda | Global sliders add | Bright head + fading tail in the active RGBW colour. |
| Candy Cane | RGBW lambda | Global sliders add | Red / warm-white bands (uses W + RGB). |
| Golden Hour | 6-channel lambda | Drives Y per LED | Warm amber/yellow waves using the dedicated Y emitter. |
| UV Wave | 6-channel lambda | Drives UV per LED | Blacklight curtains on UV + faint violet-blue glow. |
| Hex Wave | 6-channel lambda | Drives Y + UV per LED | All six emitters moving in different sine phases. |
| Ember | 6-channel lambda | Drives Y per LED (UV=0) | Warm rolling flames with W glints. |
| Full Load | 6-channel lambda | All channels at 100 % | Burn-in / current-measurement test: RGBW + Y + UV all full (cap still applies). |
| Channel ID | 6-channel lambda | Drives Y + UV per LED | Diagnostic: cycles R → G → B → W → Y → UV. |

When a 6-channel effect runs it supplies Y/UV per pixel and the global Amber/UV
sliders are ignored; switching back to manual mode, a native effect or an RGBW
effect restores the global sliders. `initial_state.effect` is set to **Aurora**
(restore state keeps whatever effect was last active, but always boots OFF).

## Project layout

```
lpd8806-string/
├── README.md
├── LICENSE
├── Makefile
├── esphome/
│   ├── lpd8806-string-s2mini.yaml   # LOLIN S2 Mini (ESP32-S2), ESP-IDF
│   ├── lpd8806-string-d1mini.yaml   # WEMOS/LOLIN D1 mini (ESP8266), Arduino
│   ├── packages/common.yaml         # shared light, numbers, effects, sensors, buttons
│   ├── components/lpd8806_hex/      # local external component (Python + C++)
│   │   ├── __init__.py
│   │   ├── light.py                 # platform schema + codegen
│   │   ├── lpd8806_hex.h
│   │   └── lpd8806_hex.cpp          # SPI frame encoding, 6-channel current limiter
│   ├── secrets.example.yaml         # copy to secrets.yaml (git-ignored)
│   └── .gitignore
├── docs/
│   ├── wiring.svg                   # wiring & power diagram (both boards)
│   └── wiring.md                    # BOM, pinouts, 6-channel wiring, bring-up, troubleshooting
└── tools/
    ├── power_budget.py              # current / PSU / fuse / firmware-cap calculator
    └── test_power_budget.py         # stdlib unittest suite (10 tests)
```

Convenience targets (override `BOARD=s2mini` or `d1mini`, default `s2mini`):

```sh
make check BOARD=s2mini        # esphome config lpd8806-string-s2mini.yaml
make check BOARD=d1mini        # esphome config lpd8806-string-d1mini.yaml
make compile BOARD=s2mini
make run BOARD=s2mini          # flash + logs (use d1mini for the D1 mini)
make test                      # 10 power-budget tests
make table                     # Markdown budget table
```

## Verification

Performed in this workspace (December 2026, ESPHome 2026.12.2):

- **S2 Mini config** (`lpd8806-string-s2mini.yaml`): `esphome config` valid, no
  warnings; `esphome compile` **succeeded** for `lolin_s2_mini` / ESP32-S2 on
  ESP-IDF 6.1.1:
  - Flash: **46.7 %** of the OTA app partition (857,234 / 1,835,008 bytes;
    ~0.86 MB image)
  - Static RAM: **70.4 %** (121,182 / 172,032 bytes) — ESP-IDF Wi-Fi builds have
    less heap headroom than Arduino/ESP8266; monitor free heap in the logs on
    first hardware boot.
- **D1 mini config** (`lpd8806-string-d1mini.yaml`): `esphome config` valid, no
  warnings; `esphome compile` **succeeded** for `d1_mini` / ESP8266 Arduino
  3.1.2-esphome.5:
  - Flash: **42.7 %** (445,816 / 1,044,464 bytes)
  - Static RAM: **38.9 %** (31,844 / 81,920 bytes)
- Generated `main.cpp` inspected for both: `Lpd8806HexLight(10)`,
  `set_channel_order(0,1,2,3,4,5)` (RGBWYU), 2 MHz SPI, 18 mA/channel, 1 mA idle,
  2000 mA cap, number callbacks and the custom lambda helpers all compiled.
- `python3 -m unittest discover -s tools`: **10 tests pass**.

**Not verified on hardware:** no S2 Mini, D1 mini, LPD8806 board or 6-in-1 LED is
attached to this workspace, so LED output, actual channel order, UV emission,
power draw, thermal behaviour, runtime heap and USB flashing are unverified.
Treat the first power-up as bring-up and follow
[`docs/wiring.md` §5](docs/wiring.md#5-bring-up-procedure).

## Limitations and notes

- **Board choice:** the two tested targets are **LOLIN S2 Mini (ESP32-S2)** and
  **WEMOS/LOLIN D1 mini (ESP8266)**. For another ESP32/ESP8266 board, add a YAML
  with its `esp32:`/`esp8266:` block, logger and safe pins, keeping
  `packages/common.yaml`. The custom component currently supports ESP32 and
  ESP8266 via ESPHome’s `spi` component (not RP2040/etc.). Note the “D1 mini” is
  an **ESP8266**, not an ESP32; an ESP32 “D1 mini”-style board is a different
  target and would need its own board block/pins.
- **S2 Mini RAM:** static DRAM is at 70.4 % with ESP-IDF. If you see low-heap
  warnings and do not need the fallback AP, you can drop `captive_portal` and the
  `wifi.ap` block; a local `web_server` is not included by default (it added
  ~46 KB flash and some runtime heap; add it if you want a browser UI). The D1
  mini build has much more headroom.
- **UV safety:** UV emitters in 6-in-1 LEDs are typically 395–405 nm and can be
  intense at close range. Don’t look directly into them, keep them away from
  eyes/skin for prolonged periods, and use them behind a diffuser or shield.
- **7-bit PWM:** LPD8806 has 128 levels per channel; slow fades can show slight
  steps. This is a hardware limit.
- **White balance / colour calibration:** no `color_correct` is exposed; gamma
  is 2.8. Change the `gamma_correct` or edit the component if you need
  per-channel calibration.
- **No web UI by default:** control is via Home Assistant/API, the physical
  buttons/automations, or logs. To add the optional local browser UI, add:
  ```yaml
  web_server:
    port: 80
    version: 3
    local: true
    ota: false       # keep the plaintext /update endpoint disabled
  ```
  It is unauthenticated HTTP on your LAN; don’t expose it to the internet.
- **License:** MIT (see [`LICENSE`](LICENSE)).

## Sources and further reading

- [LPD8803/LPD8806 datasheet (English)](https://cdn-shop.adafruit.com/datasheets/lpd8806+english.pdf) —
  six constant-current outputs, 18 mA default, VCC 3.3–5.5 V, 20 MHz clock,
  `PMODE` (independent vs paired outputs), `OMODE`.
- [Adafruit LPD8806 strip guide](https://learn.adafruit.com/digital-led-strip?view=all) —
  protocol details, SPI mode 0, timing, wire colours and input-end warnings.
- [Adafruit LPD8806 library](https://github.com/adafruit/LPD8806) — data order per
  chip, latch/reset zero bytes, SPI mode 0 at 2 MHz.
- [ESPHome SPI bus](https://esphome.io/components/spi/) and
  [Light component](https://esphome.io/components/light/) documentation —
  `SPIDevice`, `AddressableLight`, effects and colour modes.
- [WEMOS LOLIN S2 Mini](https://www.wemos.cc/en/latest/s2/s2_mini.html) and
  [D1 mini](https://www.wemos.cc/en/latest/d1/d1_mini.html) product pages;
  [LOLIN S2 Mini pinout](https://chiptron.eu/pinouts/lolin-s2-mini-pinout) and
  [Arduino S2 Mini pins](https://github.com/espressif/arduino-esp32/blob/master/variants/lolin_s2_mini/pins_arduino.h).
- [6-in-1 RGBWYUV LED example product listing](https://www.aliexpress.com/item/1005002605090921.html)
  and [RGBWA+UV stage LED documentation](https://www.blizzardpro.com/products/lb-hex-unplugged)
  for the six-channel die naming convention.
