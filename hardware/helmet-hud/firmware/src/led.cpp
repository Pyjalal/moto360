#include "led.h"

#include <Arduino.h>

#include "pins.h"

namespace led {
namespace {

constexpr int kChannel = 0;
constexpr int kFreqHz = 5000;
constexpr int kBits = 10;
constexpr uint32_t kMaxDuty = (1u << kBits) - 1;

// Light sensor voltage mapped to a brightness ceiling. Uncalibrated guesses:
// the ALS-PT19 into 10k gives a few millivolts in the dark and saturates near
// the rail in daylight.
constexpr uint16_t kDarkMv = 50;
constexpr uint16_t kBrightMv = 1500;
constexpr uint32_t kDarkCeiling = kMaxDuty / 5;  // 20 % at night
constexpr uint32_t kBrightCeiling = kMaxDuty;

constexpr uint32_t kCautionPeriodMs = 500;       // 2 Hz pulse
constexpr uint32_t kUnavailablePeriodMs = 2000;  // slow blink
constexpr uint32_t kUnavailableOnMs = 250;

void write(uint32_t duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcWrite(PIN_LED_PWM, duty);
#else
    ledcWrite(kChannel, duty);
#endif
}

uint32_t ceilingFor(uint16_t ambient_mv) {
    if (ambient_mv <= kDarkMv) return kDarkCeiling;
    if (ambient_mv >= kBrightMv) return kBrightCeiling;
    return kDarkCeiling + (kBrightCeiling - kDarkCeiling) *
                              (uint32_t)(ambient_mv - kDarkMv) / (kBrightMv - kDarkMv);
}

}  // namespace

void begin() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcAttachChannel(PIN_LED_PWM, kFreqHz, kBits, kChannel);
#else
    ledcSetup(kChannel, kFreqHz, kBits);
    ledcAttachPin(PIN_LED_PWM, kChannel);
#endif
    write(0);
}

void update(hud::State state, uint32_t now_ms, uint16_t ambient_mv) {
    const uint32_t ceiling = ceilingFor(ambient_mv);
    uint32_t duty = 0;
    switch (state) {
        case hud::State::Monitor:
            duty = 0;
            break;
        case hud::State::Caution: {
            // Triangle wave between 15 % and 100 % of the ceiling.
            const uint32_t phase = now_ms % kCautionPeriodMs;
            const uint32_t half = kCautionPeriodMs / 2;
            const uint32_t ramp = phase < half ? phase : kCautionPeriodMs - phase;
            const uint32_t floor_duty = ceiling * 15 / 100;
            duty = floor_duty + (ceiling - floor_duty) * ramp / half;
            break;
        }
        case hud::State::Unavailable:
            // The bar is wired as one PWM net, so "one LED level" is done as
            // a dim level rather than a single lit LED.
            duty = (now_ms % kUnavailablePeriodMs) < kUnavailableOnMs ? ceiling / 4 : 0;
            break;
    }
    write(duty);
}

void off() { write(0); }

}  // namespace led
