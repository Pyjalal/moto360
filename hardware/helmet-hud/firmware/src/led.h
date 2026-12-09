// Amber light bar (PWM) with automatic dimming from the light sensor.
#pragma once

#include <cstdint>

#include "hudcore.h"

namespace led {

void begin();
// Call every loop. `ambient_mv` is the light sensor voltage.
void update(hud::State state, uint32_t now_ms, uint16_t ambient_mv);
void off();

}  // namespace led
