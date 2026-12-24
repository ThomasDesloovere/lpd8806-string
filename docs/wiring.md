# Wiring, power and bring-up

This guide covers the target build:

- **10 × LPD8806 drivers** in a chain, each driving **one RGBWPY 6-channel (6-in-1) LED**:
  R (red), G (green), B (blue), W (white), **P (purple/UV, ~395 nm)**, **Y (yellow/amber,
  ~589 nm)**. Each LPD8806 uses all six of its outputs (`OUT1..OUT6`) on one LED.
- **LOLIN S2 Mini (ESP32-S2)** or **WEMOS/LOLIN D1 mini (ESP8266)** as the MCU.
  Both run the same shared ESPHome configuration; only pins, platform and logger
  differ.
- **5 V / 3 A PSU**, **2 A fuse**, **74AHCT125 level shifter**, per-driver
  decoupling and a **1000 µF** bulk capacitor at the string input.

> **Part number note:** `LPD88065` did not match any LED driver in distributor
> searches. This project assumes the **LPD8806** with an **RGBWPY** LED, matching
> the PCB label. P = purple/UV (395 nm class) and Y = yellow/amber (589 nm class),
> as used by 6-in-1 stage LEDs such as RGBW+P+Y. If your LED's dies use a
> different naming/wavelengths, only the labels/effects for P and Y would need
> adjusting — the hardware still has six 7-bit channels.

![Wiring and power diagram](wiring.svg)

*The diagram is logical, not to scale. Pin order, LED polarity and wire colours
vary — always go by the labels on your LED/driver boards.*

## 1. Bill of materials (default 10-LED build)

| Qty | Item | Notes |
|---:|---|---|
| 1 | LOLIN S2 Mini (ESP32-S2) **or** WEMOS/LOLIN D1 mini (ESP8266) | Pick the matching YAML file. Both are 3.3 V logic; **D1 mini = ESP8266, not ESP32**. |
| 10 | LPD8806 driver boards/ICs | Each drives one 6-channel LED using `OUT1..OUT6`; default 18 mA/channel constant current. |
| 10 | RGBWPY 6-channel (6-in-1) LEDs | R/G/B/W/P(purple-UV)/Y(yellow-amber). **Common-anode** LEDs wired to +5 V (verify with the LED/board datasheet); 6 cathodes to `OUT1..OUT6`. |
| 1 | 74AHCT125 quad buffer (DIP-14 or SOIC-14) | 3.3 V → 5 V level shifter for data and clock. A breakout is fine. |
| 1 | 5 V / 3 A regulated PSU (15 W) | External supply. See §3 for bigger strings. |
| 1 | 2 A fuse + holder | On the 5 V feed from the PSU. |
| 1 | 1000 µF, ≥10 V low-ESR electrolytic capacitor | Across +5 V and GND at the string input. |
| 2 | 100 nF ceramic capacitors | One across the 74AHCT125 supply pins; one at the string input (in addition to the 1000 µF). |
| 10 | 10 µF + 100 nF decoupling per LPD8806 | Place right at each driver's VCC/GND pins (datasheet recommends 10 µF; add 100 nF for high-frequency bypass). |
| 2 | 100 Ω resistors | Series damping on data/clock near the 74AHCT125 outputs. |
| — | Wire | 20 AWG (or thicker) for 5 V/GND; 22–24 AWG for signals. Keep signal wires short. |
| — | USB data cable | Flashing + serial logs on the bench. (S2 Mini: USB-C; D1 mini: micro-USB/USB-C depending on board revision.) |

## 2. Connections

### 2.1 Board pinout

| Signal | LOLIN S2 Mini (ESP32-S2) | WEMOS/LOLIN D1 mini (ESP8266) | Goes to |
|---|---|---|---|
| Data (MOSI) | **IO11 / GPIO11** | **D7 / GPIO13** | 74AHCT125 `1A` (pin 2) |
| Clock (SCLK) | **IO7 / GPIO7** | **D5 / GPIO14** | 74AHCT125 `2A` (pin 5) |
| 5 V supply | `5V` / `VBUS` pin | `5V` pin | Fused +5 V rail **only when USB is unplugged** |
| Ground | `GND` | `G` / `GND` | Common ground |

These pins are the defaults in the two YAML files (`data_pin`, `clock_pin`).
Change the substitutions if you wire other GPIOs.

- **S2 Mini:** IO11 and IO7 are the board's default SPI MOSI/SCK pins and are
  exposed on the headers. The board's native USB-C uses GPIO19/20 internally,
  which is why the YAML sets `logger.hardware_uart: USB_CDC`. GPIO15 is the
  onboard blue LED; don't use it for data/clock.
- **D1 mini:** D7/GPIO13 and D5/GPIO14 are the ESP8266 hardware SPI pins. The
  YAML uses the hardware SPI bus with those pins. It also sets
  `restore_from_flash: true` so the light state and Yellow/Purple sliders survive a
  power cycle.
- Both boards are **3.3 V logic**; the 74AHCT125 is still needed because the
  LPD8806 runs at 5 V (see §2.3).

### 2.2 Signal path and level shifter

| From | To | Notes |
|---|---|---|
| MCU data pin | 74AHCT125 `1A` (pin 2) | 3.3 V logic. |
| 74AHCT125 `1Y` (pin 3) | 100 Ω resistor `R1` → first LPD8806 `SDI` (strip `DI`) | 5 V data into the first driver. |
| MCU clock pin | 74AHCT125 `2A` (pin 5) | 3.3 V logic. |
| 74AHCT125 `2Y` (pin 6) | 100 Ω resistor `R2` → first LPD8806 `SCLK1` (strip `CI`/`CK`) | 5 V clock into the first driver. |
| 74AHCT125 `VCC` (pin 14) | Fused +5 V rail | 100 nF from pin 14 to pin 7, right at the IC. |
| 74AHCT125 `GND` (pin 7) | Common GND | |
| 74AHCT125 `1OE#`, `2OE#`, `3OE#`, `4OE#` (pins 1, 4, 10, 13) | GND | Active-low output enables; tie all four low. |
| 74AHCT125 `3A` (pin 9), `4A` (pin 12) | GND | Unused inputs must not float. Leave outputs `3Y` (pin 8) and `4Y` (pin 11) open. |

Chain the LPD8806 drivers: **`SDO` → next `SDI`** and **`SCLK0` → next `SCLK1`**
(often labeled `DO → DI`, `CO → CI`). The MCU connects only to the **first**
driver's inputs. LPD8806 regenerates the clock at each driver and is specified
for chains well beyond 10 drivers.

The data/clock format is **SPI mode 0** (clock idles low, data sampled on the
rising edge, MSB first). The component sends 6 bytes per driver, each byte
`0x80 | level7`, followed by zero bytes to reset/latch the chain.

> **Why not drive DI/CI directly from 3.3 V?** At VCC = 5 V the LPD8806 input
> high threshold is around 0.7 × VDD ≈ 3.5 V, above the MCU's 3.3 V output. It
> may work on a short bench wire, but it is out of specification and unreliable.
> A 74AHCT125 powered at 5 V has TTL thresholds (~2 V) and outputs 5 V.
> **Do not** use BSS138 “bidirectional I²C level shifter” modules; they are far
> too slow for a 2 MHz clock. 74HCT125 also works; 74LVC125A (5 V intolerant) does
> not.

### 2.3 Power path

| From | To | Notes |
|---|---|---|
| PSU `+5 V` | Fuse `F1` (2 A) | Fuse close to the PSU. |
| After fuse | 5 V rail | Feeds all LPD8806 `VCC` pins, the LEDs' common anodes, the 74AHCT125 `VCC`, and the MCU `5V` pin (USB unplugged). |
| PSU `GND` | Common GND rail | Feeds MCU GND, 74AHCT125 GND/pins, all LPD8806 GND pins. |
| 5 V / GND rails at string input | 1000 µF + 100 nF | Watch capacitor polarity. |
| 5 V / GND at each LPD8806 | 10 µF + 100 nF | As close to the driver as practical. |

**Grounds must be common:** PSU, MCU, 74AHCT125, LEDs and every LPD8806 share
GND, whether the MCU is powered from USB or from the 5 V rail.

**Powering the MCU safely:**

- **Bench/flashing:** power the MCU from USB only; power the LED string from the
  external 5 V PSU; connect **PSU GND to MCU GND**. Do not connect the PSU +5 V
  to the MCU 5 V pin at the same time.
- **Standalone:** unplug USB, then feed the MCU's `5V` pin from the fused 5 V
  rail with common ground. Use the `5V` pin, not a 3.3 V pin or raw input.
- Both S2 Mini (`VBUS`/`5V`) and many D1 mini boards tie the USB 5 V rail to the
  5 V pin without protection. Never connect the external 5 V rail and USB at the
  same time unless the board schematic explicitly says it is safe.

### 2.4 Wiring one 6-channel LED to one LPD8806

- The LED is assumed **common-anode**: connect its common anode(s) to the +5 V
  rail (with local decoupling), and connect its six cathodes to `OUT1..OUT6` in
  the order you want. LPD8806 outputs are constant-current **sinks**; they cannot
  drive a common-cathode LED directly.
- **Use all six outputs for one LED.** Set/verify `PMODE = 1` (high or floating,
  usually the default) so `OUT1..OUT6` are independent. If `PMODE = 0`, the chip
  pairs outputs (`OUT1`+`OUT2`, `OUT3`+`OUT4`, `OUT5`+`OUT6`), only consumes
  three data groups per frame, and shifts the data for every following driver —
  it will not work with this firmware's 6-bytes-per-driver layout.
- `OMOD = 1` (high or floating) selects the internal constant-current mode
  (18 mA per channel). `OMOD = 0` is the external-driver mode for high-power
  LEDs; that needs extra transistors/driver circuitry (see the datasheet) and is
  outside the default build.
- **Typical channel order:** RGB LEDs on LPD8806 strips are normally wired GRB,
  but with discrete 6-in-1 LEDs the order depends entirely on your PCB. The YAML
  default is `RGBWPY` (OUT1=R, OUT2=G, OUT3=B, OUT4=W, OUT5=P, OUT6=Y). Verify
  with the **Channel ID** effect and change `channel_order` if needed (see §4).
- **LED forward voltages:** red and yellow/amber dies are typically ~2.0–2.4 V;
  green, blue, white and purple/UV are typically ~3.0–3.4 V. With a 5 V rail the LPD8806
  has enough headroom to sink 18 mA on all of them. Do not exceed 5.5 V on VCC or
  the LED rail in this build. If your LED datasheet specifies a different
  common-anode arrangement or higher LED supply (the LPD8806 can support higher
  LED voltages in external-driver mode), follow the datasheet and keep the
  LPD8806/74AHCT125 logic supply at 5 V.
- **High-power LEDs / MOSFET stages:** a 6-in-1 LED rated at, say, 6 × 1 W needs
  hundreds of mA per die. One LPD8806 channel supplies only 18 mA directly. If
  your board uses LPD8806 outputs to drive **MOSFETs** for the high-power LEDs,
  the actual load current is set by the MOSFET/LED power stage and can be many
  amps (>10 A for 10 high-power LEDs). In that case the direct-drive budget on
  this page (5 V / 3 A, 2 A fuse) does **not** apply: size the PSU, fuse, wires
  and distribution for the measured full-load current, keep 5 V (not 4 V) under
  load, and remember that the firmware's `max_current_ma` only scales PWM duty
  and can't limit MOSFET current. The LPD8806 outputs themselves still only
  handle 18 mA logic/current each; external MOSFETs do the heavy lifting (usually
  wired for LPD8806 external-driver / OMOD=0 style operation per your board's
  schematic).
- **Thermals:** each LPD8806 dissipates the leftover voltage × 18 mA in its
  output stages. That is roughly 30–50 mW per channel, ~0.2 W per driver when
  all six channels are on. It is normally fine, but give drivers airflow and
  check them after burn-in.
- **UV caution:** the P (purple/UV) die (~395 nm) can be intense at close range.
  Do not stare into it; use a diffuser/shield and keep it away from eyes and
  skin during long burn-ins.

## 3. Power budget

### 3.1 Model numbers

- LPD8806 datasheet: **18 mA** nominal constant current per output, six outputs
  per driver.
- Conservative channel rating for sizing: **20 mA** (Adafruit's LPD8806 strip
  spec of 120 mA per 2-LED / 3-channel RGB segment equals 20 mA per channel).
- Firmware current model per LED: `6 × ma_per_channel + idle_ma_per_led` with
  defaults 18 mA and 1 mA.
- MCU + Wi-Fi budget: **0.50 A** (covers either S2 Mini or D1 mini with margin).
- PSU headroom target: **25 %** above worst-case LEDs + MCU.
- Power injection guideline: one feed per ~20 six-channel LEDs; both ends on
  longer runs.

### 3.2 Default 10-LED build

| Item | Value |
|---|---:|
| LEDs / LPD8806 drivers / channels | 10 / 10 / **60** |
| Estimated strip draw, all channels full (`6 × 18 mA + 1 mA` per LED) | **1.09 A** |
| Spec-maximum strip draw (`20 mA/channel × 60`) | 1.20 A |
| MCU budget | 0.50 A |
| Worst-case total | **1.70 A** |
| Recommended PSU (≥ 25 % headroom) | **5 V / 3 A** |
| Fuse on 5 V feed | **2 A** |
| Firmware LED ceiling (`max_current_ma`) | **2000 mA** |
| Power injection | 1 feed at the string input |

The firmware limiter transforms every frame's corrected RGBW + P + Y levels
into 7-bit LPD8806 levels, estimates current as
`10 × 1 mA + sum(levels) × 18 mA / 127`, and uniformly scales all 60 levels down
(rounded down) if the estimate would exceed `max_current_ma`. The default full
load estimate is 1.09 A, below the 2 A cap, so normal full-on operation is not
clipped; the cap is a safety ceiling that leaves 0.5 A for the MCU in the 3 A
PSU. The **Full Load** effect drives all six channels at 100 % for measuring
actual current.

### 3.3 Common sizes

Generated with `python3 tools/power_budget.py --table` (6 channels per LED,
18 mA/channel firmware model, 20 mA/channel spec, 0.5 A MCU, 25 % PSU headroom):

| LEDs | LPD8806 ICs | Est. strip full white | Worst case incl. MCU | PSU (≥25% headroom) | Fuse | Firmware cap |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0.11 A | 0.62 A | 5 V / 2 A | 1 A | 1.00 A |
| 5 | 5 | 0.55 A | 1.10 A | 5 V / 2 A | 1.5 A | 1.00 A |
| 10 | 10 | 1.09 A | 1.70 A | 5 V / 3 A | 2 A | 2.00 A |
| 20 | 20 | 2.18 A | 2.90 A | 5 V / 4 A | 4 A | 3.00 A |
| 30 | 30 | 3.27 A | 4.10 A | 5 V / 6 A | 5 A | 4.00 A |

Use the calculator for your count/PSU:

```sh
python3 tools/power_budget.py --leds 10 --psu-amps 3
python3 tools/power_budget.py --leds 20 --yaml
```

If you select a PSU below the recommendation, the script lowers `max_current_ma`
so LEDs + reserve stay inside it and warns that full white will be clipped. It
also flags a recommended fuse above your PSU rating and reminds you about power
injection on longer runs.

### 3.4 Practical power wiring

- **Fuse the feed** at the PSU. For 10 LEDs, 2 A is below the 3 A PSU rating and
  above the 1.7 A worst-case total. Never fit a fuse larger than the PSU/wiring
  rating.
- **Never power the LEDs through the MCU board or USB.** Use a separate 20 AWG
  (or thicker) pair from the fused rail to the LED/driver boards. At 1.1 A, thin
  jumper wires and breadboards add needless voltage drop and heat.
- **Distribute 5 V and GND along the chain** for more than ~20 LEDs: run a
  thicker 5 V bus and ground bus alongside the data/clock chain (or inject at
  both ends and midway), and give each driver its own 10 µF + 100 nF.
- **Bulk capacitance:** 1000 µF low-ESR electrolytic + 100 nF at the string input.
- **Do not hot-plug** the LED string with power on. Verify 5.0 V polarity before
  connecting.
- Use a regulated 5 V supply with a genuine 3 A rating. A 5 V / 2 A phone
  charger is not sufficient once the MCU and full LEDs are included.

## 4. Channel order and the Channel ID effect

The LPD8806 has no concept of “red” or “green”: it just latches byte 1 to
`OUT1`, byte 2 to `OUT2`, … byte 6 to `OUT6`. Everything after that is how your
LED's dies are wired to those outputs.

`channel_order` lists the six dies connected to **OUT1..OUT6** in order:

| Letter | Meaning in this project |
|---|---|
| `R` | Red |
| `G` | Green |
| `B` | Blue |
| `W` | White (driven by the light's white channel) |
| `P` | Purple / UV, ~395 nm (global `Purple UV Level` or per-pixel in effects) |
| `Y` | Yellow / amber, ~589 nm (global `Yellow Amber Level` or per-pixel in effects) |

Default: **`RGBWPY`** = OUT1=R, OUT2=G, OUT3=B, OUT4=W, OUT5=P, OUT6=Y — matching
the PCB label order. Examples: `GRBWPY` swaps red and green; `RGBWYP` swaps P and Y.

**How to verify with the built-in Channel ID effect:**

1. Flash with the default `channel_order: RGBWPY`.
2. Turn the light on and choose **Channel ID**. It repeats a six-slot sequence:
   each slot is **0.9 s on, 0.3 s gap**, cycling **R → G → B → W → P → Y**
   (slot 5 = P/purple-UV, slot 6 = Y/yellow-amber).
3. In slot 1 the firmware puts 100 % on the semantic `R` channel, which with
   `RGBWPY` goes to `OUT1`. If that lights the **red** die, OUT1=R. If it lights
   the **green** die instead, then OUT1=G. In slot 2 the semantic `G` goes to
   `OUT2`; if red lights there, OUT2=R. Continue for all six slots.
4. Write the resulting OUT1..OUT6 list as `channel_order` and re-flash.
5. **Seeing P (purple/UV):** 395 nm is faint violet to the eye and may look “off”
   next to bright emitters. Check with a phone camera (many show violet) or hold
   a piece of fluorescent/optical-brightener white paper or a white shirt in
   front of it in a dim room. Avoid looking directly at the UV emitter.

If your PCB's actual order differs from its `RGBWPY` label (for example P and Y
swapped), just set `channel_order` accordingly. If the LED's dies are not
RGBWPY at all, send me the real list and I'll rename/adjust the labels and
effects.

## 5. Bring-up procedure

1. **Power off.** Inspect for solder bridges, reversed electrolytic caps and LED
   polarity. Confirm the LEDs are common-anode and their cathodes go to
   `OUT1..OUT6`.
2. **Continuity checks:** fused +5 V rail to every LPD8806 VCC, LED anodes,
   74AHCT125 pin 14 and (for standalone) MCU `5V`; PSU GND to MCU GND, 74AHCT125
   pin 7, all LPD8806 GNDs and LED GND references. Verify **no short** between
   +5 V and GND. Confirm 74AHCT125 pins 1, 4, 10, 13, 9 and 12 go to GND.
   Confirm `PMODE` is high/floating on every LPD8806.
3. **Set the PSU to 5.0 V** before connecting it (verify with a multimeter or
   current-limited bench supply). Do not connect it yet.
4. **Flash over USB:**
   - **S2 Mini:** connect USB-C; use `esphome run lpd8806-string-s2mini.yaml`.
     If it cannot connect, hold **0/BOOT**, tap **RST**, release **0**, then
     retry. Logs use native USB CDC.
   - **D1 mini:** connect USB (CH340 driver if needed); use
     `esphome run lpd8806-string-d1mini.yaml`.
   - Confirm the board boots and joins Wi-Fi. Unplug USB.
5. **Connect the 5 V PSU** (MCU fed from the fused 5 V rail with USB unplugged,
   or keep the MCU on USB with PSU GND tied to MCU GND during bench tests). The
   light should boot **OFF**. Turn it on in Home Assistant/API; first turn-on
   runs **Aurora**.
6. **Channel check:** run **Channel ID** and set `channel_order` as described in
   §4. Do this before judging any colour/white behavior.
7. **Test the extra channels:** turn on the light, set the white channel/colour
   as needed, and move **Yellow Amber Level** and **Purple UV Level** from 0 % to 100 %.
   Each should light its own die on all 10 LEDs; P (UV) is faint (use a camera).
8. **Test effects:** press Next Effect / Previous Effect through all 15 effects.
   Golden Hour/Ember should use yellow/amber; UV Wave should sweep P (UV); Hex Wave/Full
   Load should use all six emitters.
9. **Full-load current check:** select **Full Load** (all six channels 100 %),
   measure current at the PSU and confirm it is near ~1.09 A (and never above
   the PSU/fuse rating). Update `ma_per_channel`, `idle_ma_per_led` and
   `max_current_ma` with `tools/power_budget.py` if your drivers differ. Switch
   back to a normal effect.
10. **Thermal check:** after 15–30 minutes on Full Load or a bright effect,
    check the PSU, fuse, 74AHCT125, LPD8806 drivers and LEDs. Nothing should be
    too hot to touch; improve airflow if needed.
11. **Only then** consider an enclosure or unattended use. Strain-relieve wires,
    keep the PSU ventilated and never expose the low-voltage wiring to mains.

## 6. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| No LEDs light; Wi-Fi/HA works | No 5 V at drivers/LED anodes, missing common ground, 74AHCT125 `OE#` not grounded, or DI/CI on the wrong driver pins (`SDO`/`SCLK0` instead of `SDI`/`SCLK1`) | Measure 5 V at each LPD8806 VCC and at LED anodes; tie all OE# pins to GND; wire MCU to the first driver's inputs. |
| S2 Mini not detected/flashing | Not in bootloader mode, charge-only USB cable, or logs confused with UART | Hold **0/BOOT**, tap **RST**, release 0; use a data cable; pick `/dev/ttyACM*`; `hardware_uart: USB_CDC` is already set. |
| D1 mini not detected/flashing | Missing CH340 driver or charge-only cable | Install CH340 driver, use a data cable, pick `/dev/ttyUSB*`; board must be `d1_mini` (not an ESP32 `esp32dev` target). |
| All channels shift by one/some and the last driver does odd things | `PMODE = 0` on an LPD8806 (outputs paired, only 3 data bytes consumed) or `channel_order` mismatch | Tie/leave `PMODE` high on every driver; verify channel order with Channel ID. |
| Paired/missing channels (e.g. two dies always identical) | `PMODE` tied low on a driver | Set PMODE high or floating; see datasheet. |
| A die lights in the “wrong” slot | LED cathodes wired differently to OUT1..OUT6 | Rewrite `channel_order` in OUT1..OUT6 order and re-flash. |
| First driver works, later drivers dark/garbled | Broken `SDO→SDI`/`SCLK0→SCLK1` link, missing ground between boards, data rate too high for wiring, or a driver without decoupling | Check chain links and GND; lower `data_rate` to `1MHz`/`500kHz`; shorten wires; add 10 µF + 100 nF at each driver. |
| Random flicker on Wi-Fi activity/brightness changes | Power/ground drop, missing/bad bulk cap, thin wires, or 3.3 V logic without level shifting | Verify 1000 µF + 100 nF at input, 10 µF/100 nF per driver, thicker/shorter power wires, 74AHCT125 installed and powered at 5 V. |
| LED never lights / seems dead, but others work | Open LED cathode/anode solder joint, wrong LED pinout, or (for P/UV) it is lit but invisible | Check continuity/datasheet pinout; use a phone camera or fluorescent paper for P/UV. |
| LEDs much dimmer than expected | LPD8806 supplies only 18 mA/channel; high-power 6-in-1 LEDs need external drivers; check gamma/brightness and `max_current_ma` | Measure current on Full Load; for high-power LEDs use OMOD=0 external drivers or a different driver board. |
| Brightness drops automatically on Full Load/full white | The 2000 mA firmware cap is active | Check `Estimated LED Current`; use a larger PSU, update `max_current_ma` with `tools/power_budget.py`, or calibrate `ma_per_channel`. |
| S2 Mini reboots or logs low-heap warnings | ESP-IDF + Wi-Fi static RAM is 70.4 % used; adding the optional web server or extra components can exhaust heap | Remove optional components; skip `captive_portal`/AP if not needed; check logs for free heap; use the D1 mini (38.9 % static RAM) if headroom matters more than speed/pace. |
| Yellow/Purple sliders do nothing while an effect runs | That effect drives P/Y per pixel (Golden Hour, UV Wave, Hex Wave, Ember, Full Load, Channel ID) | Switch to manual mode / an RGBW effect, or use another effect. |
| Purple UV Level at 100 % barely visible | 395 nm is mostly outside human vision | Use a phone camera or fluorescent material to confirm; this is normal. |
| D1 mini forgets sliders/light state after power cycle | `restore_from_flash` disabled or flash write interval | Keep `restore_from_flash: true` in `lpd8806-string-d1mini.yaml`; wait ~10 s after a change before pulling power. |
| `esphome config` rejects `power_estimation`, `color_correct` or non-MODE0 `spi_mode` | `lpd8806_hex` implements its own six-channel limiter and requires SPI mode 0 | Remove those keys; use `max_current_ma` / `ma_per_channel` and omit `spi_mode` (or `MODE0`). |
| Compile error: component/platform not found | YAML not using the complete board file, or GitHub unreachable at the clone step | Use the complete `lpd8806-string-s2mini.yaml` / `-d1mini.yaml` from `esphome/`; it pulls `lpd8806_hex` from GitHub via `external_components`. For local driver edits, switch that block to `type: local, path: components` while running from `esphome/`. |
| OTA update fails | Run from a folder without matching `secrets.yaml`, or API key changed | Run `esphome run lpd8806-string-<board>.yaml` from `esphome/`, same LAN; there is no plaintext web-server OTA. When in doubt, flash over USB. |

## 7. Design notes, component internals and sources

### How `lpd8806_hex` works

- **Buffer:** 10 addressable RGBW pixels (`light.static_led_buffer(..., 4)`), 4
  bytes per LED + 1 effect byte. ESPHome’s `AddressableLight` correction applies
  gamma, master brightness, state and transitions to RGBW.
- **P/Y extras:** two `number` entities (0–100 %) are read as logical 0–255
  levels. `write_state()` runs them through the same `ESPColorCorrection` and
  local brightness as the W channel, so they scale and fade with the light.
  Custom effects call `set_extra(it, index, yellow, purple)` to write per-pixel
  Y and P; these values are tied to the active effect index and ignored once
  another effect or manual mode becomes active.
- **Current limiter:** all six 8-bit levels become 7-bit (`(raw * 127 + 127) /
  255`), summed; `estimated_ma = leds * idle_ma_per_led + sum(level7) *
  ma_per_channel / 127`. If `max_current_ma` would be exceeded, every level is
  multiplied by `(max_current_ma - idle) / channel_ma` and floored. The template
  sensors read the resulting estimate via `lpd8806_hex::estimated_current_ma()`.
- **SPI frame:** for each LED, output bytes for OUT1..OUT6 are
  `0x80 | levels[channel_order[out]]`; then at least 4 zero bytes (latch/reset
  margin; for 10 drivers that makes a 64-byte frame). SPI is mode 0, MSB first,
  default 2 MHz. Send is write-only (no MISO/CS).
- **Why not `fastled_spi`?** FastLED only models 3 bytes per pixel for LPD8806
  and would treat 10 physical LEDs as 20 RGB pixels without a clean six-channel
  semantic or a six-channel current cap. `fastled_spi` also requires the Arduino
  framework, whereas this component uses ESPHome’s portable `spi` bus and works
  on ESP-IDF (S2 Mini) and Arduino (ESP8266).

### Sources consulted (December 2026)

- [LPD8803/8806 datasheet (English)](https://cdn-shop.adafruit.com/datasheets/lpd8806+english.pdf):
  6 constant-current outputs (18 mA default), VCC 3.3–5.5 V, 20 MHz max clock,
  SDI/SCLK1/SDO/SCLK0, OMOD/PMODE, 10 µF decoupling recommendation, cascade >2000
  pixels.
- [Adafruit LPD8806 strip guide](https://learn.adafruit.com/digital-led-strip?view=all)
  and [library source](https://github.com/adafruit/LPD8806): protocol details,
  latch/reset zero bytes, SPI mode 0, 2 MHz practical clock, 120 mA per 2-LED
  segment, input/output end labels, colour-order notes.
- [ESPHome SPI bus](https://esphome.io/components/spi/),
  [Light component](https://esphome.io/components/light/) and
  [external components](https://esphome.io/components/external_components/)
  documentation: `SPIDevice`, `AddressableLight`, `light.static_led_buffer`,
  effects, restore state, `flag` APIs used in `light.py`/C++.
- [WEMOS LOLIN S2 Mini](https://www.wemos.cc/en/latest/s2/s2_mini.html),
  [S2 Mini pinout](https://chiptron.eu/pinouts/lolin-s2-mini-pinout) and
  [Arduino S2 Mini pins_arduino.h](https://github.com/espressif/arduino-esp32/blob/master/variants/lolin_s2_mini/pins_arduino.h):
  IO11 = MOSI, IO7 = SCK, GPIO15 = LED, native USB-C CDC.
- [WEMOS LOLIN D1 mini](https://www.wemos.cc/en/latest/d1/d1_mini.html):
  ESP8266, CH340 USB-serial, 3.3 V logic, 5 V pin; ESP8266 Arduino hardware SPI
  uses GPIO13 (MOSI) / GPIO14 (SCLK).
- RGBWPY 6-in-1 naming and wavelengths:
  [SUPERCAN B4206 (RGBW+P+Y; P = 395 nm UV, Y = 589 nm amber)](https://www.supercanlight.com/led-bar-b4205-b4206),
  [BEAMZ JB60R (Red, Green, Blue, White, Purple, Yellow)](https://stage-one.co.za/product/beamz-jb60r-led-jelly-ball-6x-1w-rgbwpy),
  [XMLITE BP60 RGBWPY 6-in-1 par](https://xmlitelighting.com/products/par-lights-12-high-brightness-7w-led-beads-rgbwpy-6-in-1-bp60).
