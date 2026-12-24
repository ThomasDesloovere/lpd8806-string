#include "lpd8806_hex.h"

namespace esphome::lpd8806_hex {

Lpd8806HexLight::Lpd8806HexLight(uint16_t num_leds) : num_leds_(num_leds) {
  this->channel_order_ = {CH_R, CH_G, CH_B, CH_W, CH_P, CH_Y};
  this->extra_yellow_.assign(num_leds, 0);
  this->extra_purple_.assign(num_leds, 0);
  this->levels_.assign(static_cast<size_t>(num_leds) * CHANNEL_COUNT, 0);

  // LPD8806 needs zero (high-bit-clear) bytes after the payload to reset/latch.
  // FastLED sends ceil(data_bytes / 64) zeros; at least four gives margin on
  // wires and makes a 10-driver frame exactly 64 bytes.
  const size_t data_bytes = static_cast<size_t>(num_leds) * CHANNEL_COUNT;
  const size_t latch = std::max<size_t>(4, (data_bytes + 63) / 64);
  this->latch_bytes_ = static_cast<uint16_t>(latch);
  this->frame_.assign(data_bytes + latch, 0);
}

void Lpd8806HexLight::set_channel_order(uint8_t out1, uint8_t out2, uint8_t out3, uint8_t out4, uint8_t out5,
                                        uint8_t out6) {
  this->channel_order_ = {out1, out2, out3, out4, out5, out6};
}

light::LightTraits Lpd8806HexLight::get_traits() {
  light::LightTraits traits;
  traits.set_supported_color_modes({light::ColorMode::RGB_WHITE, light::ColorMode::WHITE});
  return traits;
}

uint8_t Lpd8806HexLight::number_to_logical_(number::Number *number) const {
  if (number == nullptr || std::isnan(number->state))
    return 0;
  const float percent = std::clamp(number->state, 0.0f, 100.0f);
  return static_cast<uint8_t>(lroundf(percent * 2.55f));
}

void Lpd8806HexLight::update_uniform_levels_() {
  this->uniform_yellow_logical_ = this->number_to_logical_(this->yellow_number_);
  this->uniform_purple_logical_ = this->number_to_logical_(this->purple_number_);
}

void Lpd8806HexLight::register_number_callbacks_() {
  // Number components publish their restored values during setup, which can run
  // before the LightState calls setup_state() (state_parent_ is still null then).
  if (this->yellow_number_ != nullptr) {
    this->yellow_number_->add_on_state_callback([this](float) {
      this->update_uniform_levels_();
      if (this->state_parent_ != nullptr)
        this->schedule_show();
    });
  }
  if (this->purple_number_ != nullptr) {
    this->purple_number_->add_on_state_callback([this](float) {
      this->update_uniform_levels_();
      if (this->state_parent_ != nullptr)
        this->schedule_show();
    });
  }
}

void Lpd8806HexLight::setup() {
  this->spi_setup();
  this->update_uniform_levels_();
  this->register_number_callbacks_();

  if (!std::isnan(this->max_current_ma_)) {
    const float idle_ma = static_cast<float>(this->num_leds_) * this->idle_ma_per_led_;
    if (this->max_current_ma_ <= idle_ma) {
      ESP_LOGW(TAG, "max_current_ma (%u mA) does not cover the idle draw (%u mA); LEDs are held off",
               static_cast<unsigned>(this->max_current_ma_), static_cast<unsigned>(idle_ma));
    }
  }

  // Prime the bus and outputs with a black frame so the first SPI transfer is deterministic.
  std::fill(this->frame_.begin(), this->frame_.end(), 0);
  for (size_t i = 0; i < static_cast<size_t>(this->num_leds_) * CHANNEL_COUNT; i++) {
    this->frame_[i] = 0x80;  // 7-bit zero for every channel
  }
  this->enable();
  this->write_array(this->frame_.data(), this->frame_.size());
  this->disable();
}

void Lpd8806HexLight::dump_config() {
  static const char CHANNEL_NAMES[CHANNEL_COUNT + 1] = "RGBWPY";
  char order[CHANNEL_COUNT + 1];
  for (uint8_t i = 0; i < CHANNEL_COUNT; i++) {
    order[i] = CHANNEL_NAMES[this->channel_order_[i]];
  }
  order[CHANNEL_COUNT] = '\0';

  ESP_LOGCONFIG(TAG, "LPD8806 6-channel light:");
  ESP_LOGCONFIG(TAG, "  LEDs: %u (one 6-channel LED per LPD8806; %u data + %u latch bytes)",
                static_cast<unsigned>(this->num_leds_),
                static_cast<unsigned>(static_cast<uint32_t>(this->num_leds_) * CHANNEL_COUNT),
                static_cast<unsigned>(this->latch_bytes_));
  ESP_LOGCONFIG(TAG, "  Channel order (OUT1..OUT6): %s", order);
  ESP_LOGCONFIG(TAG, "  Current model: %u mA/channel, %u mA idle/LED",
                static_cast<unsigned>(this->ma_per_channel_),
                static_cast<unsigned>(this->idle_ma_per_led_));
  if (std::isnan(this->max_current_ma_)) {
    ESP_LOGCONFIG(TAG, "  Current limit: disabled");
  } else {
    ESP_LOGCONFIG(TAG, "  Current limit: %u mA (all six channels)", static_cast<unsigned>(this->max_current_ma_));
  }
}

void Lpd8806HexLight::set_extra_channels(int32_t index, uint8_t yellow, uint8_t purple) {
  if (index < 0 || index >= this->num_leds_ || this->state_parent_ == nullptr)
    return;
  // Tie per-pixel data to the active effect, so switching back to manual mode or
  // to a native effect (another effect index) uses the global Y/P levels again.
  this->extras_effect_index_ = this->state_parent_->get_current_effect_index();
  this->extra_yellow_[index] = yellow;
  this->extra_purple_[index] = purple;
}

void Lpd8806HexLight::write_state(light::LightState *state) {
  // Template numbers restore at setup; read them again in case write_state runs first.
  this->update_uniform_levels_();

  const uint32_t active_effect = state != nullptr ? state->get_current_effect_index() : 0;
  const bool use_effect_extras = this->extras_effect_index_ != 0 && active_effect == this->extras_effect_index_;

  // Pass 1: collect final 0..255 levels from the corrected RGBW buffer plus P/Y,
  // convert to LPD8806's 7-bit range, and sum all channels for the current model.
  uint32_t level_sum = 0;
  for (uint16_t i = 0; i < this->num_leds_; i++) {
    const Color raw = this->get(i).get_raw();
    const uint8_t yellow_logical = use_effect_extras ? this->extra_yellow_[i] : this->uniform_yellow_logical_;
    const uint8_t purple_logical = use_effect_extras ? this->extra_purple_[i] : this->uniform_purple_logical_;
    // RGBW raw values already passed through correction_; apply the same gamma,
    // master brightness and state to P/Y.
    const uint8_t purple_raw = this->correction_.color_correct_white(purple_logical);
    const uint8_t yellow_raw = this->correction_.color_correct_white(yellow_logical);

    const uint8_t raw_channels[CHANNEL_COUNT] = {raw.r, raw.g, raw.b, raw.w, purple_raw, yellow_raw};
    const size_t base = static_cast<size_t>(i) * CHANNEL_COUNT;
    for (uint8_t ch = 0; ch < CHANNEL_COUNT; ch++) {
      // 8-bit -> 7-bit, rounded to nearest: 0 -> 0, 255 -> 127.
      const uint8_t level = static_cast<uint8_t>((static_cast<uint16_t>(raw_channels[ch]) * 127u + 127u) / 255u);
      this->levels_[base + ch] = level;
      level_sum += level;
    }
  }

  // Pass 2: enforce max_current_ma across RGBW + Y + UV. Idle draw is fixed, so
  // the remaining budget scales every 7-bit channel uniformly (rounded down).
  const float idle_ma = static_cast<float>(this->num_leds_) * this->idle_ma_per_led_;
  const float full_channel_ma = static_cast<float>(level_sum) * this->ma_per_channel_ / 127.0f;
  float estimated_ma = idle_ma + full_channel_ma;
  if (!std::isnan(this->max_current_ma_)) {
    if (this->max_current_ma_ <= idle_ma) {
      std::fill(this->levels_.begin(), this->levels_.end(), 0);
      level_sum = 0;
      estimated_ma = idle_ma;
    } else if (estimated_ma > this->max_current_ma_) {
      const float budget_ma = this->max_current_ma_ - idle_ma;
      const float scale = budget_ma / full_channel_ma;
      level_sum = 0;
      for (auto &level : this->levels_) {
        level = static_cast<uint8_t>(static_cast<float>(level) * scale);
        level_sum += level;
      }
      estimated_ma = idle_ma + static_cast<float>(level_sum) * this->ma_per_channel_ / 127.0f;
    }
  }
  this->last_estimated_ma_ = estimated_ma;

  // Pass 3: map semantic channels -> physical OUT1..OUT6, set the MSB, append latch zeros.
  const size_t data_bytes = static_cast<size_t>(this->num_leds_) * CHANNEL_COUNT;
  for (uint16_t i = 0; i < this->num_leds_; i++) {
    const size_t base = static_cast<size_t>(i) * CHANNEL_COUNT;
    for (uint8_t out = 0; out < CHANNEL_COUNT; out++) {
      const uint8_t level = this->levels_[base + this->channel_order_[out]];
      this->frame_[base + out] = static_cast<uint8_t>(0x80u | level);
    }
  }
  std::fill(this->frame_.begin() + data_bytes, this->frame_.end(), 0);

  this->enable();
  this->write_array(this->frame_.data(), this->frame_.size());
  this->disable();
}

}  // namespace esphome::lpd8806_hex
