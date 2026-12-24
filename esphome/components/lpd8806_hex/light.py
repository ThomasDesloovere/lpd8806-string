"""LPD8806 light platform for strings of 6-channel LEDs (one RGBWPY LED per driver).

Each LPD8806 has six constant-current outputs (OUT1..OUT6). A normal RGB strip
uses them as two RGB pixels; here each driver uses all six outputs for one
6-in-1 LED labeled RGBWPY: R, G, B, W, P (purple/UV ~395 nm), Y (yellow/amber
~589 nm).

ESPHome's AddressableLight model has at most four channels (RGBW), so this
component:

  * exposes 10 addressable RGBW pixels to ESPHome/Home Assistant and all
    native addressable effects;
  * keeps Y and P as extra channels: two global number entities provide a
    uniform Y/P wash, and custom effects can write per-pixel Y/P levels with
    the C++ helper ``lpd8806_hex::set_extra(it, index, yellow, purple)``;
  * encodes all six 7-bit channels per LED over SPI in the configured
    ``channel_order`` (OUT1..OUT6, default RGBWPY) with LPD8806 latch bytes;
  * enforces its own current cap across all six channels (ESPHome's built-in
    four-channel power_estimation does not know about P/Y).
"""

from __future__ import annotations

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import light, number, spi
from esphome.const import CONF_NUM_LEDS, CONF_OUTPUT_ID
from esphome.types import ConfigType

DEPENDENCIES = ["spi"]
CODEOWNERS = []

lpd8806_hex_ns = cg.esphome_ns.namespace("lpd8806_hex")
Lpd8806HexLight = lpd8806_hex_ns.class_(
    "Lpd8806HexLight", light.AddressableLight, spi.SPIDevice
)

CONF_CHANNEL_ORDER = "channel_order"
CONF_YELLOW_LEVEL = "yellow_level"
CONF_PURPLE_LEVEL = "purple_level"
CONF_MA_PER_CHANNEL = "ma_per_channel"
CONF_IDLE_MA_PER_LED = "idle_ma_per_led"
CONF_MAX_CURRENT_MA = "max_current_ma"

# Semantic channel codes understood by the C++ side (channel_order_).
# P = purple/UV (395 nm), Y = yellow/amber (589 nm), matching an RGBWPY LED label.
CHANNEL_CODES = {"R": 0, "G": 1, "B": 2, "W": 3, "P": 4, "Y": 5}


def validate_channel_order(value):
    """Validate a permutation of RGBWPY (positions = LPD8806 OUT1..OUT6)."""
    value = cv.string_strict(value).upper()
    if len(value) != 6 or sorted(value) != sorted(CHANNEL_CODES):
        raise cv.Invalid(
            "channel_order must contain six channels, each of R, G, B, W, P, Y "
            "exactly once (for example RGBWPY = OUT1:R, OUT2:G, OUT3:B, OUT4:W, "
            "OUT5:P/purple-UV 395 nm, OUT6:Y/yellow-amber 589 nm)"
        )
    return value


def _validate_options(config: ConfigType) -> ConfigType:
    for key in ("power_estimation", "power_supply", "color_correct"):
        if key in config:
            raise cv.Invalid(
                f"'{key}' is not supported by lpd8806_hex; it only models four RGBW "
                "channels. Use ma_per_channel / idle_ma_per_led / max_current_ma "
                "for current limiting."
            )
    # LPD8806 samples on the rising clock edge with clock idle low: SPI mode 0.
    if "spi_mode" in config and config["spi_mode"] != spi.SPI_MODE_OPTIONS["MODE0"]:
        raise cv.Invalid(
            "lpd8806_hex requires SPI mode 0 (data sampled on the rising clock edge); "
            "leave spi_mode at MODE0 or omit it"
        )
    return config


CONFIG_SCHEMA = cv.All(
    light.light_schema(Lpd8806HexLight, light.LightType.ADDRESSABLE)
    .extend(
        {
            cv.Required(CONF_NUM_LEDS): cv.positive_not_null_int,
            cv.Optional(CONF_CHANNEL_ORDER, default="RGBWPY"): validate_channel_order,
            cv.Optional(CONF_YELLOW_LEVEL): cv.use_id(number.Number),
            cv.Optional(CONF_PURPLE_LEVEL): cv.use_id(number.Number),
            cv.Optional(CONF_MA_PER_CHANNEL, default=18.0): cv.positive_float,
            cv.Optional(CONF_IDLE_MA_PER_LED, default=1.0): cv.float_range(min=0.0),
            cv.Optional(CONF_MAX_CURRENT_MA): cv.positive_not_null_float,
        }
    )
    .extend(spi.spi_device_schema(False, "2MHz")),
    _validate_options,
)

FINAL_VALIDATE_SCHEMA = spi.final_validate_device_schema(
    "lpd8806_hex", require_mosi=True, require_miso=False
)


async def to_code(config: ConfigType) -> None:
    var = cg.new_Pvariable(config[CONF_OUTPUT_ID], config[CONF_NUM_LEDS])
    await light.register_light(var, config)
    await spi.register_spi_device(var, config, write_only=True)
    await cg.register_component(var, config)

    # 4 colour channels (RGBW) + 1 effect byte per LED, laid out by light.static_led_buffer.
    buffer = light.static_led_buffer(config[CONF_OUTPUT_ID], config[CONF_NUM_LEDS], 4)
    cg.add(var.set_buffer(buffer))

    order = [CHANNEL_CODES[channel] for channel in config[CONF_CHANNEL_ORDER]]
    cg.add(var.set_channel_order(*order))
    cg.add(var.set_ma_per_channel(config[CONF_MA_PER_CHANNEL]))
    cg.add(var.set_idle_ma_per_led(config[CONF_IDLE_MA_PER_LED]))
    if CONF_MAX_CURRENT_MA in config:
        cg.add(var.set_max_current_ma(config[CONF_MAX_CURRENT_MA]))
    if CONF_YELLOW_LEVEL in config:
        cg.add(var.set_yellow_number(await cg.get_variable(config[CONF_YELLOW_LEVEL])))
    if CONF_PURPLE_LEVEL in config:
        cg.add(var.set_purple_number(await cg.get_variable(config[CONF_PURPLE_LEVEL])))
