// Run with tools/test_pc_skin.ps1. Include the implementation to exercise the
// scalar reference in the same process, without a second public entry point.
#include "games/slus_20909_crash_twinsanity/vu1_library/skinned_lit_strip.cpp"
#include <algorithm>
#include <array>
#include <cfenv>
#include <chrono>
#include <cstdio>
#include <random>

using Memory = std::array<uint8_t, 16384>;
constexpr u32 kTop = 180, kNode = 32, kOut = 580;

static void Fill(Memory& data, std::mt19937& rng, u32 count, unsigned kind, u32 dest) {
    QwPtr m{data.data()};
    const auto word = [&]() -> u32 {
        if (kind == 1) return rng();
        if (kind == 2) {
            static constexpr u32 edge[] = {0, 1, 0x007fffff, 0x00800000, 0x3f800000, 0x4f000000,
                0x7f7fffff, 0x7f800000, 0x7fc00000, 0x7f800001};
            return edge[rng()%10] ^ (rng() & 0x80000000u);
        }
        return f2bits((int(rng()%24001)-12000) / 8103.f);
    };
    m.SetW(1, 0, dest);
    m.SetW(3, 0, 0);
    m.SetW(kTop+1, 0, count * 4);
    for (int k=0; k<4; ++k) {
        m.SetW(kTop, k, rng());
        m.SetW(kNode+2, k, word());
        for (u32 row=78; row<=88; ++row) m.SetW(row, k, word());
        for (u32 v=0; v<count; ++v) {
            const u32 base = kTop + 3 + v*4;
            m.SetW(base, k, word());
            m.SetW(base+1, k, word());
            m.SetW(base+2, k, k==3 ? rng() : word());
            m.SetW(base+3, k, kind ? rng() : rng() % 256);
        }
    }
    if (kind == 3) for (u32 row=78; row<82; ++row) m.SetW(row, 3, 0x80000000u);
}

static int Compare(std::mt19937& rng) {
    Memory ref{}, test{};
    for (auto& byte : ref) byte = uint8_t(rng());
    const int saved = std::fegetround();
    unsigned checked = 0;
    for (int rounding : {FE_TOWARDZERO, FE_TONEAREST, FE_DOWNWARD, FE_UPWARD}) {
        if (std::fesetround(rounding)) return 2;
        if (rounding != FE_TOWARDZERO && LitTier() != 0) return 3;
        for (unsigned trial = 0; trial < 8192; ++trial) {
            // Include address wrap, input/output aliasing, and invalid counts.
            const u32 dest = trial%13==1 ? 1018 : trial%13==2 ? kTop+7 : kOut;
            Fill(ref, rng, 3+rng()%60, trial%8 < 4 ? 0 : trial%3+1, dest);
            if (trial%127==0) QwPtr{ref.data()}.SetW(kTop+1, 0, trial%12);
            test = ref;
            const bool a = LitBody<void>({ref.data()}, kNode, kTop);
            const bool b = SkinnedLitStrip::RunSkinnedLitBody({test.data()}, kNode, kTop);
            if (a!=b || test!=ref || std::fegetround()!=rounding) {
                const auto p = std::mismatch(ref.begin(), ref.end(), test.begin()).first;
                std::fprintf(stderr, "mismatch trial=%u rounding=%d byte=%td\n", trial, rounding, p-ref.begin());
                return 4;
            }
            ++checked;
        }
    }
    std::fesetround(saved);
    std::printf("%u memory images (16384 bytes each) and return values identical\n", checked);
    return 0;
}

int main() {
    std::mt19937 rng(0xa9c711);
    if (const int failed = Compare(rng)) return failed;
    if (std::fesetround(FE_TOWARDZERO)) return 5;
    const auto& cpu = ps2r::platform::host::Cpu();
    const char* mode = std::getenv("TE_GFX_MESH_SIMD");
    const int expected = mode && !std::strcmp(mode, "0") ? 0 :
        (cpu.fma3 && cpu.avx2 && !(mode && !std::strcmp(mode, "1")) ? 2 : 1);
    if (LitTier()!=expected) return 6;
    std::printf("TE_GFX_MESH_SIMD=%s actual=%d\n", mode ? mode : "auto", LitTier());
    using Clock = std::chrono::steady_clock;
    for (u32 count : {8, 32, 56}) {
        Memory buf{};
        Fill(buf, rng, count, 0, kOut);
        QwPtr m{buf.data()};
        std::array<double, 17> times{};
        u32 checksum = 0;
        for (auto& t : times) {
            const auto start = Clock::now();
            for (u32 i=0; i<2000; ++i) {
                m.SetW(81, 0, f2bits(32768.f + float(i%128)));
                if (!SkinnedLitStrip::RunSkinnedLitBody(m, kNode, kTop)) return 7;
                checksum += m.W(kOut + 3 * count, 0);
            }
            t = std::chrono::duration<double,std::micro>(Clock::now()-start).count()/2000;
        }
        std::sort(times.begin(), times.end());
        std::printf("%u vertices median %.3f us checksum %08x\n", count, times[8], checksum);
    }
}
