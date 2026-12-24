#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

#include "esphome/components/light/addressable_light.h"
#include "esphome/components/number/number.h"
#include "esphome/components/spi/spi.h"
#include "esphome/core/color.h"
#include "esphome/core/component.h"
#include "esphome/core/log.h"

namespace esphome::lpd8806_hex {

ESPHOME_LOG_TAG(TAG, "lpd8806_hex");

static constexpr uint8_t CHANNEL_COUNT = 6;

/// Semantic channel order used inside the driver. Letters match ``channel_order``.
enum ChannelIndex : uint8_t {
  CH_R = 0,
  CH_G = 1,
  CH_B = 2,
  CH_W = 3,
  CH_Y = 4,   ///< Yellow / amber emitter
  CH_UV = 5,  ///< Ultraviolet emitter
};

/**
 * LPD8806 light output for 6-channel LEDs (one LED per LPD8806 driver).
 *
 * The ESPHome-facing pixel buffer is RGBW (4 channels). Y and UV are extra
 * per-LED channels that are:
 *   - taken uniformly from two global number entities (yellow_level / uv_level), or
 *   - supplied per pixel by custom effects through set_extra_channels() / set_extra().
 *
 * write_state() reads the corrected RGBW raw buffer, applies the same gamma and
 * master-brightness correction to Y/UV, enforces max_current_ma across all six
 * channels, maps channels to OUT1..OUT6 and transmits over SPI.
 */
class Lpd8806HexLight : public light::AddressableLight,
                        public spi::SPIDevice<spi::BIT_ORDER_MSB_FIRST, spi::CLOCK_POLARITY_LOW,
                                              spi::CLOCK_PHASE_LEADING, spi::DATA_RATE_2MHZ> {
 public:
  explicit Lpd8806HexLight(uint16_t num_leds);

  // --- Configuration (called from generated code) ---------------------------
  /// Static RGBW buffer from light.static_led_buffer(output_id, num_leds, 4).
  void set_buffer(uint8_t *buffer) { this->internal_accessor_.set_buffer(buffer, this->num_leds_); }
  /// out1..out6: semantic ChannelIndex values for physical outputs OUT1..OUT6.
  void set_channel_order(uint8_t out1, uint8_t out2, uint8_t out3, uint8_t out4, uint8_t out5, uint8_t out6);
  void set_yellow_number(number::Number *number) { this->yellow_number_ = number; }
  void set_uv_number(number::Number *number) { this->uv_number_ = number; }
  void set_ma_per_channel(float ma) { this->ma_per_channel_ = ma; }
  void set_idle_ma_per_led(float ma) { this->idle_ma_per_led_ = ma; }
  void set_max_current_ma(float ma) { this->max_current_ma_ = ma; }

  // --- ESPHome Component / AddressableLight API -----------------------------
  void setup() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::IO; }
  int32_t size() const override { return this->num_leds_; }
  light::LightTraits get_traits() override;
  void write_state(light::LightState *state) override;
  void clear_effect_data() override { this->internal_accessor_.clear_effect_data(this->num_leds_); }

  // --- Diagnostics / helpers for YAML effects --------------------------------
  /// Estimated LED current of the last transmitted frame, including idle draw.
  float get_estimated_current_ma() const { return this->last_estimated_ma_; }
  uint16_t get_num_leds() const { return this->num_leds_; }
  uint8_t get_channel_order(uint8_t output) const { return this->channel_order_[output]; }

  /**
   * Set per-pixel logical levels (0..255, before gamma/brightness) for the Y and
   * UV emitters. Only honoured while the effect that called this is still the
   * active effect; manual mode and native effects fall back to the global
   * yellow/UV number levels.
   */
  void set_extra_channels(int32_t index, uint8_t yellow, uint8_t uv);

 protected:
  void update_uniform_levels_();
  uint8_t number_to_logical_(number::Number *number) const;
  void register_number_callbacks_();

  light::CorrectedBufferColorAccessor internal_accessor_{
      nullptr, nullptr, {CH_R, CH_G, CH_B, CH_W}, &this->correction_};

  uint16_t num_leds_{0};
  std::array<uint8_t, CHANNEL_COUNT> channel_order_{};
  number::Number *yellow_number_{nullptr};
  number::Number *uv_number_{nullptr};

  /// Effect index that last wrote per-pixel Y/UV data; 0 means none.
  uint32_t extras_effect_index_{0};
  std::vector<uint8_t> extra_yellow_;
  std::vector<uint8_t> extra_uv_;

  /// Scratch buffers (allocated once in the constructor).
  std::vector<uint8_t> levels_;  ///< 7-bit levels, layout [led][semantic channel]
  std::vector<uint8_t> frame_;   ///< SPI bytes: 6 bytes/led followed by latch zeros
  uint16_t latch_bytes_{0};

  // Current model
  float ma_per_channel_{18.0f};
  float idle_ma_per_led_{1.0f};
  float max_current_ma_{NAN};
  float last_estimated_ma_{0.0f};

  // Global extra-channel levels (logical 0..255), refreshed from the number entities.
  uint8_t uniform_yellow_logical_{0};
  uint8_t uniform_uv_logical_{0};
};

/// Helper for addressable_lambda effects: set one LED's Y and UV levels (logical 0..255).
/// Example: esphome::lpd8806_hex::set_extra(it, i, y, uv);
inline void set_extra(light::AddressableLight &it, int32_t index, uint8_t yellow, uint8_t uv) {
  static_cast<Lpd8806HexLight &>(it).set_extra_channels(index, yellow, uv);
}

/// Helper for template sensors: estimated LED current (mA) of the last frame.
inline float estimated_current_ma(light::LightState *state) {
  if (state == nullptr)
    return 0.0f;
  auto *output = state->get_output();
  if (output == nullptr)
    return 0.0f;
  return static_cast<Lpd8806HexLight *>(output)->get_estimated_current_ma();
}

}  // namespace esphome::lpd8806_hex
