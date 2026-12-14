// Isolated voice test. The input is a sequence of (source, id, pitch, size,
// expected_samples) + sample bytes. Only counters come back out.
#include "games/slus_20909_crash_twinsanity/hle/audio/music_asset.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <io.h>

using title::SampleVoice;
#define CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "bank %u id %u line %d: %s\n", kind, id, __LINE__, #cond); return 1; } } while (0)

int main() {
    _setmode(_fileno(stdin), _O_BINARY);
    uint32_t header[5]{};
    while (std::fread(header, sizeof(header), 1, stdin) == 1) {
        const auto [kind, id, pitch, bytes, samples] = header;
        CHECK(pitch && bytes && samples);
        std::vector<uint8_t> raw(bytes);
        CHECK(std::fread(raw.data(), bytes, 1, stdin) == 1);
        SampleVoice::Samples clip;
        if (kind == 0) {
            title::MusicAsset::Data data;
            CHECK(title::MusicAsset::Read(raw, {}, data));
            CHECK(data.header_bytes == 48 && data.source_rate * 4096u / 48000u == pitch);
            clip = data.tracks[0];
        } else {
            clip = std::make_shared<const std::vector<uint8_t>>(std::move(raw));
        }
        SampleVoice::Parameters p;
        p.pitch = static_cast<uint16_t>(pitch);
        SampleVoice block, reference;
        SampleVoice::SetLegacyMix(false);
        CHECK(block.Start(clip, p));
        SampleVoice::SetLegacyMix(true);
        CHECK(reference.Start(clip, p));
        const uint64_t n = (uint64_t(samples) * 4096u + pitch - 1u) / pitch;
        uint64_t frame = 0, active = 0;
        bool paused = false;
        while (frame < n) {
            CHECK(reference.Playing() && block.Playing());
            const auto& s = block.Capture();
            const auto pos = s.block_offset / 16u * 28u + s.sample_index;
            CHECK(uint64_t(pos) * 4096u + s.fraction == frame * pitch);
            // Hold a third of a second, then resume from the snapshot. The
            // comparison voice plays straight through every frame.
            if (!paused && frame >= n / 2) {
                paused = true;
                const auto saved = s;
                block.StepPausedRun(16000);
                CHECK(s.block_offset == saved.block_offset && s.sample_index == saved.sample_index &&
                      s.fraction == saved.fraction);
                CHECK(block.Restore(saved));
            }
            float left[800], right[800], expected_l[800], expected_r[800];
            // Make the last call exactly one sample, to catch early termination.
            const auto count = uint32_t(n == frame + 1 ? 1 : std::min<uint64_t>(800, n - 1 - frame));
            SampleVoice::SetLegacyMix(false);
            block.StepRun(count, 1, left, right);
            SampleVoice::SetLegacyMix(true);
            reference.StepRun(count, 1, expected_l, expected_r);
            CHECK(!std::memcmp(left, expected_l, count * sizeof(float)) &&
                  !std::memcmp(right, expected_r, count * sizeof(float)));
            for (uint32_t i = 0; i < count; ++i) {
                CHECK(std::isfinite(left[i]) && std::isfinite(right[i]));
                if (left[i] != 0 || right[i] != 0) ++active;
            }
            frame += count;
        }
        CHECK(!block.Playing() && !reference.Playing() && paused);
        std::printf("%u %u %llu %llu\n", kind, id, (unsigned long long)n, (unsigned long long)active);
    }
}
