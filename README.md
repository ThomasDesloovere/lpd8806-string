# LPD8806 LED String — ESPHome controller

ESPHome firmware for a string of **LPD8806** addressable RGB LEDs (clocked data +
clock, 7-bit PWM per channel). It turns an ESP32 DevKit into a Home Assistant
light with ten effects, a local web UI, and a firmware current limiter that keeps
the strip inside its power supply budget.

> **Status:** config validated and compiled with **ESPHome 2026.12.2** for
> `esp32dev`; not yet run on a physical strip in this repo. See
> [Verification](#verification).
>
> **Part number:** `LPD88065` is not a recognised LED driver. This project assumes
> **LPD8806** (possibly with a stray “5” for the 5 V version). Tell me if you
> actually have a different part and I’ll adapt the config.

## What you get

- **One light entity** (`LED String`) with RGB colour, brightness, transitions and
  **10 effects**: Rainbow, Holiday Wipe, Scanner, Fireworks, Starfield, Theater
  Chase, Comet, Aurora, Candy Cane and Ember.
- **Firmware current limiting** via ESPHome’s `power_estimation`: every frame,
  including effects and fades, is scaled to stay under `max_current_ma`.
- **Home Assistant controls:** Next Effect / Previous Effect / All Off buttons,
  estimated LED current and power sensors, Wi-Fi signal, uptime and status.
- **Local web UI** at `http://<device-ip>/` (version 3, no cloud dependency).
- **Wi-Fi fallback AP + captive portal**, encrypted API, encrypted ESPHome OTA
  (the web server’s plaintext `/update` endpoint is disabled).
- **Power budget calculator** (`tools/power_budget.py`) and tests, wiring guide
  and diagram.

## Default build (what the config assumes)

| Item | Default |
|---|---|
| MCU board | ESP32 DevKit V1 (`esp32dev`, ESP32-WROOM-32), Arduino framework |
| LED string | 60 RGB LEDs on 5 V, typical LPD8806 strip (30 × LPD8806 drivers, 2 LEDs each) |
| Data pin | `GPIO23` → 74AHCT125 `1A` → 100 Ω → strip `DI` |
| Clock pin | `GPIO18` → 74AHCT125 `2A` → 100 Ω → strip `CI` |
| Data rate / order | 2 MHz, `GRB` |
| Power | External 5 V / 6 A PSU, 5 A fuse on the 5 V feed |
| Firmware LED cap | 4000 mA (estimated strip draw at full white: 3.30 A) |
| Logic level shifting | 74AHCT125 powered at 5 V (required for reliable 5 V LPD8806 data/clock) |

All of these except the board/framework are substitutions at the top of
[`esphome/lpd8806-string.yaml`](esphome/lpd8806-string.yaml).

**Important:** the strip must be powered from the external 5 V PSU, never through
the ESP32’s USB port or 5 V pin. See [`docs/wiring.md`](docs/wiring.md) before
connecting anything.

![Wiring diagram](docs/wiring.svg)

## Quick start

Requirements: **ESPHome 2026.12 or newer** (for addressable `power_estimation`
and `restore_state`) and Python 3 for the helper script.

```sh
# 1. Install ESPHome (skip if you use the Home Assistant add-on / an existing env)
python3 -m venv .venv && . .venv/bin/activate
pip install -U "esphome>=2026.12.0"

# 2. Create secrets
cd esphome
cp secrets.example.yaml secrets.yaml

# 3. Generate an API/OTA encryption key and paste it into secrets.yaml
python3 -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
#    Edit secrets.yaml: Wi-Fi SSID/password, fallback AP password, API key.

# 4. Validate and flash over USB the first time
esphome config lpd8806-string.yaml
esphome run lpd8806-string.yaml        # choose the ESP32's serial port
```

After the first USB flash, future updates can go over the air from the same
folder (the API encryption key in `secrets.yaml` is used for encrypted ESPHome
OTA):

```sh
esphome run lpd8806-string.yaml        # pick the device's network name / IP
```

Home Assistant normally discovers the device automatically. Add it via
**Settings → Devices & services → ESPHome** and paste the same API encryption key
from `secrets.yaml`.

If Wi-Fi fails, join the fallback AP **`lpd8806-string Fallback`** with the
password from `secrets.yaml`; the captive portal lets you enter new credentials.

## Configure it for your strip

Edit the `substitutions:` block in [`esphome/lpd8806-string.yaml`](esphome/lpd8806-string.yaml):

| Substitution | Default | What to change |
|---|---|---|
| `name` | `lpd8806-string` | Hostname / mDNS name (lowercase, no spaces). |
| `friendly_name` | `LPD8806 LED String` | Display name shown in Home Assistant. |
| `num_leds` | `"60"` | **Number of RGB LEDs**, not LPD8806 driver ICs. Each LPD8806 drives 2 LEDs. |
| `data_pin` | `GPIO23` | ESP32 GPIO for data → 74AHCT125 `1A`. |
| `clock_pin` | `GPIO18` | ESP32 GPIO for clock → 74AHCT125 `2A`. |
| `data_rate` | `2MHz` | Lower to `1MHz` (or `500kHz`) for long wires or unreliable data. |
| `rgb_order` | `GRB` | Typical LPD8806 order. Try `RGB` or `BRG` if red and green are swapped. |
| `ma_per_channel` | `"18.0"` | Per-channel current model (LPD8806 datasheet nominal 18 mA). Measure and adjust. |
| `idle_ma_per_led` | `"1.0"` | Quiescent estimate per LED. |
| `max_current_ma` | `"4000"` | LED-only current ceiling enforced every frame. Must fit inside your PSU after ESP32 draw. |

Then recalculate the power numbers for your LED count and PSU:

```sh
# From the project root
python3 tools/power_budget.py --leds 60 --psu-amps 6
python3 tools/power_budget.py --leds 160 --psu-amps 15 --yaml
python3 tools/power_budget.py --table

esphome config esphome/lpd8806-string.yaml
esphome run esphome/lpd8806-string.yaml
```

The script prints the recommended 5 V PSU rating, fuse, power injection points,
and paste-ready `num_leds` / `ma_per_channel` / `max_current_ma` substitutions.
For example, 60 LEDs → 5 V / 6 A PSU, 5 A fuse, `max_current_ma: 4000`; 160 LEDs
(5 m at 32 LEDs/m) → 5 V / 15 A PSU, 12 A fuse, `max_current_ma: 9500`, with
power injection at both ends and about every 60 LEDs.

### Power and safety in one paragraph

Each LPD8806 channel is nominally 18 mA (3 channels per RGB LED), and Adafruit
rates these strips at up to 60 mA per RGB LED full white. For 60 LEDs, budget
3.3–3.6 A for the strip plus 0.5 A for the ESP32 → use a **5 V / 6 A** PSU, fuse
the feed at **5 A**, add a **1000 µF ≥10 V** capacitor at the strip input, and
keep strip power wiring at 18 AWG or thicker. Power injection every ~60 LEDs
(and at both ends for >60 LEDs). Never connect 12 V to an LPD8806 strip; verify
5.0 V before connecting. Full details, wiring table, level-shifter pinout,
discrete-driver notes and bring-up checklist: [`docs/wiring.md`](docs/wiring.md).

## Using it in Home Assistant

After adding the device you get:

| Entity | Type | Notes |
|---|---|---|
| LED String (name from `friendly_name`) | Light | RGB colour, brightness, effects. Boots **OFF**; restores last colour/brightness/effect; first turn-on runs **Aurora**. |
| Next Effect / Previous Effect | Buttons | Cycle through the ten effects; turns the light on if it was off. |
| All Off | Button | Turns the light off. |
| Estimated LED Current | Sensor (mA) | Post-limiter estimate from the current frame. Includes idle draw, excludes ESP32. |
| Estimated LED Power | Sensor (W) | LED estimate only, assuming a nominal 5.0 V. |
| WiFi Signal / Uptime / Status | Diagnostic sensors | Standard connectivity diagnostics. |

Local control: open `http://lpd8806-string.local/` (or the device IP) on the
LAN. The web UI has no login by default; if your LAN is not trusted, add
`web_server: auth:` credentials or remove the `web_server:` block. Web-server
OTA is disabled so there is no unauthenticated plaintext `/update` endpoint.
Updates use encrypted ESPHome OTA (`ota: encryption: {}` reuses the API key).

### Effects

| Effect | Source | Uses active colour? | Notes |
|---|---|---|---|
| Aurora | custom lambda | no | Default first-run effect. Teal/violet/green curtains with rolling brightness. |
| Theater Chase | custom lambda | yes | Classic 1-in-3 marquee. |
| Comet | custom lambda | yes | Bright head with a quadratic fading tail, ~40 LEDs/s. |
| Candy Cane | custom lambda | no | Drifting red / warm-white bands (16-LED repeat). |
| Ember | custom lambda | no | Warm rolling fire-like flicker. |
| Rainbow | built-in `addressable_rainbow` | no | One colour wheel across the strip (`width: 60`; adjust to your LED count). |
| Holiday Wipe | built-in `addressable_color_wipe` | no | Red/green/gold gradients with a dark gap. |
| Scanner | built-in `addressable_scan` | yes | 3-LED scanner moving back and forth. |
| Fireworks | built-in `addressable_fireworks` | no (random colours) | Spark showers that fade out. |
| Starfield | built-in `addressable_random_twinkle` | no (random colours) | Sparse multicolour twinkling. |

Effects can be changed in Home Assistant, the local web UI, or via the buttons.
To choose a different first-run effect, change `initial_state.effect`; to add or
edit effects, edit the `effects:` list.

### Energy-saving tip

If you do not need Wi-Fi while the light is off, remove the `web_server:` block
and consider `wifi: power_save_mode: light`; `power_save_mode: none` is used by
default to keep API/effect updates responsive. Leave `wifi.reboot_timeout: 0s`
so a router outage does not restart an effect.

## Project layout

```
lpd8806-string/
├── README.md
├── LICENSE
├── Makefile
├── esphome/
│   ├── lpd8806-string.yaml     # ESPHome device config (main deliverable)
│   ├── secrets.example.yaml    # copy to secrets.yaml (git-ignored)
│   └── .gitignore
├── docs/
│   ├── wiring.svg              # wiring & power diagram
│   └── wiring.md               # BOM, wiring, power, discrete drivers, bring-up, troubleshooting
└── tools/
    ├── power_budget.py         # current / PSU / fuse / firmware-cap calculator
    └── test_power_budget.py    # stdlib unittest suite (10 tests)
```

Convenience targets (with `esphome` on `PATH`):

```sh
make check     # esphome config esphome/lpd8806-string.yaml
make compile   # esphome compile esphome/lpd8806-string.yaml
make upload    # esphome upload esphome/lpd8806-string.yaml
make logs      # esphome logs esphome/lpd8806-string.yaml
make test      # python3 -m unittest discover -s tools
make table     # python3 tools/power_budget.py --table
```

## Verification

Performed in this workspace (December 2026):

- `esphome config lpd8806-string.yaml` — **valid**, no warnings (ESPHome 2026.12.2,
  using temporary test secrets).
- `esphome compile lpd8806-string.yaml` — **success** for `esp32dev` /
  Arduino framework: ESP-IDF 6.1.1 + Arduino 4.0.0, FastLED pinned by ESPHome.
  Image size 998,270 bytes; **54.4 %** of the 1.75 MiB OTA app partition;
  **30.1 %** static RAM (54,483 / 180,736 bytes). All custom lambdas compiled.
- `python3 -m unittest discover -s tools` — **10 tests pass**.
- Generated `main.cpp` inspected: `add_leds<LPD8806, 23, 18, GRB, DATA_RATE_MHZ(2)>(60)`,
  power estimation set to 18 mA/channel, 1 mA idle, 4000 mA cap.

**Not verified:** physical LED output, colour order of a specific strip, actual
current draw, thermal behaviour and Wi-Fi/OTA on hardware (no strip or board is
attached to this workspace). Treat the first power-up as bring-up and follow
[`docs/wiring.md` §5](docs/wiring.md#5-bring-up-procedure).

## Limitations and design notes

- **Framework:** `fastled_spi` (the ESPHome platform that supports LPD8806)
  requires the **Arduino** framework. Do not change `esp32.framework.type` to
  `esp-idf`; `spi_led_strip` (the ESP-IDF-friendly alternative) does not speak
  the LPD8806 protocol.
- **Colour depth:** LPD8806 is 7-bit per channel (128 levels). FastLED reduces
  the 8-bit light values; very slow single-channel fades can show slight steps.
  This is a hardware limit, not a bug.
- **Brightness cap behaviour:** when the estimated LED draw exceeds
  `max_current_ma`, ESPHome scales the frame down without changing the requested
  colour/brightness reported to Home Assistant. The current sensor reads the
  limited frame. If full white is dimmer than expected, check that sensor and
  your PSU sizing before raising the cap.
- **Board variations:** the tested target is `esp32dev`. Other ESP32
  variants may compile with different `board:`/pins, but verify strapping pins,
  GPIO availability and FastLED support for your board. Avoid GPIO6–11 (SPI
  flash) and strapping pins for DI/CI.
- **`min_version: 2026.12.0`** is enforced because this config uses newer ESPHome
  features. On older ESPHome versions, update ESPHome rather than removing the
  limiter.
- **Web security:** API and OTA are encrypted, but the local web UI is
  unauthenticated HTTP on your LAN by default. Do not expose port 80 to the
  internet. Add `web_server: auth:` or delete the web server block if you need
  stricter access.
- **License:** MIT (see [`LICENSE`](LICENSE)). LPD8806 datasheet and Adafruit
  documentation are referenced for engineering data only.
