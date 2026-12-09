// MOTO360 helmet HUD core logic.
//
// Pure C++ with no Arduino or ESP-IDF includes, so it builds and is tested on
// a PC. Implements firmware/PROTOCOL.md: message validation, the status
// message and the displayed-state machine.
#pragma once

#include <cstddef>
#include <cstdint>

namespace hud {

enum class State : uint8_t { Monitor = 0, Caution = 1, Unavailable = 2 };
enum class Side : uint8_t { None = 0, Left = 1, Right = 2, Ahead = 3 };

constexpr size_t kMessageLen = 8;
constexpr size_t kStatusLen = 4;
constexpr uint8_t kFlagMute = 0x01;
constexpr uint32_t kHeartbeatTimeoutMs = 2000;
constexpr uint16_t kLowBatteryMv = 3400;
// Low battery latches until the cell is back above this, so the display does
// not flap between states around the threshold.
constexpr uint16_t kLowBatteryClearMv = 3500;
constexpr uint8_t kBatteryUnknown = 255;

// CRC-8, polynomial 0x07, init 0x00, no reflection, no final XOR.
uint8_t crc8(const uint8_t* data, size_t len);

struct Message {
    State state = State::Monitor;
    Side side = Side::None;
    uint16_t ttl_ms = 0;
    uint16_t seq = 0;
    uint8_t flags = 0;
};

enum class Result : uint8_t {
    Accepted = 0,
    BadLength,
    BadCrc,
    BadField,
    Duplicate,  // only returned by Core::onMessage
};

// Validates and decodes an 8-byte caution message. `out` is written only on
// Result::Accepted.
Result parseMessage(const uint8_t* data, size_t len, Message& out);

// Encodes a message including its CRC. Used by tests and host tools; no
// validation is done.
void encodeMessage(const Message& msg, uint8_t out[kMessageLen]);

void encodeStatus(State state, uint8_t battery_percent, uint16_t last_seq,
                  uint8_t out[kStatusLen]);

// Rough single-cell LiPo state of charge from resting voltage. 0 mV means
// "not measured" and returns kBatteryUnknown.
uint8_t batteryPercent(uint16_t battery_mv);

struct Output {
    State state = State::Unavailable;
    Side side = Side::None;  // None unless state is Caution
    // One-shot events: true only in the tick where the state was entered.
    bool play_caution_tone = false;
    bool play_unavailable_tone = false;
};

// Displayed-state machine. All times are a free-running uint32 millisecond
// counter (Arduino millis()); wrap-around is handled as long as tick() is
// called more often than every 2^31 ms.
class Core {
public:
    // A message arrived on the caution characteristic at `now_ms`.
    Result onMessage(const uint8_t* data, size_t len, uint32_t now_ms);

    // The Bluetooth link dropped.
    void onLinkLost(uint32_t now_ms);

    // Call regularly. `battery_mv` 0 means "no new measurement".
    Output tick(uint32_t now_ms, uint16_t battery_mv);

    State state() const { return shown_; }
    uint16_t lastSeq() const { return last_seq_; }
    uint8_t batteryPercentNow() const { return batteryPercent(battery_mv_); }
    void status(uint8_t out[kStatusLen]) const;

private:
    // Heartbeat: true while a valid message was accepted within the timeout
    // and the link has not dropped since. Latched false so that a stale
    // timestamp can never look fresh again after the counter wraps.
    bool alive_ = false;
    uint32_t last_valid_ms_ = 0;

    State commanded_ = State::Unavailable;
    Side side_ = Side::None;
    uint16_t ttl_ms_ = 0;
    uint32_t caution_rx_ms_ = 0;
    bool mute_ = false;

    bool have_seq_ = false;
    uint16_t last_seq_ = 0;

    uint16_t battery_mv_ = 0;
    bool low_battery_ = false;

    bool started_ = false;
    State shown_ = State::Unavailable;
};

}  // namespace hud
