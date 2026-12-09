#include "hudcore.h"

namespace hud {

uint8_t crc8(const uint8_t* data, size_t len) {
    uint8_t crc = 0x00;
    for (size_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (int bit = 0; bit < 8; ++bit) {
            crc = (crc & 0x80) ? static_cast<uint8_t>((crc << 1) ^ 0x07)
                               : static_cast<uint8_t>(crc << 1);
        }
    }
    return crc;
}

Result parseMessage(const uint8_t* data, size_t len, Message& out) {
    if (data == nullptr || len != kMessageLen) return Result::BadLength;
    if (crc8(data, kMessageLen - 1) != data[kMessageLen - 1]) return Result::BadCrc;

    const uint8_t state = data[0];
    const uint8_t side = data[1];
    const uint16_t ttl = static_cast<uint16_t>(data[2] | (data[3] << 8));
    if (state > 2) return Result::BadField;
    if (side > 3) return Result::BadField;
    if (state == 1 && ttl == 0) return Result::BadField;

    out.state = static_cast<State>(state);
    out.side = static_cast<Side>(side);
    out.ttl_ms = ttl;
    out.seq = static_cast<uint16_t>(data[4] | (data[5] << 8));
    out.flags = data[6];  // bits other than kFlagMute are ignored
    return Result::Accepted;
}

void encodeMessage(const Message& msg, uint8_t out[kMessageLen]) {
    out[0] = static_cast<uint8_t>(msg.state);
    out[1] = static_cast<uint8_t>(msg.side);
    out[2] = static_cast<uint8_t>(msg.ttl_ms & 0xFF);
    out[3] = static_cast<uint8_t>(msg.ttl_ms >> 8);
    out[4] = static_cast<uint8_t>(msg.seq & 0xFF);
    out[5] = static_cast<uint8_t>(msg.seq >> 8);
    out[6] = msg.flags;
    out[7] = crc8(out, kMessageLen - 1);
}

void encodeStatus(State state, uint8_t battery_percent, uint16_t last_seq,
                  uint8_t out[kStatusLen]) {
    out[0] = static_cast<uint8_t>(state);
    out[1] = battery_percent;
    out[2] = static_cast<uint8_t>(last_seq & 0xFF);
    out[3] = static_cast<uint8_t>(last_seq >> 8);
}

uint8_t batteryPercent(uint16_t mv) {
    if (mv == 0) return kBatteryUnknown;
    struct Point { uint16_t mv; uint8_t pct; };
    static const Point curve[] = {
        {3400, 0}, {3650, 20}, {3750, 40}, {3850, 60}, {4000, 80}, {4200, 100},
    };
    const size_t n = sizeof(curve) / sizeof(curve[0]);
    if (mv <= curve[0].mv) return 0;
    if (mv >= curve[n - 1].mv) return 100;
    for (size_t i = 1; i < n; ++i) {
        if (mv <= curve[i].mv) {
            const uint32_t span = curve[i].mv - curve[i - 1].mv;
            const uint32_t rise = curve[i].pct - curve[i - 1].pct;
            return static_cast<uint8_t>(curve[i - 1].pct +
                                        (mv - curve[i - 1].mv) * rise / span);
        }
    }
    return 100;
}

Result Core::onMessage(const uint8_t* data, size_t len, uint32_t now_ms) {
    Message msg;
    const Result r = parseMessage(data, len, msg);
    if (r != Result::Accepted) return r;
    // A duplicate is ignored completely: it does not feed the heartbeat, so a
    // phone stuck repeating one message ends in "unavailable".
    if (have_seq_ && msg.seq == last_seq_) return Result::Duplicate;

    have_seq_ = true;
    last_seq_ = msg.seq;
    alive_ = true;
    last_valid_ms_ = now_ms;

    commanded_ = msg.state;
    side_ = msg.side;
    mute_ = (msg.flags & kFlagMute) != 0;
    if (msg.state == State::Caution) {
        ttl_ms_ = msg.ttl_ms;
        caution_rx_ms_ = now_ms;
    }
    return Result::Accepted;
}

void Core::onLinkLost(uint32_t /*now_ms*/) {
    alive_ = false;
}

Output Core::tick(uint32_t now_ms, uint16_t battery_mv) {
    if (battery_mv != 0) {
        battery_mv_ = battery_mv;
        if (battery_mv < kLowBatteryMv) {
            low_battery_ = true;
        } else if (battery_mv >= kLowBatteryClearMv) {
            low_battery_ = false;
        }
    }

    // Unsigned subtraction gives the elapsed time across a counter wrap.
    if (alive_ &&
        static_cast<uint32_t>(now_ms - last_valid_ms_) >= kHeartbeatTimeoutMs) {
        alive_ = false;
    }
    if (commanded_ == State::Caution &&
        static_cast<uint32_t>(now_ms - caution_rx_ms_) >= ttl_ms_) {
        commanded_ = State::Monitor;  // latched: the caution is over
    }

    const bool by_phone = alive_ && !low_battery_;
    const State next = by_phone ? commanded_ : State::Unavailable;

    Output out;
    out.state = next;
    out.side = (next == State::Caution) ? side_ : Side::None;
    if (!started_ || next != shown_) {
        const bool muted = by_phone && mute_;
        out.play_caution_tone = (next == State::Caution) && !muted;
        out.play_unavailable_tone = (next == State::Unavailable) && !muted;
    }
    started_ = true;
    shown_ = next;
    return out;
}

void Core::status(uint8_t out[kStatusLen]) const {
    encodeStatus(shown_, batteryPercent(battery_mv_), last_seq_, out);
}

}  // namespace hud
