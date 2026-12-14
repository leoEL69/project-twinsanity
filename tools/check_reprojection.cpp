// Differential test for the actual Windows x64 interpolation path. Reuse
// the engine's camera and vertex fixtures and run its own tests as well.
#define main RunEngineInterpolationTests
#include "tests/render/test_scene_interpolator.cpp"
#undef main

#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstring>
#include <limits>
#include <random>

using namespace ps2r::ps2e;

int main() {
    if (RunEngineInterpolationTests()) return 1;
    constexpr int groups = 420;
    std::mt19937 rng(77);
    InterpScene scene[2];
    std::vector<Quad> draws[2];
    std::vector<InterpItem> items[2];
    std::vector<InterpOutput> out[2];
    SceneInterpolator engines[2];
    for (int i = 0; i < 2; ++i) {
        auto options = engines[i].GetOptions();
        options.reuse_vertices = true;
        options.check_displacement = false;
        options.batch_rigid_vertices = i != 0;
        engines[i].SetOptions(options);
        scene[i].off_x = kOffX;
        scene[i].off_y = kOffY;
        Camera(scene[i].camera, .035f*i, .04f*i, .10f*i);
        draws[i].resize(groups);
        for (int j = 0; j < groups; ++j) {
            float m[16];
            RotationY(m, 25.0 + (j % 87) + i);
            m[12] = float(j % 18) - 9 + i*.1f;
            m[13] = float(j % 7) - 3;
            m[14] = float(12 + (j % 10));
            auto& q = draws[i][j];
            MakeQuad(q, m, scene[i].camera, j + 1);
            q.verts.clear();
            const int count = (j % 13 == 0 ? 1200 : j % 4 == 0 ? 300 : 75) + (j % 4)*3;
            for (int v = 0; v < count; ++v) {
                auto unit = [&] { return float(rng() % 65536) / 65536.f; };
                float x = unit(), y = unit(), z = unit(), s = unit(), t = unit();
                auto a = Project(m, scene[i].camera, x, y, z, s, t);
                a.r = uint8_t(rng()); a.g = uint8_t(rng()); a.b = uint8_t(rng()); a.a = uint8_t(rng());
                if (j % 7 == 0 || v % 113 == 0) a.q = 0;  // affine and projective in one batch
                q.verts.push_back(a);
            }
            q.item.count = uint32_t(q.verts.size());
            q.item.verts = q.verts.data();
            items[i].push_back(q.item);
        }
        scene[i].items = items[i].data();
        scene[i].count = groups;
    }
    uint64_t checked = 0;
    auto compare = [&](double fraction) {
        for (int i = 0; i < 2; ++i) {
            assert(engines[i].Interpolate(scene[0], scene[1], fraction, out[i]));
            assert(out[i].size() == groups);
        }
        for (int j = 0; j < groups; ++j) {
            const auto& a = out[0][j];
            const auto& b = out[1][j];
            assert(a.count == b.count && a.state == b.state);
            assert(!std::memcmp(a.verts, b.verts, a.count * sizeof(*a.verts)));
            checked += a.count;
        }
    };
    for (int i = 0; i < 16; ++i) compare(i / 15.);
    // A bad vertex in any lane rejects the item, never a prefix or an
    // adjacent draw. Check both retained and freshly allocated scratch.
    for (int lane = 0; lane < 4; ++lane) {
        for (auto& engine : engines) {
            auto options = engine.GetOptions();
            options.reuse_vertices = lane % 2 != 0;
            engine.SetOptions(options);
        }
        auto& z = draws[1][2].verts[8 + lane].z;
        const float original = z;
        z = std::numeric_limits<float>::quiet_NaN();
        compare(.333);
        for (int i = 0; i < 2; ++i) assert(out[i][2].verts == items[1][2].verts);
        z = original;
    }
    // Interleave timing order. A host load spike should not fail the
    // correctness test or be mistaken for a gain in displayed FPS.
    std::vector<double> times[2];
    for (int i = 0; i < 300; ++i) {
        scene[0].ordinal = 1 + i/2;
        scene[1].ordinal = scene[0].ordinal + 1;
        for (int j = 0; j < 2; ++j) {
            const int mode = j ^ (i & 1);
            const auto start = std::chrono::steady_clock::now();
            assert(engines[mode].Interpolate(scene[0], scene[1], (i % 2 + 1)/3., out[mode]));
            const auto elapsed = std::chrono::steady_clock::now() - start;
            if (i >= 20) times[mode].push_back(std::chrono::duration<double, std::micro>(elapsed).count());
        }
    }
    for (auto& t : times) std::sort(t.begin(), t.end());
    std::printf("OK: vertex comparisons %llu, groups %d, samples %zu, scalar median %.3f us, batched median %.3f us\n",
                (unsigned long long)checked, groups, times[0].size(), times[0][140], times[1][140]);
}
