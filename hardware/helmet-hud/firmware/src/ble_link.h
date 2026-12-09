// Bluetooth LE GATT server per firmware/PROTOCOL.md.
#pragma once

#include <cstddef>
#include <cstdint>

namespace ble_link {

struct Rx {
    uint8_t data[16];
    size_t len;        // real length written by the phone (may exceed 16)
    uint32_t t_ms;     // millis() at receipt
};

void begin();
void end();

// Next message written to the caution characteristic, if any.
bool pollRx(Rx& out);

// True once after each disconnect.
bool takeLinkLost();

bool connected();

// Sets the status characteristic value and notifies a subscribed phone.
void publishStatus(const uint8_t status[4]);

}  // namespace ble_link
