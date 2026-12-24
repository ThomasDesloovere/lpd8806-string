# LPD8806 RGBWPY 6-Channel LED String — ESPHome controller

ESPHome firmware for **10 × LPD8806 drivers with one 6-channel LED per driver**.
The LEDs are labeled **RGBWPY**:

| Letter | Die | Wavelength / colour |
|---|---|---|
| R | Red | ~630 nm |
| G | Green | ~520 nm |
| B | Blue | ~460 nm |
| W | White | phosphor white |
| P | Purple / UV | ~395 nm (blacklight) |
| Y | Yellow / amber | ~589 nm |

It runs on either a **LOLIN S2 Mini (ESP32-S2)** or a **WEMOS/LOLIN D1 mini
(ESP8266)** — pick the YAML file for the board you have.

> **Status:** both board configs validate and compile with **ESPHome 2026.12.2**
> (S2 Mini on ESP-IDF, D1 mini on ESP8266 Arduino), including an end-to-end
> build that pulls the custom driver from the public GitHub repo. **Not yet run
> on physical hardware** in this repo. See [Verification](#verification).
>
> **GitHub repo (public):** `ThomasDesloovere/lpd8806-string`. ESPHome pulls
> the custom `lpd8806_hex` driver from it on every build — see
> [Build from GitHub](#build-from-github-default).
>
> **Is this a complicated build?** The wiring is simple; the complexity lives in
> the driver code, which is already written and pulled automatically. See
> [Is this a complex build?](#is-this-a-complex-build).

## What you get

- **One Home Assistant light (`LED String`)** with colour wheel, white channel
  (the dedicated W emitter), brightness, transitions and **15 effects** across
  the 10 LEDs.
- **Yellow Amber Level** and **Purple UV Level** sliders for the Y and P
  emitters (applied globally, scaled by master brightness; effects can drive
  P/Y per LED).
- **Firmware current limiter across all six channels** (RGBW + P + Y).
- **Channel ID diagnostic effect**: steps R → G → B → W → P → Y so you can
  verify `channel_order` against your LED/driver boards.
- **Full Load effect**: all six emitters at 100 % for current measurement and
  burn-in (the firmware cap still applies).
- Buttons (Next Effect, Previous Effect, All Off), estimated LED current/power
  sensors, Wi-Fi signal, uptime and status.
- Wi-Fi fallback AP + captive portal, encrypted API, encrypted ESPHome OTA.
- Power-budget calculator for other LED counts and PSUs.

No FastLED or Arduino is needed on the S2 Mini: the driver is a small ESPHome
external component that uses ESPHome’s SPI bus (ESP-IDF or Arduino).

## Is this a complex build?

**The wiring is simple.** For the default build you need:

1. A **5 V / 3 A PSU** through a **2 A fuse** feeding the 10 driver/LED boards
   (5 V and GND, 20 AWG or thicker).
2. **Two signal wires** from the MCU (data + clock) through a **74AHCT125 level
   shifter** (one small 14-pin chip or breakout) to the first LPD8806.
3. The 10 driver boards chained with **two wires per link**:
   `SDO → SDI` and `SCLK0 → SCLK1` (usually labeled `DO→DI`, `CO→CI`).
4. Each 6-in-1 LED's six cathodes wired to that driver's `OUT1..OUT6` and its
   common anode to +5 V. (If your driver + LED boards are already assembled,
   this is done for you.)
5. **Common ground** and decoupling: 1000 µF + 100 nF at the input, 10 µF +
   100 nF per LPD8806. No resistors or transistors are needed for direct drive
   at 18 mA/channel.

**The software build is a normal ESPHome build.** Stock ESPHome addressable
lights only support four channels per pixel (RGBW) and cannot drive 6 bytes per
LPD8806 with full colour semantics, so that logic lives in the local
`lpd8806_hex` component (C++ driver + Python schema). It is pulled from GitHub
and compiled by ESPHome automatically — there is **no separate build step, SDK,
PlatformIO project or extra tool to install**. You edit `secrets.yaml`, pick the
board YAML, and compile/flash. ESPHome does the rest.

- **How long?** Cloning the small driver repo takes about a second. The first
  ESP32/ESP8266 build on a new machine downloads ESPHome's toolchain (a few
  minutes, one time only). After that, a full compile is roughly 1–2 minutes per
  board; YAML-only changes rebuild faster.
- **Why did it take a while to write?** The 6-channel layout (10 pixels × 6
  channels, 4-channel ESPHome buffer + P/Y extras, 6-channel current limiter,
  two MCU targets, diagnostics/effects, docs) was new code rather than a stock
  ESPHome config. That work is done and pushed; your build uses it as-is.
- **Remaining unknowns:** channel order (verify with Channel ID) and whether your
  LEDs are bare high-power dies (see the warning in
  [Power budget](#power-budget)).

## The hardware this targets

| Item | Default / assumption |
|---|---|
| LEDs | **10 × RGBWPY 6-in-1 LEDs**, one per LPD8806 driver (60 channels total) |
| Drivers | **10 × LPD8806** in a chain, six constant-current outputs each (18 mA nominal per channel) |
| MCU (choose one) | **LOLIN S2 Mini** (`lpd8806-string-s2mini.yaml`) **or WEMOS/LOLIN D1 mini** (`lpd8806-string-d1mini.yaml`) |
| Logic level | Both boards are 3.3 V; 74AHCT125 powered at 5 V shifts data/clock to 5 V |
| LED supply | **5 V / 3 A** PSU, **2 A** fuse on the 5 V feed |
| Decoupling | 100 nF + 10 µF at **each** LPD8806 VCC/GND, 1000 µF + 100 nF at the string input |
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
cathodes on `OUT1..OUT6` (LPD8806 sinks current). See
[`docs/wiring.md`](docs/wiring.md) and the diagram:

![Wiring diagram](docs/wiring.svg)

> **Not a normal RGB strip:** a standard LPD8806 strip puts two RGB LEDs (2 × 3
> channels) on each driver. Your setup puts **one RGBWPY 6-channel LED on all
> six outputs** of each driver — this firmware is built for that.

## Why a custom driver? Does it need GitHub?

Yes, the custom **`lpd8806_hex`** driver is required. An LPD8806 always consumes
**6 bytes per driver** (`OUT1..OUT6`), and with one 6-channel LED per driver
that is 10 pixels × 6 channels = 60 channels. ESPHome’s stock addressable light
model (`AddressableLight` / `Color`) carries at most **four** channels (RGBW)
per pixel, and `fastled_spi` maps LPD8806 to only 3 bytes per pixel.

[`esphome/components/lpd8806_hex/`](esphome/components/lpd8806_hex/) adds a
purpose-built platform that:

1. Presents **10 addressable RGBW pixels** to ESPHome/Home Assistant (all 15
   effects, normal colour and white control, transitions, restore state).
2. Keeps **P (purple/UV)** and **Y (yellow/amber)** as extra per-LED channels:
   - two global number entities give a uniform P/Y wash for manual/native
     effects;
   - custom effects can set per-pixel P/Y with
     `esphome::lpd8806_hex::set_extra(it, index, yellow, purple)`.
3. Applies gamma + master brightness to all six channels, enforces
   `max_current_ma` across all 60 channels before every frame, maps semantic
   channels to physical `OUT1..OUT6` using `channel_order`, and sends 6 bytes per
   LED over SPI followed by latch zero bytes.

The component uses only ESPHome’s public `AddressableLight`, `Number` and `SPI`
APIs and was compiled for both ESP32-S2 (ESP-IDF) and ESP8266 (Arduino).

## Build from GitHub (default)

The repo is **public**: <https://github.com/ThomasDesloovere/lpd8806-string>.

Both board YAML files are **complete, self-contained ESPHome configurations** —
you do not need to copy `components/`, `packages/` or any other project file.
The YAML itself tells ESPHome to clone/pull the public repo and load
`esphome/components/lpd8806_hex` from it:

```yaml
external_components:
  - source:
      type: git
      url: https://github.com/ThomasDesloovere/lpd8806-string.git
      ref: main
      path: esphome/components
    components: [lpd8806_hex]
    refresh: always          # fetch the latest driver code on every build
```

**No GitHub account, PAT or token is needed.** ESPHome clones the public repo
over anonymous HTTPS; `secrets.yaml` only holds your Wi-Fi credentials, fallback
AP password and API encryption key.

> **Software build time:** ESPHome pulls the small driver repo in about a second;
> the first-ever ESP32 build on a machine also downloads the ESP-IDF/Arduino
> toolchain (a few minutes, one time). After that, compiling either board takes
> roughly 1–2 minutes, and builds that only change YAML are faster. The custom
> driver is only ~400 lines of C++/Python and needs no separate build step.

### Option A — ESPHome Dashboard (Home Assistant add-on)

1. In the ESPHome Dashboard config directory, create:
   - `lpd8806-string-s2mini.yaml` (**ESP32-S2 S2 Mini**) **or**
     `lpd8806-string-d1mini.yaml` (**ESP8266 D1 mini**) — one complete file from
     this repo's `esphome/` folder,
   - `secrets.yaml` (copy `esphome/secrets.example.yaml`): Wi-Fi credentials,
     `api_encryption_key`, fallback password.
2. Open the board YAML in ESPHome, click **Validate**, then **Install** →
   **Wirelessly** (or plug USB for the first flash).
3. The build log shows ESPHome fetching `https://github.com/ThomasDesloovere/lpd8806-string`
   and compiling `lpd8806_hex` from that checkout. With `refresh: always`, each
   build checks GitHub for the latest `main`.

### Option B — command line on your computer

```sh
git clone https://github.com/ThomasDesloovere/lpd8806-string.git
cd lpd8806-string

python3 -m venv .venv && . .venv/bin/activate
pip install -U "esphome>=2026.12.0"

cd esphome
cp secrets.example.yaml secrets.yaml
# edit secrets.yaml: Wi-Fi, API key, fallback password (no GitHub token needed)
python3 -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"  # API key

# Pick the file for your board:
esphome config lpd8806-string-s2mini.yaml
esphome run lpd8806-string-s2mini.yaml
# or
esphome config lpd8806-string-d1mini.yaml
esphome run lpd8806-string-d1mini.yaml
```

The first build downloads the repo into ESPHome's cache
(`~/.cache/esphome/external_components/...`); because `refresh: always` is set,
later builds re-check `main` and recompile if the driver changed. You can also
delete the cache if you ever need a clean re-pull.

> **Local development only:** if you are editing the driver and want to test it
> before pushing, replace the `external_components:` block in the board YAML
> with:
> ```yaml
> external_components:
>   - source:
>       type: local
>       path: components
>     components: [lpd8806_hex]
> ```
> Run it from this repo's `esphome/` folder (which has `components/`) and push
> your driver changes to `main` before switching back to the GitHub source.
> Builds without internet access will fail at the clone step; no credentials are
> involved (the repo is public).

### Flashing notes

- **S2 Mini:** connect USB-C; select the `/dev/ttyACM*` (Linux/macOS) or `COMx`
  port. Logs use USB CDC (`logger.hardware_uart: USB_CDC`). If esptool cannot
  connect automatically, hold **0/BOOT**, tap **RST**, release **0**, and retry.
- **D1 mini:** connect USB; install the CH340 driver if needed; select
  `/dev/ttyUSB*` or the COM port. `restore_from_flash: true` is set so light
  state and the Yellow/Purple sliders survive a power cycle.
- **Do not connect the external 5 V rail to the board while USB is plugged in.**
  Flash over USB, unplug it, then power the board from the fused 5 V rail (or
  keep USB for bench tests and power only the LEDs from the PSU with common
  ground).
- **Both configs use `name: lpd8806-string`.** Flash whichever board you are
  using; don’t run both on the same network with that name at once (change
  `name`/`friendly_name` if you want both online).
- Home Assistant normally discovers the device automatically. Add it under
  **Settings → Devices & services → ESPHome** with the API key from
  `secrets.yaml`. If Wi-Fi fails, join the fallback AP **`lpd8806-string Fallback`**
  (password in `secrets.yaml`) and use the captive portal. OTA updates use the
  same API key via encrypted ESPHome OTA.

## Configure it for your build

All user settings are `substitutions:` at the top of the board file:
[S2 Mini](esphome/lpd8806-string-s2mini.yaml) / [D1 mini](esphome/lpd8806-string-d1mini.yaml).

| Substitution | S2 Mini default | D1 mini default | Meaning |
|---|---|---|---|
| `name` | `lpd8806-string` | `lpd8806-string` | Hostname / mDNS name (lowercase, no spaces). |
| `friendly_name` | `LPD8806 Hex String` | `LPD8806 Hex String` | Display name in Home Assistant. |
| `num_leds` | `"10"` | `"10"` | Number of 6-channel LEDs (= number of LPD8806 drivers). |
| `data_pin` | `GPIO11` | `GPIO13` | ESP32-S2 IO11 / ESP8266 D7 (GPIO13) → 74AHCT125 `1A`. |
| `clock_pin` | `GPIO7` | `GPIO14` | ESP32-S2 IO7 / ESP8266 D5 (GPIO14) → 74AHCT125 `2A`. |
| `data_rate` | `2MHz` | `2MHz` | Lower to `1MHz`/`500kHz` if data is unreliable on long wires. |
| `channel_order` | `RGBWPY` | `RGBWPY` | Semantic → physical mapping for `OUT1..OUT6` (see below). |
| `ma_per_channel` | `"18.0"` | `"18.0"` | Current model per channel; measure and calibrate. |
| `idle_ma_per_led` | `"1.0"` | `"1.0"` | Idle estimate per LED. |
| `max_current_ma` | `"2000"` | `"2000"` | LED-only cap across all six channels. |

Each board YAML is a complete configuration: substitutions, MCU platform, logger,
ESPHome entities, numbers, effects, sensors, buttons and the GitHub
`external_components` source definition all live in one file. Pick the file for
your board and edit only its top `substitutions:` block.

### Channel order — matches RGBWPY, verify with “Channel ID”

`channel_order` lists what is physically connected to LPD8806 outputs
**OUT1, OUT2, OUT3, OUT4, OUT5, OUT6**, in that order. Letters:
`R`=red, `G`=green, `B`=blue, `W`=white, `P`=purple/UV (395 nm), `Y`=yellow/amber
(589 nm). The default **`RGBWPY`** assumes your PCB follows its label order:
OUT1=R, OUT2=G, OUT3=B, OUT4=W, OUT5=P, OUT6=Y.

1. Flash with `channel_order: RGBWPY`.
2. Turn the light on and select the **Channel ID** effect. It cycles through six
   1.2 s slots, 0.9 s on + 0.3 s gap, in this order:
   **R, G, B, W, P, Y**.
3. Note which emitter actually lights in each slot. Example: if slot “R” lights
   the green die and slot “G” lights the red die, the LED board is wired
   OUT1=G, OUT2=R — so write `channel_order: GRBWPY`.
4. **P** is near-UV and only faintly visible violet. Verify it with a phone
   camera (many show violet) or fluorescent/white paper, and don’t stare into
   the emitter.
5. If your PCB order differs entirely, e.g. OUT1..OUT6 = R,G,B,W,Y,P, use
   `RGBWYP` instead.

If the PCB label order also equals the physical OUT1..OUT6 wiring, no change is
needed. If not, only `channel_order` changes — the sliders and effects still
address P and Y correctly.

### Power budget

> **STOP if your driver board uses MOSFETs / external high-power stages.** The
> table below is **only** for the stock direct-drive case where the LPD8806
> outputs sink 18 mA/channel directly into small LEDs. If the LPD8806 outputs
> drive **MOSFETs** into high-power LEDs, the real LED current is set by that
> power stage and can be **>10 A**. The firmware's `max_current_ma` only scales
> the 7-bit PWM levels and estimates the LPD8806's 18 mA outputs — it **does not
> limit the MOSFET/LED current** and `Estimated LED Current` is not your real
> LED current. Size the 5 V PSU, fuse, wire gauge and distribution for the
> measured full-load current (with ~25 % headroom), keep the rail at **5.0 V
> under load** (4 V is too low and causes brownouts/floating-gate turn-on), and
> do not use the **Full Load** effect on an undersized supply. A >10 A build
> needs roughly a 5 V / 15 A (or larger) PSU, a fuse rated for that load, thick
> feeds/injection and bulk capacitance near the LED boards.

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
| Default full load at 100 % brightness | ~1.09 A (below the cap; not clipped) |

The 2 A fuse protects the 5 V feed and is below the 3 A PSU rating. The firmware
cap of 2 A leaves 0.5 A for the MCU inside the 3 A supply.

```sh
python3 tools/power_budget.py                     # 10 LEDs, default PSU 3 A
python3 tools/power_budget.py --leds 20 --psu-amps 5
python3 tools/power_budget.py --leds 10 --yaml    # paste-ready substitutions
python3 tools/power_budget.py --table
```

| LEDs | LPD8806 ICs | Est. strip full load | Worst case incl. MCU | PSU (≥25% headroom) | Fuse | Firmware cap |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0.11 A | 0.62 A | 5 V / 2 A | 1 A | 1.00 A |
| 5 | 5 | 0.55 A | 1.10 A | 5 V / 2 A | 1.5 A | 1.00 A |
| 10 | 10 | 1.09 A | 1.70 A | 5 V / 3 A | 2 A | 2.00 A |
| 20 | 20 | 2.18 A | 2.90 A | 5 V / 4 A | 4 A | 3.00 A |
| 30 | 30 | 3.27 A | 4.10 A | 5 V / 6 A | 5 A | 4.00 A |

If you give the script a smaller PSU than it recommends, it lowers the firmware
cap so the LEDs stay inside the PSU budget and warns that full brightness will
be dimmed automatically. It also flags fuses above the PSU rating and
recommends power injection (about every 20 six-channel LEDs; both ends on longer
runs).

> **High-power LED warning:** 6-in-1 stage LEDs are often rated at several watts
> **per die** and need hundreds of mA per channel. An LPD8806 in default
> constant-current mode supplies only **18 mA per channel**. The LEDs will light,
> but not at full rated power. Use external drivers (LPD8806 `OMOD=0` mode with
> suitable transistors/MOSFETs, or a different constant-current driver board) if
> you need the full LED rating. Also confirm the LEDs are **common-anode** and
> that `PMODE` on every LPD8806 is high or floating (six independent outputs);
> `PMODE = 0` pairs OUT1/OUT2, OUT3/OUT4 and OUT5/OUT6 and breaks the
> 6-bytes-per-driver layout.

## Home Assistant entities

| Entity | Type | Notes |
|---|---|---|
| LED String | Light (RGBW) | Colour wheel + white slider + brightness + 15 effects. Boots OFF; restores colour/brightness/effect; first turn-on runs **Aurora**. |
| Yellow Amber Level | Number 0–100 % | Global intensity of the Y (yellow/amber) emitter for manual mode and native/RGBW effects. Scaled by master brightness/gamma. Persisted. |
| Purple UV Level | Number 0–100 % | Global intensity of the P (purple/UV, 395 nm) emitter. Scaled the same way. Persisted. |
| Next Effect / Previous Effect / All Off | Buttons | Cycle effects (turns the light on) / turn all channels off. |
| Estimated LED Current | Sensor (mA) | Last transmitted frame, all six channels + idle, after limiting. |
| Estimated LED Power | Sensor (W) | LED estimate only at nominal 5.0 V; excludes MCU and PSU losses. |
| WiFi Signal / Uptime / Status | Diagnostics | Standard connectivity entities. |

Turning the main light off turns **all** channels off (including the P/Y
sliders). The Yellow/Purple sliders stay at their stored values for the next
turn-on.

### Effects

| Effect | Type | P/Y behaviour | Description |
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
| Golden Hour | 6-channel lambda | Drives Y per LED | Warm yellow/amber waves using the dedicated Y emitter. |
| UV Wave | 6-channel lambda | Drives P per LED | Blacklight curtains on the P (purple/UV) emitter + faint violet glow. |
| Hex Wave | 6-channel lambda | Drives Y + P per LED | All six emitters moving in different sine phases. |
| Ember | 6-channel lambda | Drives Y per LED (P=0) | Warm rolling flames with W glints. |
| Full Load | 6-channel lambda | All channels at 100 % | Burn-in / current-measurement test: RGBW + P + Y all full (cap still applies). |
| Channel ID | 6-channel lambda | Drives Y + P per LED | Diagnostic: cycles R → G → B → W → P → Y. |

When a 6-channel effect runs it supplies P/Y per pixel and the global
Yellow/Purple sliders are ignored; switching back to manual mode, a native
effect or an RGBW effect restores the global sliders. `initial_state.effect` is
set to **Aurora** (restore state keeps whatever effect was last active, but
always boots OFF).

## Project layout

```
lpd8806-string/
├── README.md
├── LICENSE
├── Makefile
├── esphome/
│   ├── lpd8806-string-s2mini.yaml   # LOLIN S2 Mini (ESP32-S2), ESP-IDF
│   ├── lpd8806-string-d1mini.yaml   # WEMOS/LOLIN D1 mini (ESP8266), Arduino
│   ├── components/lpd8806_hex/      # driver source (pulled from GitHub at build time)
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
  - Flash: **42.7 %** (445,820 / 1,044,464 bytes)
  - Static RAM: **38.9 %** (31,844 / 81,920 bytes)
- **GitHub source pull:** both configs were rebuilt with `external_components`
  set to `type: git` against the public repo without credentials; ESPHome cloned
  the repo over HTTPS and compiled `lpd8806_hex` from that checkout.
- Generated `main.cpp` inspected: `Lpd8806HexLight(10)`,
  `set_channel_order(0,1,2,3,4,5)` (RGBWPY), 2 MHz SPI, 18 mA/channel, 1 mA idle,
  2000 mA cap, number callbacks and the custom lambda helpers all compiled.
- `python3 -m unittest discover -s tools`: **10 tests pass**.

**Not verified on hardware:** no S2 Mini, D1 mini, LPD8806 board or RGBWPY LED
is attached to this workspace, so LED output, actual channel order, UV emission,
power draw, thermal behaviour, runtime heap and USB flashing are unverified.
Treat the first power-up as bring-up and follow
[`docs/wiring.md` §5](docs/wiring.md#5-bring-up-procedure).

## Limitations and notes

- **Board choice:** the tested targets are **LOLIN S2 Mini (ESP32-S2)** and
  **WEMOS/LOLIN D1 mini (ESP8266)**. The “D1 mini” is an **ESP8266**, not an
  ESP32; an ESP32 board in D1 mini form factor is a different target and needs
  its own board block/pins. The custom component supports ESP32 and ESP8266 via
  ESPHome’s `spi` component.
- **S2 Mini RAM:** static DRAM is at 70.4 % with ESP-IDF. If you see low-heap
  warnings and do not need the fallback AP, drop `captive_portal` and the
  `wifi.ap` block. No local web server is included by default (it added ~46 KB
  flash and some runtime heap). The D1 mini build has much more headroom.
- **UV safety:** the P emitter is violet/near-UV (395 nm class) and can be
  intense at close range. Don’t look directly into it, keep it away from
  eyes/skin for prolonged periods, and use a diffuser/shield.
- **7-bit PWM:** LPD8806 has 128 levels per channel; slow fades can show slight
  steps. This is a hardware limit.
- **Colour calibration:** no `color_correct` is exposed; gamma is 2.8. Edit the
  component if you need per-channel calibration.
- **Optional local web UI:** add to a board file or the common package:
  ```yaml
  web_server:
    port: 80
    version: 3
    local: true
    ota: false       # keep the plaintext /update endpoint disabled
  ```
  It is unauthenticated HTTP on your LAN; don’t expose it to the internet.
- **Public GitHub pull:** the driver is fetched from the public repo over
  anonymous HTTPS on each build; no token is stored in this project. If GitHub
  is unreachable, switch `external_components` to the local `components` path
  (see the note in the board YAML) and rebuild.
- **License:** MIT (see [`LICENSE`](LICENSE)).

## Sources and further reading

- [LPD8803/LPD8806 datasheet (English)](https://cdn-shop.adafruit.com/datasheets/lpd8806+english.pdf) —
  six constant-current outputs, 18 mA default, VCC 3.3–5.5 V, 20 MHz clock,
  `PMODE` (independent vs paired outputs), `OMODE`.
- [Adafruit LPD8806 strip guide](https://learn.adafruit.com/digital-led-strip?view=all) —
  protocol details, SPI mode 0, timing, input-end warnings.
- [Adafruit LPD8806 library](https://github.com/adafruit/LPD8806) — data order per
  chip, latch/reset zero bytes, SPI mode 0 at 2 MHz.
- [ESPHome SPI bus](https://esphome.io/components/spi/),
  [External components](https://esphome.io/components/external_components/) and
  [Light component](https://esphome.io/components/light/) documentation.
- [WEMOS LOLIN S2 Mini](https://www.wemos.cc/en/latest/s2/s2_mini.html) and
  [D1 mini](https://www.wemos.cc/en/latest/d1/d1_mini.html);
  [LOLIN S2 Mini pinout](https://chiptron.eu/pinouts/lolin-s2-mini-pinout) and
  [Arduino S2 Mini pins](https://github.com/espressif/arduino-esp32/blob/master/variants/lolin_s2_mini/pins_arduino.h).
- RGBWPY 6-in-1 naming and wavelengths:
  [SUPERCAN B4206 (RGBW+P+Y, P = 395 nm UV, Y = 589 nm amber)](https://www.supercanlight.com/led-bar-b4205-b4206),
  [BEAMZ JB60R (Red, Green, Blue, White, Purple, Yellow)](https://stage-one.co.za/product/beamz-jb60r-led-jelly-ball-6x-1w-rgbwpy)
  and [XMLITE BP60 RGBWPY 6-in-1](https://xmlitelighting.com/products/par-lights-12-high-brightness-7w-led-beads-rgbwpy-6-in-1-bp60).
