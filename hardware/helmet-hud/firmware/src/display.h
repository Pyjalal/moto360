// 64x32 SSD1306 OLED seen through the beamsplitter cube.
#pragma once

#include "hudcore.h"

namespace display {

void begin();
void show(hud::State state, hud::Side side);
void sleep();

}  // namespace display
