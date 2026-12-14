// Decoder-only QA for test_audio_movie.py. No game, display, audio device or media files.
#include "engine/ipu/hle/pss_demux.h"
#include "engine/platform/ps2e/ps2e_movie.h"

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <io.h>
#include <vector>

using ps2r::ipu::PssDemux;
#define REQUIRE(x) do { if (!(x)) { std::fprintf(stderr, "line %d: %s\n", __LINE__, #x); std::exit(1); } } while (0)

struct Count : ps2r::ipu::PssDemuxListener {
    std::vector<uint8_t> video;
    size_t audio = 0, sequence = 0, program = 0;
    void OnVideoEs(const uint8_t* p, size_t n, bool end) override {
        video.insert(video.end(), p, p + n);
        sequence += end;
    }
    void OnAudioPes(const uint8_t* p, size_t n) override {
        if (n >= 4 && !std::memcmp(p, "\xff\xa0\0\0", 4)) audio += n - 4;
    }
    void OnProgramEnd() override { ++program; }
};

static void verify_reset_and_eof() {
    const uint8_t data[] = {
        0,0,1,0xe0,0,7,0x80,0,0,0,0,1,0xb7,   // final video PES
        0,0,1,0xe0,0,4,0x80,0,0,0x12,          // later video must be ignored
        0,0,1,0xbd,0,8,0x80,0,0,0xff,0xa0,0,0,1,
        0,0,1,0xb9,
        0,0,1,0xbd,0,8,0x80,0,0,0xff,0xa0,0,0,2
    };
    Count count;
    PssDemux demux(count, PssDemux::Tail::KeepAudio);
    for (int pass = 0; pass < 2; ++pass) {
        demux.Reset();
        count = Count{};
        REQUIRE(!demux.VideoEnded() && !demux.Ended());
        for (uint8_t b : data) {
            demux.Append(&b, 1);
            demux.Process(false);
        }
        REQUIRE(demux.VideoEnded() && demux.Ended() && count.program == 1 && count.sequence == 1);
        REQUIRE(count.audio == 1 && count.video.size() == 4);
    }
    // An absent program end cannot hold the presentation clock after B7.
    auto* m = ps2e_movie_create(nullptr);
    ps2e_movie_feed(m, data, 13);
    REQUIRE(ps2e_movie_input_ended(m) && ps2e_movie_ended(m));
    ps2e_movie_end_input(m);
    REQUIRE(ps2e_movie_ended(m));
    ps2e_movie_destroy(m);
}

int main(int argc, char** argv) {
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    verify_reset_and_eof();
    const size_t chunk = argc > 1 ? std::atoi(argv[1]) : 64 * 2048;
    REQUIRE(chunk && chunk <= 1024 * 1024);
    Count old, file;
    PssDemux original(old), current(file, PssDemux::Tail::KeepAudio);
    ps2e_movie_config config{0, 3, 1};
    auto* m = ps2e_movie_create(&config);
    std::vector<uint8_t> buf(chunk);
    size_t input_ended_at = 0, fed = 0;
    while (size_t n = std::fread(buf.data(), 1, buf.size(), stdin)) {
        original.Append(buf.data(), n);
        current.Append(buf.data(), n);
        original.Process(false);
        current.Process(false);
        ps2e_movie_feed(m, buf.data(), n);
        fed += n;
        REQUIRE(original.Ended() == current.VideoEnded());
        REQUIRE(original.Ended() == bool(ps2e_movie_input_ended(m)));
        if (original.Ended() && !input_ended_at) input_ended_at = fed;
        ps2e_movie_picture pic{};
        while (ps2e_movie_take_picture(m, &pic)) REQUIRE(pic.width > 0 && pic.height > 0);
        REQUIRE(original.Ended() == bool(ps2e_movie_ended(m)));
    }
    ps2e_movie_end_input(m);
    ps2e_movie_counters c{};
    ps2e_movie_counts(m, &c);
    REQUIRE(ps2e_movie_ended(m) && current.Ended() && input_ended_at);
    REQUIRE(old.sequence == 1 && file.sequence == 1 && !old.program && file.program == 1);
    REQUIRE(old.video == file.video && c.video_es_bytes == old.video.size());
    REQUIRE(c.pictures_taken == c.pictures_decoded && ps2e_movie_fps(m) == 30.0);
    REQUIRE(old.audio >= 40 && old.audio < file.audio && ps2e_movie_has_audio(m));
    const uint32_t frames = ps2e_movie_pcm_queued(m);
    std::vector<int16_t> samples(size_t(frames) * 2);
    REQUIRE(frames == c.pcm_frames_pushed && ps2e_movie_pcm_read(m, samples.data(), frames) == frames);
    REQUIRE(ps2e_movie_ended(m) && !ps2e_movie_pcm_queued(m));
    ps2e_movie_destroy(m);
    const uint64_t header[] = {c.pictures_taken, (old.audio - 40) / 1024 * 256, frames, input_ended_at};
    REQUIRE(std::fwrite(header, sizeof(header), 1, stdout) == 1);
    REQUIRE(std::fwrite(samples.data(), 4, frames, stdout) == frames);
    return 0;
}
