// Host-side tests for hudcore: pio test -e native
#include <unity.h>

#include "hudcore.h"

using namespace hud;

void setUp() {}
void tearDown() {}

namespace {

constexpr uint16_t kGoodMv = 3900;

struct Bytes {
    uint8_t b[kMessageLen];
};

Bytes make(State state, Side side, uint16_t ttl, uint16_t seq, uint8_t flags = 0) {
    Message m;
    m.state = state;
    m.side = side;
    m.ttl_ms = ttl;
    m.seq = seq;
    m.flags = flags;
    Bytes out;
    encodeMessage(m, out.b);
    return out;
}

Result send(Core& core, const Bytes& msg, uint32_t now) {
    return core.onMessage(msg.b, kMessageLen, now);
}

void expectState(State expected, const Output& out) {
    TEST_ASSERT_EQUAL_UINT8(static_cast<uint8_t>(expected),
                            static_cast<uint8_t>(out.state));
}

void expectResult(Result expected, Result actual) {
    TEST_ASSERT_EQUAL_UINT8(static_cast<uint8_t>(expected),
                            static_cast<uint8_t>(actual));
}

}  // namespace

void test_crc_check_value() {
    const uint8_t check[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    TEST_ASSERT_EQUAL_HEX8(0xF4, crc8(check, sizeof(check)));
    TEST_ASSERT_EQUAL_HEX8(0x00, crc8(check, 0));
}

void test_example_message() {
    // PROTOCOL.md: caution, right, 3000 ms, seq 1, flags 0.
    // 0xB4 was computed independently (Python) for these seven bytes.
    const uint8_t raw[kMessageLen] = {0x01, 0x02, 0xB8, 0x0B, 0x01, 0x00, 0x00, 0xB4};
    Message m;
    expectResult(Result::Accepted, parseMessage(raw, sizeof(raw), m));
    TEST_ASSERT_TRUE(m.state == State::Caution);
    TEST_ASSERT_TRUE(m.side == Side::Right);
    TEST_ASSERT_EQUAL_UINT16(3000, m.ttl_ms);
    TEST_ASSERT_EQUAL_UINT16(1, m.seq);
    TEST_ASSERT_EQUAL_UINT8(0, m.flags);

    uint8_t encoded[kMessageLen];
    encodeMessage(m, encoded);
    TEST_ASSERT_EQUAL_HEX8_ARRAY(raw, encoded, kMessageLen);
}

void test_little_endian_fields() {
    const Bytes msg = make(State::Monitor, Side::None, 0x1234, 0xABCD);
    Message m;
    expectResult(Result::Accepted, parseMessage(msg.b, kMessageLen, m));
    TEST_ASSERT_EQUAL_HEX16(0x1234, m.ttl_ms);
    TEST_ASSERT_EQUAL_HEX16(0xABCD, m.seq);
}

void test_bad_length_rejected() {
    const Bytes msg = make(State::Caution, Side::Left, 3000, 1);
    uint8_t longer[kMessageLen + 1] = {};
    for (size_t i = 0; i < kMessageLen; ++i) longer[i] = msg.b[i];
    Message m;
    expectResult(Result::BadLength, parseMessage(msg.b, 7, m));
    expectResult(Result::BadLength, parseMessage(longer, 9, m));
    expectResult(Result::BadLength, parseMessage(msg.b, 0, m));
    expectResult(Result::BadLength, parseMessage(nullptr, kMessageLen, m));
}

void test_bad_crc_rejected() {
    Bytes msg = make(State::Caution, Side::Left, 3000, 1);
    msg.b[7] ^= 0x01;
    Message m;
    expectResult(Result::BadCrc, parseMessage(msg.b, kMessageLen, m));

    // A corrupted payload byte with the original CRC is rejected too.
    msg = make(State::Monitor, Side::None, 1000, 2);
    msg.b[0] = 0x01;
    expectResult(Result::BadCrc, parseMessage(msg.b, kMessageLen, m));
}

void test_bad_fields_rejected() {
    Message m;
    // state 3 is not defined
    Bytes msg = make(static_cast<State>(3), Side::None, 1000, 1);
    expectResult(Result::BadField, parseMessage(msg.b, kMessageLen, m));
    // side 4 is not defined
    msg = make(State::Caution, static_cast<Side>(4), 1000, 1);
    expectResult(Result::BadField, parseMessage(msg.b, kMessageLen, m));
    // ttl 0 is invalid for a caution
    msg = make(State::Caution, Side::Left, 0, 1);
    expectResult(Result::BadField, parseMessage(msg.b, kMessageLen, m));
    // ...but allowed for monitor
    msg = make(State::Monitor, Side::None, 0, 1);
    expectResult(Result::Accepted, parseMessage(msg.b, kMessageLen, m));
    // unknown flag bits are ignored, not rejected
    msg = make(State::Monitor, Side::None, 1000, 1, 0xFE);
    expectResult(Result::Accepted, parseMessage(msg.b, kMessageLen, m));
}

void test_invalid_message_is_never_displayed() {
    Core core;
    send(core, make(State::Monitor, Side::None, 1000, 1), 100);
    expectState(State::Monitor, core.tick(110, kGoodMv));

    Bytes bad = make(State::Caution, Side::Left, 3000, 2);
    bad.b[7] ^= 0xFF;
    expectResult(Result::BadCrc, send(core, bad, 200));
    expectState(State::Monitor, core.tick(210, kGoodMv));
    TEST_ASSERT_EQUAL_UINT16(1, core.lastSeq());

    // Invalid messages do not feed the heartbeat either.
    expectState(State::Unavailable, core.tick(2100, kGoodMv));
}

void test_unavailable_before_first_message() {
    Core core;
    Output out = core.tick(0, kGoodMv);
    expectState(State::Unavailable, out);
    TEST_ASSERT_TRUE(out.play_unavailable_tone);
    TEST_ASSERT_FALSE(out.play_caution_tone);

    out = core.tick(10, kGoodMv);
    expectState(State::Unavailable, out);
    TEST_ASSERT_FALSE(out.play_unavailable_tone);  // one-shot
}

void test_caution_shows_side_and_tone_once() {
    Core core;
    core.tick(0, kGoodMv);
    expectResult(Result::Accepted,
                 send(core, make(State::Caution, Side::Right, 3000, 1), 100));
    Output out = core.tick(105, kGoodMv);
    expectState(State::Caution, out);
    TEST_ASSERT_TRUE(out.side == Side::Right);
    TEST_ASSERT_TRUE(out.play_caution_tone);
    TEST_ASSERT_FALSE(out.play_unavailable_tone);

    out = core.tick(115, kGoodMv);
    expectState(State::Caution, out);
    TEST_ASSERT_FALSE(out.play_caution_tone);

    // A refreshed caution does not beep again.
    send(core, make(State::Caution, Side::Right, 3000, 2), 1000);
    out = core.tick(1005, kGoodMv);
    expectState(State::Caution, out);
    TEST_ASSERT_FALSE(out.play_caution_tone);
}

void test_mute_flag_suppresses_tone() {
    Core core;
    core.tick(0, kGoodMv);
    send(core, make(State::Caution, Side::Left, 3000, 1, kFlagMute), 100);
    Output out = core.tick(105, kGoodMv);
    expectState(State::Caution, out);
    TEST_ASSERT_FALSE(out.play_caution_tone);
}

void test_side_is_none_outside_caution() {
    Core core;
    send(core, make(State::Monitor, Side::Left, 1000, 1), 100);
    Output out = core.tick(105, kGoodMv);
    expectState(State::Monitor, out);
    TEST_ASSERT_TRUE(out.side == Side::None);
}

void test_heartbeat_timeout() {
    Core core;
    send(core, make(State::Monitor, Side::None, 1000, 1), 1000);
    expectState(State::Monitor, core.tick(1001, kGoodMv));
    expectState(State::Monitor, core.tick(2999, kGoodMv));
    Output out = core.tick(3000, kGoodMv);
    expectState(State::Unavailable, out);
    TEST_ASSERT_TRUE(out.play_unavailable_tone);

    // A fresh message brings it back.
    send(core, make(State::Monitor, Side::None, 1000, 2), 3500);
    expectState(State::Monitor, core.tick(3501, kGoodMv));
}

void test_heartbeat_kept_alive_by_messages() {
    Core core;
    uint16_t seq = 0;
    for (uint32_t t = 0; t <= 10000; t += 1000) {
        send(core, make(State::Monitor, Side::None, 1000, seq++), t);
        expectState(State::Monitor, core.tick(t + 1, kGoodMv));
        expectState(State::Monitor, core.tick(t + 999, kGoodMv));
    }
}

void test_ttl_expiry_returns_to_monitor_while_heartbeat_alive() {
    Core core;
    send(core, make(State::Caution, Side::Ahead, 500, 1), 1000);
    expectState(State::Caution, core.tick(1001, kGoodMv));
    expectState(State::Caution, core.tick(1499, kGoodMv));
    Output out = core.tick(1500, kGoodMv);
    expectState(State::Monitor, out);
    TEST_ASSERT_TRUE(out.side == Side::None);
    TEST_ASSERT_FALSE(out.play_unavailable_tone);
    // ...and then the heartbeat runs out with no further message.
    expectState(State::Monitor, core.tick(2999, kGoodMv));
    expectState(State::Unavailable, core.tick(3000, kGoodMv));
}

void test_ttl_longer_than_heartbeat_ends_unavailable() {
    Core core;
    send(core, make(State::Caution, Side::Left, 5000, 1), 1000);
    expectState(State::Caution, core.tick(2999, kGoodMv));
    expectState(State::Unavailable, core.tick(3000, kGoodMv));
    // Never falls through to monitor afterwards.
    expectState(State::Unavailable, core.tick(6000, kGoodMv));
    expectState(State::Unavailable, core.tick(7000, kGoodMv));
}

void test_expired_caution_beeps_again_on_next_caution() {
    Core core;
    send(core, make(State::Caution, Side::Left, 300, 1), 0);
    TEST_ASSERT_TRUE(core.tick(1, kGoodMv).play_caution_tone);
    expectState(State::Monitor, core.tick(300, kGoodMv));
    send(core, make(State::Caution, Side::Left, 300, 2), 400);
    TEST_ASSERT_TRUE(core.tick(401, kGoodMv).play_caution_tone);
}

void test_phone_commanded_unavailable() {
    Core core;
    send(core, make(State::Monitor, Side::None, 1000, 1), 0);
    core.tick(1, kGoodMv);
    send(core, make(State::Unavailable, Side::None, 1000, 2), 500);
    Output out = core.tick(501, kGoodMv);
    expectState(State::Unavailable, out);
    TEST_ASSERT_TRUE(out.play_unavailable_tone);
}

void test_link_lost() {
    Core core;
    send(core, make(State::Caution, Side::Right, 3000, 1), 100);
    expectState(State::Caution, core.tick(101, kGoodMv));
    core.onLinkLost(200);
    Output out = core.tick(201, kGoodMv);
    expectState(State::Unavailable, out);
    TEST_ASSERT_TRUE(out.play_unavailable_tone);
    TEST_ASSERT_TRUE(out.side == Side::None);
}

void test_duplicate_seq_ignored() {
    Core core;
    expectResult(Result::Accepted,
                 send(core, make(State::Monitor, Side::None, 1000, 7), 100));
    expectState(State::Monitor, core.tick(101, kGoodMv));

    // Same seq, different content: ignored.
    expectResult(Result::Duplicate,
                 send(core, make(State::Caution, Side::Left, 3000, 7), 200));
    expectState(State::Monitor, core.tick(201, kGoodMv));

    // A duplicate does not feed the heartbeat.
    expectResult(Result::Duplicate,
                 send(core, make(State::Monitor, Side::None, 1000, 7), 1900));
    expectState(State::Unavailable, core.tick(2100, kGoodMv));

    // Any different seq is accepted, including a lower one.
    expectResult(Result::Accepted,
                 send(core, make(State::Caution, Side::Left, 3000, 3), 2200));
    expectState(State::Caution, core.tick(2201, kGoodMv));
    TEST_ASSERT_EQUAL_UINT16(3, core.lastSeq());
}

void test_first_message_with_seq_zero_accepted() {
    Core core;
    expectResult(Result::Accepted,
                 send(core, make(State::Monitor, Side::None, 1000, 0), 100));
    expectState(State::Monitor, core.tick(101, kGoodMv));
}

void test_seq_wraps() {
    Core core;
    expectResult(Result::Accepted,
                 send(core, make(State::Monitor, Side::None, 1000, 0xFFFF), 0));
    expectResult(Result::Accepted,
                 send(core, make(State::Monitor, Side::None, 1000, 0x0000), 500));
    expectState(State::Monitor, core.tick(501, kGoodMv));
}

void test_low_battery() {
    Core core;
    send(core, make(State::Caution, Side::Left, 3000, 1), 0);
    expectState(State::Caution, core.tick(1, 3400));  // 3.4 V is not "below"
    Output out = core.tick(2, 3399);
    expectState(State::Unavailable, out);
    TEST_ASSERT_TRUE(out.play_unavailable_tone);
    // Latched until clearly recovered.
    expectState(State::Unavailable, core.tick(3, 3450));
    // 0 means no new measurement.
    expectState(State::Unavailable, core.tick(4, 0));
    expectState(State::Caution, core.tick(5, 3500));
}

void test_low_battery_overrides_live_heartbeat() {
    Core core;
    core.tick(0, 3300);
    send(core, make(State::Monitor, Side::None, 1000, 1), 10);
    expectState(State::Unavailable, core.tick(11, 3300));
}

void test_status_message() {
    Core core;
    uint8_t s[kStatusLen];
    core.status(s);
    const uint8_t boot[kStatusLen] = {2, 255, 0, 0};
    TEST_ASSERT_EQUAL_HEX8_ARRAY(boot, s, kStatusLen);

    send(core, make(State::Caution, Side::Left, 3000, 0x1234), 0);
    core.tick(1, 4200);
    core.status(s);
    const uint8_t caution[kStatusLen] = {1, 100, 0x34, 0x12};
    TEST_ASSERT_EQUAL_HEX8_ARRAY(caution, s, kStatusLen);

    uint8_t raw[kStatusLen];
    encodeStatus(State::Monitor, 42, 0xBEEF, raw);
    const uint8_t expected[kStatusLen] = {0, 42, 0xEF, 0xBE};
    TEST_ASSERT_EQUAL_HEX8_ARRAY(expected, raw, kStatusLen);
}

void test_battery_percent() {
    TEST_ASSERT_EQUAL_UINT8(kBatteryUnknown, batteryPercent(0));
    TEST_ASSERT_EQUAL_UINT8(0, batteryPercent(3000));
    TEST_ASSERT_EQUAL_UINT8(0, batteryPercent(3400));
    TEST_ASSERT_EQUAL_UINT8(100, batteryPercent(4200));
    TEST_ASSERT_EQUAL_UINT8(100, batteryPercent(4350));
    TEST_ASSERT_EQUAL_UINT8(50, batteryPercent(3800));
    uint8_t prev = 0;
    for (uint16_t mv = 3300; mv <= 4300; mv += 10) {
        const uint8_t pct = batteryPercent(mv);
        TEST_ASSERT_TRUE(pct >= prev);
        TEST_ASSERT_TRUE(pct <= 100);
        prev = pct;
    }
}

void test_millis_wrap_heartbeat() {
    Core core;
    const uint32_t t0 = 0xFFFFFC00u;  // 1024 ms before the counter wraps
    send(core, make(State::Monitor, Side::None, 1000, 1), t0);
    expectState(State::Monitor, core.tick(t0 + 1, kGoodMv));
    expectState(State::Monitor, core.tick(0xFFFFFFFFu, kGoodMv));
    expectState(State::Monitor, core.tick(0u, kGoodMv));
    expectState(State::Monitor, core.tick(t0 + 1999u, kGoodMv));     // wrapped
    expectState(State::Unavailable, core.tick(t0 + 2000u, kGoodMv));  // wrapped
}

void test_millis_wrap_ttl() {
    Core core;
    const uint32_t t0 = 0xFFFFFF00u;  // 256 ms before the counter wraps
    send(core, make(State::Caution, Side::Right, 1000, 1), t0);
    expectState(State::Caution, core.tick(t0 + 1, kGoodMv));
    expectState(State::Caution, core.tick(100u, kGoodMv));        // 356 ms in
    expectState(State::Caution, core.tick(t0 + 999u, kGoodMv));
    expectState(State::Monitor, core.tick(t0 + 1000u, kGoodMv));
}

void test_stale_state_stays_stale_after_wrap() {
    // After a timeout, the old timestamp must not look fresh when the counter
    // comes back round to it.
    Core core;
    send(core, make(State::Caution, Side::Left, 5000, 1), 1000);
    expectState(State::Caution, core.tick(1001, kGoodMv));
    expectState(State::Unavailable, core.tick(3000, kGoodMv));
    expectState(State::Unavailable, core.tick(0x80000000u, kGoodMv));
    expectState(State::Unavailable, core.tick(500u, kGoodMv));   // wrapped
    expectState(State::Unavailable, core.tick(1500u, kGoodMv));  // "1 ms after"
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_crc_check_value);
    RUN_TEST(test_example_message);
    RUN_TEST(test_little_endian_fields);
    RUN_TEST(test_bad_length_rejected);
    RUN_TEST(test_bad_crc_rejected);
    RUN_TEST(test_bad_fields_rejected);
    RUN_TEST(test_invalid_message_is_never_displayed);
    RUN_TEST(test_unavailable_before_first_message);
    RUN_TEST(test_caution_shows_side_and_tone_once);
    RUN_TEST(test_mute_flag_suppresses_tone);
    RUN_TEST(test_side_is_none_outside_caution);
    RUN_TEST(test_heartbeat_timeout);
    RUN_TEST(test_heartbeat_kept_alive_by_messages);
    RUN_TEST(test_ttl_expiry_returns_to_monitor_while_heartbeat_alive);
    RUN_TEST(test_ttl_longer_than_heartbeat_ends_unavailable);
    RUN_TEST(test_expired_caution_beeps_again_on_next_caution);
    RUN_TEST(test_phone_commanded_unavailable);
    RUN_TEST(test_link_lost);
    RUN_TEST(test_duplicate_seq_ignored);
    RUN_TEST(test_first_message_with_seq_zero_accepted);
    RUN_TEST(test_seq_wraps);
    RUN_TEST(test_low_battery);
    RUN_TEST(test_low_battery_overrides_live_heartbeat);
    RUN_TEST(test_status_message);
    RUN_TEST(test_battery_percent);
    RUN_TEST(test_millis_wrap_heartbeat);
    RUN_TEST(test_millis_wrap_ttl);
    RUN_TEST(test_stale_state_stays_stale_after_wrap);
    return UNITY_END();
}
