// Run test_pc_mesh.ps1. The scalar process records the complete ordered callback
// stream, including class changes. Each SIMD process must consume it exactly.
#include "engine/platform/host/platform.h"
#include "games/slus_20909_crash_twinsanity/hle/graphics/mesh_geometry.h"

#include <algorithm>
#include <cfenv>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <immintrin.h>
#include <random>

PS2R_FENV_ACCESS_ON

namespace {
using Mesh = title::MeshGeometry;
using Draw = ps2r::gs::DrawIr;
using Rec = ps2r::gs::VertexRec;
using RGBA = std::array<uint8_t, 4>;
constexpr size_t bytes = offsetof(Rec, pad);
static_assert(bytes == 34 && offsetof(Rec, draw_kick) + 1 == bytes);

struct Trace {
    std::FILE* file;
    bool record;
    unsigned test = 0, event = 0, draws = 0, fans = 0, classes = 0, vertices = 0;

    [[noreturn]] void Fail(const char* what) const {
        std::fprintf(stderr, "case %u event %u: %s\n", test, event, what);
        std::exit(1);
    }
    void Check(const void* ptr, size_t n, int index = -1) {
        if (record) {
            if (std::fwrite(ptr, n, 1, file) != 1) Fail("write failed");
            return;
        }
        uint8_t expected[bytes];
        if (n > bytes || std::fread(expected, n, 1, file) != 1) Fail("truncated reference");
        const auto* got = static_cast<const uint8_t*>(ptr);
        for (size_t i = 0; i < n; ++i) if (expected[i] != got[i]) {
            std::fprintf(stderr, "%s %d byte %zu expected %02x got %02x\n",
                         index < 0 ? "header" : "vertex", index, i, expected[i], got[i]);
            Fail("mismatch");
        }
    }
    void Header(uint32_t kind, uint32_t value) {
        ++event;
        const uint32_t h[] = {kind, value};
        Check(h, sizeof h);
    }
    static void Class(void* p, uint8_t value) {
        auto& t = *static_cast<Trace*>(p);
        ++t.classes;
        t.Header(1, value);
    }
    static void Sink(void* p, const Rec* v, size_t count, bool fan) {
        auto& t = *static_cast<Trace*>(p);
        if (!v || !count || count % 3 || count > Mesh::kMaxOutputVertices) t.Fail("invalid sink size");
        ++t.draws;
        t.fans += fan;
        t.vertices += unsigned(count);
        t.Header(fan ? 2 : 3, uint32_t(count));
        for (size_t i = 0; i < count; ++i) t.Check(v + i, bytes, int(i));
    }
};

std::mt19937 rng(0x19c011);
float Bits(uint32_t n) {
    float x;
    std::memcpy(&x, &n, sizeof x);
    return x;
}
float Extreme() {
    static constexpr uint32_t edges[] = {
        0, 1, 0x007fffff, 0x00800000, 0x00800001, 0x3f7fffff, 0x3f800000, 0x3f800001,
        0x3f000000, 0x4effffff, 0x4f000000, 0x4f000001, 0x5f800000, 0x7f7fffff
    };
    return Bits(edges[rng() % std::size(edges)] | (rng() & 0x80000000u));
}
float Unit() { return float(int(rng() % 8193) - 4096) / 4096.f; }
RGBA Colour() { return {uint8_t(rng()), uint8_t(rng()), uint8_t(rng()), uint8_t(rng())}; }

struct Case {
    Mesh::Prepared prepared;
    Mesh::View view;
    Draw state{};
    std::vector<uint8_t> classes;
    std::vector<RGBA> colours;

    Mesh::Result Run(Mesh::Sink sink, void (*change)(void*, uint8_t), void* p) const {
        auto v = view;
        if (!classes.empty()) {
            v.classes = classes.data();
            v.classed = change;
        }
        return Mesh::BuildPrepared(prepared, v, state, colours.empty() ? nullptr : colours.data(), sink, p);
    }
};

Case Sample(unsigned i, bool benchmark) {
    Case c;
    c.state.prim_type = 4;
    c.state.tex_enabled = true;
    c.state.off_x = 1792.f;
    c.state.off_y = i % 2 ? 1824.f : 1792.f;
    auto& v = c.view;
    const unsigned kind = benchmark ? 0 : i % 8;
    v.clipped = benchmark ? i % 10 == 0 : i % 3 != 0;
    v.screen = {{{4096, 3, 100, 0.01f}, {-4, 3584, 80, -0.02f},
                 {2, -9, 65536, 0.25f}, {32768, 32768, 1048576, 1}}};
    v.clip = {{{1, 0, 0, 0}, {0, 1, 0, 0}, {0, 0, 1, 0}, {0, 0, 0, 1}}};
    v.guard = {1, 1, 1, 1};
    if (i % 4) v.scroll = {Unit(), Unit()};
    if (kind >= 2) {
        for (auto& row : v.screen) for (float& x : row) x = 8192 * Unit();
        for (auto& row : v.clip) for (float& x : row) x = Unit();
        for (float& x : v.guard) x += Unit() * .5f;
    }
    if (kind == 4) v.screen[3][3] = i % 16 < 8 ? -0.f : 0.f;
    if (kind == 5) {
        v.screen[rng() % 4][rng() % 4] = Extreme();
        v.clip[rng() % 4][rng() % 4] = Extreme();
        v.guard[rng() % 4] = Extreme();
        v.scroll[rng() % 2] = Extreme();
    }
    Mesh::Mesh source;
    source.strips.resize(benchmark ? 7 : 1 + rng() % 3);
    for (auto& strip : source.strips) {
        strip.vertices.resize(benchmark ? 22 : 3 + rng() % 36);
        for (auto& a : strip.vertices) {
            for (auto& p : a.position) p = kind == 0 ? Unit() * .9f : Unit() * 1.5f;
            a.stq = {Unit(), Unit(), rng() % 3 ? 1.f : Unit()};
            if (kind == 1) a.position[rng() % 3] = Bits(0x3f7fffffu + rng() % 3);
            if (kind >= 4) a.stq[rng() % 3] = Extreme();
            if (kind == 6) a.position[rng() % 3] = Extreme();
            if (kind == 7) {
                for (float& p : a.position) {
                    const uint32_t bits = rng();
                    p = Bits((bits & 0x7f800000u) == 0x7f800000u ? bits ^ 0x00800000u : bits);
                }
            }
            a.restart = !benchmark && rng() % 11 == 0;
            a.colour = Colour();
        }
        if (!benchmark && i % 7 == 0) strip.vertices[1].position = strip.vertices[0].position;
    }
    if (Mesh::Prepare(source, c.prepared) != Mesh::Result::Ok) std::exit(2);
    for (size_t n = 0; n < c.prepared.vertex_count; ++n) {
        if (i % 5 < 2) c.colours.push_back(Colour());
        if (!benchmark && i % 5) c.classes.push_back(uint8_t(i % 5 == 1 ? 255 : i % 5 == 2 ? rng() : n / 5));
    }
    return c;
}

void Differential(Trace& t) {
    const int original = std::fegetround();
    const unsigned saved = _mm_getcsr();
    constexpr unsigned ftz = 1u << 15, daz = 1u << 6;
    for (int mode : {FE_TOWARDZERO, FE_TONEAREST, FE_UPWARD, FE_DOWNWARD}) {
        if (std::fesetround(mode)) t.Fail("rounding mode unavailable");
        for (unsigned flags : {0u, ftz, daz, ftz | daz}) {
            _mm_setcsr((_mm_getcsr() & ~(ftz | daz)) | flags);
            for (unsigned i = 0; i < 384; ++i) {
                ++t.test;
                t.event = 0;
                const Case c = Sample(i, false);
                const auto result = c.Run(Trace::Sink, Trace::Class, &t);
                t.Header(4, uint32_t(result));
                if (result != Mesh::Result::Ok) t.Fail("unexpected failure");
                if (std::fegetround() != mode || (_mm_getcsr() & (ftz | daz)) != flags)
                    t.Fail("rounding or denormal flags changed");
            }
        }
    }
    std::fesetround(original);
    _mm_setcsr(saved);
    if (!t.record && (std::fgetc(t.file) != EOF || std::ferror(t.file))) t.Fail("reference not fully consumed");
    if (std::fclose(t.file) || !t.classes || !t.fans || t.draws <= t.fans) t.Fail("incomplete test");
    std::printf("%s %u cases, %u class changes, %u draws (%u fans), %u vertices x %zu bytes\n",
                t.record ? "Recorded" : "Matched", t.test, t.classes, t.draws, t.fans, t.vertices, bytes);
}

void Timing() {
    // RC18 profile/chase averaged ~47k scene triangles and ~345 rigid/placed
    // calls per frame. Model that volume in isolation, not whole-game FPS.
    rng.seed(0x19face);
    std::vector<Case> frame;
    for (unsigned i = 0; i < 336; ++i) frame.push_back(Sample(i, true));
    const auto sink = [](void* p, const Rec* v, size_t count, bool) {
        *static_cast<uint64_t*>(p) += count + v[0].r + v[count - 1].g;
    };
    using Clock = std::chrono::steady_clock;
    std::vector<double> ms;
    uint64_t sum = 0;
    for (int i = -3; i < 41; ++i) {
        const auto start = Clock::now();
        for (const auto& c : frame)
            if (c.Run(sink, nullptr, &sum) != Mesh::Result::Ok) std::exit(2);
        if (i >= 0) ms.push_back(std::chrono::duration<double, std::milli>(Clock::now() - start).count());
    }
    std::sort(ms.begin(), ms.end());
    std::printf("Synthetic frame (336 builds, 2352 strips, 47040 input triangles), median %.4f ms, p95 %.4f ms, checksum %llu\n",
                ms[20], ms[38], static_cast<unsigned long long>(sum));
}
} // namespace

int main() {
    const char* mode = std::getenv("TE_GFX_MESH_SIMD");
    if (!mode || *mode < '0' || *mode > '2' || mode[1]) return 2;
    const auto& cpu = ps2r::platform::host::Cpu();
    std::printf("TE_GFX_MESH_SIMD=%s dispatch=%d avx2=%d fma3=%d\n", mode, PS2R_SIMD_DISPATCH, cpu.avx2, cpu.fma3);
    const bool record = *mode == '0';
    Trace t{std::fopen("mesh_reference.bin", record ? "wb" : "rb"), record};
    if (!t.file) return 2;
    Differential(t);
    Timing();
}
