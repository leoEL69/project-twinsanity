// Standalone differential test. Link with ray_math.cpp and rounding_guard.cpp
// using the game's C++17, -ffp-contract=off and optimisation settings.
#include "games/slus_20909_crash_twinsanity/hle/math/ray_math.h"

#include <cfenv>
#include <cstdio>
#include <cstring>
#include <random>

using M = title::RayMath;
using V = M::Vector;

static float raw(uint32_t bits) {
    float v;
    std::memcpy(&v, &bits, sizeof v);
    return v;
}

int main() {
    std::mt19937 rng(0x16c01);
    constexpr uint32_t edge[] = {
        0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x00800000, 0x80800000, 0x7f7fffff,
        0xff7fffff, 0x7f800000, 0xff800000, 0x7fc00000, 0xff800001, 0x3f800000, 0xbf800000, 0x3dcccccd
    };
    const int original = std::fegetround();
    int cases = 0, hits = 0;
    for (const int mode : {FE_TOWARDZERO, FE_TONEAREST, FE_UPWARD, FE_DOWNWARD}) {
        if (std::fesetround(mode) != 0) return 2;
        const int count = mode == FE_TOWARDZERO ? 1000000 : 20000;
        for (int i = 0; i < count; ++i) {
            const auto value = [&] {
                if (i % 10 == 0) return raw(rng());
                if (i % 10 == 1) return raw(edge[rng() % 16]);
                return float(int(rng() % 100000) - 50000) / 100.f;
            };
            const auto point = [&] { return V{value(), value(), value(), 1.f}; };
            M::Triangle t{point(), point(), point()};
            M::Ray ray{point(), point()};
            V nearest{value(), value(), value(), (i % 3 == 0) ? value() : 1.f};
            switch (i % 10) {
                case 2: t[2] = t[0]; break;
                case 3: ray.end = ray.start; break;
                case 4: ray.end = t[0]; break;
                case 5: ray.start = t[2]; break;
                case 6: {
                    const float z = t[0][2];
                    t[1][2] = t[2][2] = z;
                    ray.start = ray.end = t[1];
                    ray.start[2] += 1.f;
                    ray.end[2] -= 1.f;
                    if (i % 4 == 0) nearest[3] = 0.5f;
                    break;
                }
            }
            const V sentinel{3.5f, -0.f, 9.f, 17.f};
            V hit = sentinel;
            const auto ref = M::Test(ray, t, nearest);
            const bool accepted = M::Nearer(ray, t, nearest, hit);
            const V& expected = ref.nearer ? ref.hit : sentinel;
            if (accepted != ref.nearer || std::memcmp(hit.data(), expected.data(), sizeof(V)) ||
                std::fegetround() != mode) {
                std::fprintf(stderr, "Mismatch at mode %d case %d (flags %#x)\n", mode, i, ref.flags);
                return 1;
            }
            ++cases;
            hits += accepted;
        }
    }
    std::fesetround(original);
    std::printf("%d exact matches (%d hits, %d misses)\n", cases, hits, cases - hits);
    return hits && hits < cases ? 0 : 1;
}
