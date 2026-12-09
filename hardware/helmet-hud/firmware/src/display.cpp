#include "display.h"

#include <Arduino.h>
#include <U8g2lib.h>

#include "pins.h"

// The cube and lens may flip the image. If the text reads mirrored through the
// optics, change this to U8G2_MIRROR, U8G2_R2 or U8G2_MIRROR_VERTICAL.
// Not yet checked against a real pod.
#ifndef HUD_DISPLAY_ROTATION
#define HUD_DISPLAY_ROTATION U8G2_R0
#endif

namespace display {
namespace {

U8G2_SSD1306_64X32_1F_F_HW_I2C oled(HUD_DISPLAY_ROTATION, U8X8_PIN_NONE,
                                    PIN_I2C_SCL, PIN_I2C_SDA);

// Only about the middle 44 x 32 pixels are visible through the 12.7 mm cube,
// so everything is drawn centred on (32, 16) and kept under 44 px wide.
constexpr int kCentreX = 32;

void drawCentred(const char* text, int baseline_y) {
    const int width = oled.getStrWidth(text);
    oled.drawStr(kCentreX - width / 2, baseline_y, text);
}

// Arrows fit a 20 x 11 box centred on (32, 24).
void drawArrow(hud::Side side) {
    switch (side) {
        case hud::Side::Left:
            oled.drawTriangle(22, 24, 30, 18, 30, 30);
            oled.drawBox(30, 22, 12, 5);
            break;
        case hud::Side::Right:
            oled.drawTriangle(42, 24, 34, 18, 34, 30);
            oled.drawBox(22, 22, 12, 5);
            break;
        case hud::Side::Ahead:
            oled.drawTriangle(32, 17, 24, 24, 40, 24);
            oled.drawBox(30, 24, 5, 7);
            break;
        case hud::Side::None:
            break;
    }
}

}  // namespace

void begin() {
    oled.setI2CAddress(OLED_I2C_ADDRESS << 1);
    oled.begin();
    oled.setContrast(255);  // the cube passes only half the light
    oled.clearBuffer();
    oled.sendBuffer();
}

void show(hud::State state, hud::Side side) {
    oled.clearBuffer();
    switch (state) {
        case hud::State::Monitor:
            break;  // clear glass
        case hud::State::Caution:
            oled.setFont(u8g2_font_7x13B_tr);
            if (side == hud::Side::None) {
                drawCentred("AWAS", 21);
            } else {
                drawCentred("AWAS", 13);
                drawArrow(side);
            }
            break;
        case hud::State::Unavailable:
            oled.setFont(u8g2_font_6x12_tr);
            drawCentred("-- X --", 20);
            break;
    }
    oled.sendBuffer();
}

void sleep() {
    oled.clearBuffer();
    oled.sendBuffer();
    oled.setPowerSave(1);
}

}  // namespace display
