// MOTO360 helmet HUD firmware for the ESP32-C3.
//
// Proposed concept. This code has never run on hardware.
//
// All decisions about what the rider sees are made by hud::Core (lib/hudcore),
// which is tested on a PC. This file only connects it to the radio, display,
// light bar, speaker, button and battery.
#include <Arduino.h>
#include <driver/gpio.h>
#include <esp_sleep.h>

#include <cstring>

#include "ble_link.h"
#include "display.h"
#include "hudcore.h"
#include "led.h"
#include "pins.h"
#include "beeper.h"

namespace {

constexpr uint32_t kLoopMs = 10;
constexpr uint32_t kSensorPeriodMs = 250;
constexpr uint32_t kDebounceMs = 30;
constexpr uint32_t kLongPressMs = 2000;
constexpr uint32_t kStatusRefreshMs = 5000;

hud::Core core;

uint16_t battery_mv = 0;   // smoothed
uint16_t ambient_mv = 0;   // smoothed
uint32_t last_sensor_ms = 0;

bool shown_valid = false;
hud::State shown_state = hud::State::Unavailable;
hud::Side shown_side = hud::Side::None;

uint8_t last_status[hud::kStatusLen] = {0xFF, 0xFF, 0xFF, 0xFF};
uint32_t last_status_ms = 0;

bool buttonDown() { return digitalRead(PIN_BUTTON) == LOW; }

uint16_t readBatteryMv() {
    uint32_t sum = 0;
    for (int i = 0; i < 8; ++i) sum += analogReadMilliVolts(PIN_VBAT_SENSE);
    return (uint16_t)(sum / 8 * VBAT_DIVIDER_NUM / VBAT_DIVIDER_DEN);
}

void sampleSensors(uint32_t now) {
    if (battery_mv != 0 && (uint32_t)(now - last_sensor_ms) < kSensorPeriodMs) return;
    last_sensor_ms = now;
    const uint16_t raw_battery = readBatteryMv();
    const uint16_t raw_ambient = (uint16_t)analogReadMilliVolts(PIN_LIGHT);
    if (battery_mv == 0) {
        battery_mv = raw_battery;
        ambient_mv = raw_ambient;
    } else {
        // Light smoothing so a tone or LED pulse does not trip low battery.
        battery_mv = (uint16_t)((battery_mv * 7u + raw_battery) / 8u);
        ambient_mv = (uint16_t)((ambient_mv * 3u + raw_ambient) / 4u);
    }
    if (battery_mv == 0) battery_mv = 1;  // 0 is reserved for "not measured"
}

[[noreturn]] void enterDeepSleep() {
    beeper::end();
    led::off();
    display::sleep();
    ble_link::end();

    // Keep the light bar FET off while asleep (the board also has a gate
    // pull-down).
    pinMode(PIN_LED_PWM, OUTPUT);
    digitalWrite(PIN_LED_PWM, LOW);
    gpio_hold_en((gpio_num_t)PIN_LED_PWM);
    gpio_deep_sleep_hold_en();

    // Wait for the button to be released, or it would wake us at once.
    while (buttonDown()) delay(10);
    delay(100);

    esp_deep_sleep_enable_gpio_wakeup(1ULL << PIN_BUTTON, ESP_GPIO_WAKEUP_GPIO_LOW);
    esp_deep_sleep_start();
    for (;;) {}
}

// After a button wake-up, stay on only if the button is held for the full
// long press. A knock in a bag then does not switch the unit on.
void confirmWakeOrSleepAgain() {
    if (esp_sleep_get_wakeup_cause() != ESP_SLEEP_WAKEUP_GPIO) return;
    const uint32_t start = millis();
    while ((uint32_t)(millis() - start) < kLongPressMs) {
        if (!buttonDown()) {
            esp_deep_sleep_enable_gpio_wakeup(1ULL << PIN_BUTTON,
                                              ESP_GPIO_WAKEUP_GPIO_LOW);
            esp_deep_sleep_start();
        }
        delay(10);
    }
}

// Short press: silence the tone that is playing (the caution itself stays on
// the display and light bar). Long press: power down.
void handleButton(uint32_t now) {
    static bool stable = false;
    static bool last_raw = false;
    static uint32_t raw_change_ms = 0;
    static uint32_t pressed_ms = 0;
    static bool ignore_until_release = false;
    static bool initialised = false;

    const bool raw = buttonDown();
    if (!initialised) {
        // A press still held from the wake-up is not an input.
        initialised = true;
        stable = last_raw = ignore_until_release = raw;
        raw_change_ms = now;
    }
    if (raw != last_raw) {
        last_raw = raw;
        raw_change_ms = now;
    }
    if ((uint32_t)(now - raw_change_ms) < kDebounceMs || raw == stable) {
        if (stable && !ignore_until_release &&
            (uint32_t)(now - pressed_ms) >= kLongPressMs) {
            enterDeepSleep();
        }
        return;
    }
    stable = raw;
    if (stable) {
        pressed_ms = now;
    } else if (ignore_until_release) {
        ignore_until_release = false;
    } else {
        beeper::stop();
    }
}

void publishStatusIfChanged(uint32_t now) {
    uint8_t status[hud::kStatusLen];
    core.status(status);
    const bool changed = memcmp(status, last_status, sizeof(status)) != 0;
    if (!changed && (uint32_t)(now - last_status_ms) < kStatusRefreshMs) return;
    memcpy(last_status, status, sizeof(status));
    last_status_ms = now;
    ble_link::publishStatus(status);
}

}  // namespace

void setup() {
    pinMode(PIN_BUTTON, INPUT_PULLUP);
    gpio_hold_dis((gpio_num_t)PIN_LED_PWM);
    gpio_deep_sleep_hold_dis();
    confirmWakeOrSleepAgain();

    Serial.begin(115200);
    pinMode(PIN_CHARGE_STATUS, INPUT_PULLUP);
    analogSetPinAttenuation(PIN_VBAT_SENSE, ADC_11db);
    analogSetPinAttenuation(PIN_LIGHT, ADC_11db);

    led::begin();
    display::begin();
    beeper::begin();
    ble_link::begin();
}

void loop() {
    ble_link::Rx rx;
    while (ble_link::pollRx(rx)) {
        const hud::Result result = core.onMessage(rx.data, rx.len, rx.t_ms);
        if (result != hud::Result::Accepted) {
            Serial.printf("dropped message: reason %u, length %u\n",
                          (unsigned)result, (unsigned)rx.len);
        }
    }
    const uint32_t now = millis();
    if (ble_link::takeLinkLost()) core.onLinkLost(now);

    sampleSensors(now);
    const hud::Output out = core.tick(now, battery_mv);

    if (out.play_caution_tone) beeper::playCaution();
    if (out.play_unavailable_tone) beeper::playUnavailable();

    if (!shown_valid || out.state != shown_state || out.side != shown_side) {
        shown_valid = true;
        shown_state = out.state;
        shown_side = out.side;
        display::show(out.state, out.side);
        Serial.printf("state %u side %u battery %u mV%s\n", (unsigned)out.state,
                      (unsigned)out.side, (unsigned)battery_mv,
                      digitalRead(PIN_CHARGE_STATUS) == LOW ? " (charging)" : "");
    }
    led::update(out.state, now, ambient_mv);
    publishStatusIfChanged(now);
    handleButton(now);

    delay(kLoopMs);
}
