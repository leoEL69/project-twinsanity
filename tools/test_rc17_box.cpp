// Run tools/test_rc17_box.ps1 with the Windows release libraries.
#include "engine/platform/host/platform.h"
#include "games/slus_20909_crash_twinsanity/hle/math/culling_math.h"

#include <algorithm>
#include <cfenv>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <immintrin.h>
#include <random>
#include <vector>

using C = title::CullingMath;
struct Sample {
    C::Frustum frustum;
    C::Link link;
    C::Box box;
    C::Matrix model;
};

static Sample makeSample(std::mt19937& rng, int kind) {
    constexpr uint32_t edge[] = {
        0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x00800000, 0x80800000, 0x7f7fffff,
        0xff7fffff, 0x7f800000, 0xff800000, 0x7fc00000, 0xff800001, 0x3f800000, 0xbf800000, 0x3dcccccd
    };
    const auto value = [&] {
        if (kind >= 3) return float(int(rng() % 20000) - 10000) / 10000.f;
        uint32_t bits = kind == 0 ? rng() : edge[rng() % (kind == 1 ? 16 : 2)];
        float f;
        std::memcpy(&f, &bits, sizeof f);
        return f;
    };
    const auto vector = [&] { return C::Vector{value(), value(), value(), value()}; };
    const auto matrix = [&] { return C::Matrix{vector(), vector(), vector(), vector()}; };
    Sample s{};
    s.box = {vector(), vector()};
    if (kind >= 3) {
        for (int i = 0; i < 3; ++i)
            if (s.box.minimum[i] > s.box.maximum[i]) std::swap(s.box.minimum[i], s.box.maximum[i]);
    }
    s.model = matrix();
    s.link = {matrix(), matrix(), vector()};
    for (auto* p : {&s.frustum.depth, &s.frustum.sides, &s.frustum.far_sides}) {
        p->normals = {vector(), vector(), vector()};
        p->absolute_normals = p->normals;
        for (auto& normal : p->absolute_normals)
            for (float& v : normal) v = std::fabs(v);
        p->offsets = vector();
        if (kind == 4 || (kind == 5 && p != &s.frustum.far_sides))
            p->offsets.fill(20.f);
    }
    return s;
}

static bool same(const std::optional<C::Matrix>& a, const std::optional<C::Matrix>& b) {
    return a.has_value() == b.has_value() && (!a || !std::memcmp(&*a, &*b, sizeof(C::Matrix)));
}

// Cells and the load functions have no public reference entry points.
// Compare their outputs with the same seeded cases run in the scalar build.
template<class T>
static bool check(std::FILE* stream, const T& value) {
    if (!PS2R_SIMD_DISPATCH) return std::fwrite(&value, sizeof value, 1, stream) == 1;
    T expected;
    return std::fread(&expected, sizeof expected, 1, stream) == 1 &&
           std::memcmp(&expected, &value, sizeof expected) == 0;
}

int main() {
    const auto& cpu = ps2r::platform::host::Cpu();
    const char* forced = std::getenv("TE_CULLING_SSE2");
    std::printf("dispatch=%d avx2=%d fma3=%d TE_CULLING_SSE2=%s\n",
                PS2R_SIMD_DISPATCH, cpu.avx2, cpu.fma3, forced ? forced : "0");
    std::mt19937 rng(0x17c011);
    const int original = std::fegetround();
    const unsigned saved = _mm_getcsr();
    auto* reference = std::fopen("box_reference.bin", PS2R_SIMD_DISPATCH ? "rb" : "wb");
    if (!reference) return 2;
    int total = 0, visible = 0, clipped = 0;
    for (int mode : {FE_TOWARDZERO, FE_TONEAREST, FE_UPWARD, FE_DOWNWARD}) {
        if (std::fesetround(mode)) return 2;
        constexpr unsigned ftz = 1u << 15, daz = 1u << 6;
        for (unsigned flags : {0u, ftz, daz, ftz | daz}) {
            _mm_setcsr((_mm_getcsr() & ~(ftz | daz)) | flags);
            for (int i = 0; i < (mode == FE_TOWARDZERO ? 60000 : 4000); ++i) {
                auto s = makeSample(rng, i % 6);
                auto ref = C::TestBoxAtReference(s.frustum, s.link, s.box, s.model);
                auto run = C::TestBoxAt(s.frustum, s.link, s.box, s.model);
                auto cell = C::TestBox(s.frustum, s.box);
                if (!check(reference, cell.outside) || !check(reference, cell.clipped)) {
                    std::printf("Cell mismatch mode %d flags %u case %d\n", mode, flags, i);
                    return 1;
                }
                if (i % 13 == 0) {
                    C::View view{s.link.to_clip, s.link.to_screen, s.link.camera};
                    auto link = C::LoadLink(view, s.model, s.model);
                    auto model = C::LoadModel(s.link, s.model);
                    if (!check(reference, link.to_clip) || !check(reference, link.to_screen) ||
                        !check(reference, link.camera) || !check(reference, model.to_screen) ||
                        !check(reference, model.distance)) {
                        std::printf("Matrix mismatch mode %d flags %u case %d\n", mode, flags, i);
                        return 1;
                    }
                }
                if (run.visibility.outside != ref.visibility.outside || run.visibility.clipped != ref.visibility.clipped ||
                    run.distance != ref.distance || !same(run.to_screen, ref.to_screen) || !same(run.to_clip, ref.to_clip) ||
                    std::fegetround() != mode || (_mm_getcsr() & (ftz | daz)) != flags) {
                    std::printf("Mismatch mode %d flags %u case %d. Expected %x/%x, got %x/%x\n", mode, flags, i,
                                ref.visibility.outside, ref.visibility.clipped, run.visibility.outside, run.visibility.clipped);
                    return 1;
                }
                ++total;
                visible += run.to_screen.has_value();
                clipped += run.to_clip.has_value();
            }
        }
    }
    if (std::fclose(reference)) return 2;
    std::printf("%d exact matches (visibility and cells), visible=%d clipped=%d\n", total, visible, clipped);
    _mm_setcsr(saved);
    std::fesetround(FE_TOWARDZERO);
    std::vector<Sample> samples;
    for (int i = 0; i < 436; ++i) samples.push_back(makeSample(rng, 3 + i % 3));
    uint64_t checksum = 0;
    using Clock = std::chrono::steady_clock;
    std::vector<double> timings;
    for (int repeat = 0; repeat < 21; ++repeat) {
        auto start = Clock::now();
        for (int i = 0; i < 25; ++i)
            for (const auto& s : samples) {
                auto out = C::TestBoxAtVisibility(s.frustum, s.link, s.box, s.model);
                checksum += out.visibility.outside + out.visibility.clipped + out.distance;
            }
        timings.push_back(std::chrono::duration<double, std::milli>(Clock::now() - start).count() / 25);
    }
    std::sort(timings.begin(), timings.end());
    std::printf("436 synthetic visibility tests, median %.4f ms, checksum %llu\n", timings[10],
                static_cast<unsigned long long>(checksum));
    // Approximate operation counts from a gameplay window of the RC17 bench.
    timings.clear();
    checksum = 0;
    for (int repeat = 0; repeat < 21; ++repeat) {
        auto start = Clock::now();
        for (int i = 0; i < 25; ++i) {
            for (int j = 0; j < 224; ++j) {
                const auto& s = samples[j];
                auto cell = C::TestBox(s.frustum, s.box);
                checksum += cell.outside + cell.clipped;
            }
            for (int j = 0; j < 131; ++j) {
                const auto& s = samples[j];
                auto m = j < 118 ? C::ScreenMatrix(s.link, s.model) : C::ClipMatrix(s.link, s.model);
                uint32_t bits;
                std::memcpy(&bits, &m[3][0], sizeof bits);
                checksum += bits;
            }
        }
        timings.push_back(std::chrono::duration<double, std::milli>(Clock::now() - start).count() / 25);
    }
    std::sort(timings.begin(), timings.end());
    std::printf("224 cells + 131 matrices, median %.4f ms, checksum %llu\n", timings[10],
                static_cast<unsigned long long>(checksum));
    std::fesetround(original);
    _mm_setcsr(saved);
    return visible > clipped && clipped > 0 && visible < total ? 0 : 1;
}
