#include "beeper.h"

#include <Arduino.h>
#include <driver/i2s.h>

#include <cmath>

#include "pins.h"

namespace beeper {
namespace {

constexpr i2s_port_t kPort = I2S_NUM_0;
constexpr uint32_t kSampleRate = 16000;  // the amplifier rejects 22.05 kHz
constexpr int kChunkFrames = 160;        // 10 ms
constexpr int16_t kAmplitude = 9000;     // about 27 % of full scale
constexpr int kRampFrames = 80;          // 5 ms fade to avoid clicks
constexpr int kSineSize = 256;

struct Segment {
    uint16_t freq_hz;  // 0 = silence
    uint16_t ms;
};

const Segment kCaution[] = {{2000, 120}, {0, 100}, {2000, 120}, {0, 0}};
const Segment kUnavailable[] = {{400, 400}, {0, 0}};

int16_t sine[kSineSize];
QueueHandle_t requests = nullptr;
TaskHandle_t task = nullptr;
volatile bool cancel = false;
bool installed = false;

void playSegment(const Segment& seg) {
    static int16_t buffer[kChunkFrames * 2];  // stereo, both channels equal
    const int total = (int)(kSampleRate * seg.ms / 1000);
    const uint32_t step =
        (uint32_t)(((uint64_t)seg.freq_hz << 32) / kSampleRate);
    uint32_t phase = 0;
    int done = 0;
    while (done < total && !cancel) {
        const int n = (total - done) < kChunkFrames ? (total - done) : kChunkFrames;
        for (int i = 0; i < n; ++i) {
            int32_t sample = 0;
            if (seg.freq_hz != 0) {
                sample = sine[phase >> 24];
                phase += step;
                const int pos = done + i;
                const int from_end = total - 1 - pos;
                const int edge = pos < from_end ? pos : from_end;
                if (edge < kRampFrames) sample = sample * edge / kRampFrames;
            }
            buffer[2 * i] = (int16_t)sample;
            buffer[2 * i + 1] = (int16_t)sample;
        }
        size_t written = 0;
        i2s_write(kPort, buffer, (size_t)n * 2 * sizeof(int16_t), &written,
                  portMAX_DELAY);
        done += n;
    }
}

void taskMain(void*) {
    for (;;) {
        const Segment* pattern = nullptr;
        if (xQueueReceive(requests, &pattern, portMAX_DELAY) != pdTRUE) continue;
        cancel = false;
        i2s_zero_dma_buffer(kPort);
        i2s_start(kPort);
        for (const Segment* seg = pattern; seg->ms != 0 && !cancel; ++seg) {
            playSegment(*seg);
        }
        // Flush silence through, then stop the clocks so the amplifier idles.
        const Segment tail = {0, 40};
        cancel = false;
        playSegment(tail);
        i2s_zero_dma_buffer(kPort);
        i2s_stop(kPort);
    }
}

void request(const Segment* pattern) {
    if (requests == nullptr) return;
    cancel = true;           // cut whatever is playing
    xQueueOverwrite(requests, &pattern);
}

}  // namespace

void begin() {
    for (int i = 0; i < kSineSize; ++i) {
        sine[i] = (int16_t)lround(kAmplitude * sin(2.0 * M_PI * i / kSineSize));
    }

    i2s_config_t config = {};
    config.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX);
    config.sample_rate = kSampleRate;
    config.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    config.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
    config.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    config.intr_alloc_flags = 0;
    config.dma_buf_count = 4;
    config.dma_buf_len = kChunkFrames;
    config.use_apll = false;
    config.tx_desc_auto_clear = true;

    i2s_pin_config_t pins = {};
    pins.mck_io_num = I2S_PIN_NO_CHANGE;
    pins.bck_io_num = PIN_I2S_BCLK;
    pins.ws_io_num = PIN_I2S_LRCLK;
    pins.data_out_num = PIN_I2S_DIN;
    pins.data_in_num = I2S_PIN_NO_CHANGE;

    if (i2s_driver_install(kPort, &config, 0, nullptr) != ESP_OK) return;
    installed = true;
    i2s_set_pin(kPort, &pins);
    i2s_stop(kPort);

    requests = xQueueCreate(1, sizeof(const Segment*));
    xTaskCreate(taskMain, "tone", 3072, nullptr, 2, &task);
}

void playCaution() { request(kCaution); }

void playUnavailable() { request(kUnavailable); }

void stop() { cancel = true; }

void end() {
    if (task != nullptr) {
        vTaskDelete(task);
        task = nullptr;
    }
    if (installed) {
        i2s_stop(kPort);
        i2s_driver_uninstall(kPort);
        installed = false;
    }
}

}  // namespace beeper
