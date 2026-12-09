#include "ble_link.h"

#include <Arduino.h>
#include <NimBLEDevice.h>

#include <cstring>

namespace ble_link {
namespace {

const char* const kDeviceName = "MOTO360-HUD";
const char* const kServiceUuid = "6d360001-4d4f-544f-3336-300000000001";
const char* const kCautionUuid = "6d360002-4d4f-544f-3336-300000000001";
const char* const kStatusUuid = "6d360003-4d4f-544f-3336-300000000001";

QueueHandle_t rx_queue = nullptr;
NimBLECharacteristic* status_char = nullptr;
volatile bool link_up = false;
volatile bool link_lost = false;

// Callbacks run on the NimBLE host task. They only hand data to the main
// loop; the state machine is never touched from here.
class ServerCallbacks : public NimBLEServerCallbacks {
    void onConnect(NimBLEServer*) override { link_up = true; }

    void onDisconnect(NimBLEServer*) override {
        link_up = false;
        link_lost = true;
        NimBLEDevice::startAdvertising();
    }
};

class CautionCallbacks : public NimBLECharacteristicCallbacks {
    void onWrite(NimBLECharacteristic* characteristic) override {
        const NimBLEAttValue value = characteristic->getValue();
        Rx rx;
        rx.len = value.length();
        rx.t_ms = millis();
        memset(rx.data, 0, sizeof(rx.data));
        memcpy(rx.data, value.data(), rx.len < sizeof(rx.data) ? rx.len : sizeof(rx.data));
        xQueueSend(rx_queue, &rx, 0);  // dropped if the main loop is not keeping up
    }
};

ServerCallbacks server_callbacks;
CautionCallbacks caution_callbacks;

}  // namespace

void begin() {
    if (rx_queue == nullptr) rx_queue = xQueueCreate(8, sizeof(Rx));
    xQueueReset(rx_queue);
    link_up = false;
    link_lost = false;

    NimBLEDevice::init(kDeviceName);

    NimBLEServer* server = NimBLEDevice::createServer();
    server->setCallbacks(&server_callbacks, false);
    server->advertiseOnDisconnect(false);  // restarted explicitly in onDisconnect

    NimBLEService* service = server->createService(kServiceUuid);
    NimBLECharacteristic* caution = service->createCharacteristic(
        kCautionUuid, NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_NR);
    caution->setCallbacks(&caution_callbacks);
    status_char = service->createCharacteristic(
        kStatusUuid, NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::NOTIFY);
    const uint8_t boot_status[4] = {2, 255, 0, 0};  // unavailable, battery unknown
    status_char->setValue(boot_status, sizeof(boot_status));
    service->start();

    // A 128-bit service UUID and the name do not both fit in one 31-byte
    // advertisement, so the name goes in the scan response.
    NimBLEAdvertising* advertising = NimBLEDevice::getAdvertising();
    advertising->addServiceUUID(kServiceUuid);
    advertising->setScanResponse(true);
    advertising->start();
}

void end() {
    NimBLEDevice::deinit(true);
    status_char = nullptr;
    link_up = false;
}

bool pollRx(Rx& out) {
    return rx_queue != nullptr && xQueueReceive(rx_queue, &out, 0) == pdTRUE;
}

bool takeLinkLost() {
    if (!link_lost) return false;
    link_lost = false;
    return true;
}

bool connected() { return link_up; }

void publishStatus(const uint8_t status[4]) {
    if (status_char == nullptr) return;
    status_char->setValue(status, 4);
    if (link_up) status_char->notify();
}

}  // namespace ble_link
