// GPIO map for the helmet HUD board (hardware/helmet-hud/README.md).
#pragma once

constexpr int PIN_VBAT_SENSE = 0;   // battery through R14/R15, 220k/220k
constexpr int PIN_LIGHT = 1;        // ALS-PT19 emitter across 10k to ground
constexpr int PIN_BUTTON = 3;       // to ground, 10k pull-up on the board
constexpr int PIN_LED_PWM = 4;      // amber bar, N-FET gate, active high
constexpr int PIN_I2S_BCLK = 5;
constexpr int PIN_I2C_SCL = 6;
constexpr int PIN_I2C_SDA = 7;
constexpr int PIN_CHARGE_STATUS = 10;  // TP4056 CHRG, open drain, low = charging
constexpr int PIN_I2S_LRCLK = 20;
constexpr int PIN_I2S_DIN = 21;     // into the MAX98357A

constexpr int OLED_I2C_ADDRESS = 0x3C;

// VBAT_SENSE = VBAT * R15 / (R14 + R15) = VBAT / 2
constexpr int VBAT_DIVIDER_NUM = 2;
constexpr int VBAT_DIVIDER_DEN = 1;
