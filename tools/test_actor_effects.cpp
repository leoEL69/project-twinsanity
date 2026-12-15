// Run tools/test_actor_effects.ps1 from the checkout.
#include "games/slus_20909_crash_twinsanity/hle/math/particle_view_math.h"
#include "games/slus_20909_crash_twinsanity/hle/graphics/effects/shadow_geometry.h"
#include "engine/platform/host/platform.h"

#include <algorithm>
#include <cfenv>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>

using Vector = title::ParticleViewMath::Vector;
using Matrix = title::ParticleViewMath::Matrix;
#include "particle_view.inc"

using Shadow = title::ShadowGeometry;
using Positions = std::vector<ps2r::gs::VertexRec>;
using Ends = std::vector<uint32_t>;

static bool sameParticleRecord(ParticleView& view, std::mt19937& rng) {
    const auto vector = [&] {
        Vector v;
        for (auto& x : v) {
            uint32_t bits = rng();
            std::memcpy(&x, &bits, sizeof x);
        }
        return v;
    };
    view.camera = vector();
    for (auto& v : view.toScreen) v = vector();
    for (auto& v : view.planes) v = vector();
    view.Pack();
    title::ParticleViewMath::View ref{};
    for (int group = 0; group < 2; ++group) {
        const int base = group * 7;
        for (int lane = 0; lane < 4; ++lane) {
            const int pi = group * 4 + lane;
            const Vector plane = pi < 6 ? view.planes[pi] : Vector{};
            for (int k = 0; k < 3; ++k) {
                ref.qw[base + k][lane] = std::fabs(plane[k]);
                ref.qw[base + 3 + k][lane] = plane[k];
            }
            ref.qw[base + 6][lane] = plane[3];
        }
    }
    ref.qw[14] = {view.camera[0], view.camera[1], view.camera[2], 1.f};
    for (int i = 0; i < 4; ++i) ref.qw[15 + i] = view.toScreen[i];
    return std::memcmp(ref.qw.data(), view.record.qw.data(), sizeof ref.qw) == 0;
}

static Shadow::View makeView(float shift) {
    Shadow::View v{};
    v.clip = {{{1,0,0,0}, {0,1,0,0}, {0,0,1,0}, {shift,0,0,1}}};
    v.screen = {{{1280,0,0,0}, {0,960,0,0}, {0,0,-65536,.125f}, {32768 + 1280*shift,32768,-2147483520.f,1}}};
    v.guard = {1,1,1,1};
    v.offset = {1920,1936};
    return v;
}

static Shadow::Mesh makeMesh(std::mt19937& rng, unsigned count, unsigned copies) {
    Shadow::Mesh m;
    auto coord = [&] { return float(int(rng() % 1800) - 900) / 1000.f; };
    for (unsigned i = 0; i < copies; ++i) {
        Shadow::Strip strip;
        for (unsigned j = 0; j < count; ++j) {
            Shadow::Vertex v;
            if (!i) v.position = {coord(), coord(), coord()};
            else v.position = m.strips[0].vertices[(i+j)%count].position;
            v.restart = j < 2 || (rng() % 17 == 0);
            v.reverse_fan = rng() % 2;
            strip.vertices.push_back(v);
        }
        m.strips.push_back(std::move(strip));
    }
    return m;
}

static double timeRuns(const Shadow::Mesh& mesh, const Shadow::Shared* index) {
    using Clock = std::chrono::steady_clock;
    const auto view = makeView(.02f);
    Positions verts;
    Ends ends;
    std::vector<double> times;
    for (int k = 0; k < 15; ++k) {
        const auto begin = Clock::now();
        for (int j = 0; j < 100; ++j) {
            if (index) Shadow::BuildRunsShared(mesh, *index, view, verts, ends);
            else Shadow::BuildRuns(mesh, view, verts, ends);
        }
        times.push_back(std::chrono::duration<double, std::micro>(Clock::now()-begin).count() / 100);
    }
    std::sort(times.begin(), times.end());
    return times[7];
}

int main() {
    const char* requested = std::getenv("TE_GFX_SHADOW_SIMD");
    std::printf("TE_GFX_SHADOW_SIMD=%s fma3=%d\n", requested ? requested : "auto", ps2r::platform::host::Cpu().fma3);
    std::mt19937 rng(0x55cc77);
    const int previous = std::fegetround();
    ParticleView views[64]{};
    unsigned comparisons = 0, skipped = 0, groups = 0;
    for (int mode : {FE_TONEAREST, FE_TOWARDZERO, FE_DOWNWARD, FE_UPWARD}) {
        if (std::fesetround(mode)) return 2;
        for (int i = 0; i < 4096; ++i) {
            if (!sameParticleRecord(views[i % 64], rng)) return 3;
            const auto mesh = makeMesh(rng, 3 + rng() % 36, 1 + rng() % 4);
            Shadow::Shared index;
            if (Shadow::Share(mesh, index) != Shadow::Result::Ok) return 4;
            for (float shift : {0.f, .65f, -1.25f, 3.f}) {
                auto view = makeView(shift);
                if (i % 4 == 1) {
                    view.clip[0] = {.88f,-.37f,.29f,-.42f};
                    view.clip[1] = {.21f,.76f,-.03f,.19f};
                    view.guard = {1.08f,.8f,1.3f,1.f};
                    view.screen[0] = {1395.2f,-219.7f,17.8f,.023f};
                } else if (i % 4 == 2) {
                    view.clip[3][3] = (i & 4) ? -0.f : 0.f;
                    view.screen[3][3] = (i & 8) ? -0.f : 0.f;
                    view.screen[2][3] = -0.f;
                } else if (i % 4 == 3) {
                    view.clip[0][1] = 0x1p-126f;
                    view.screen[1][3] = 0x1p-130f;
                    view.screen[3][2] = (i & 4) ? 0x1p31f : -0x1p31f;
                }
                Positions ref, run;
                Ends refEnds, ends;
                Shadow::SharedCensus stats;
                auto a = Shadow::BuildRuns(mesh, view, ref, refEnds);
                auto b = Shadow::BuildRunsShared(mesh, index, view, run, ends, &stats);
                if (a != Shadow::Result::Ok || a != b || ends != refEnds || ref.size() != run.size() ||
                    (!ref.empty() && std::memcmp(ref.data(), run.data(), ref.size()*sizeof(ref[0]))) ||
                    std::fegetround() != mode) {
                    std::fprintf(stderr, "Divergence mode=%d mesh=%d shift=%g\n", mode, i, shift);
                    return 5;
                }
                ++comparisons;
                groups += unsigned(ends.size());
                skipped += unsigned(stats.strips_skipped);
            }
        }
    }
    std::fesetround(previous);
    std::printf("16384 particle views identical, %u shadows identical, %u groups, %u skipped strips\n",
                comparisons, groups, skipped);
    for (unsigned copies : {1u, 2u, 3u}) {
        auto mesh = makeMesh(rng, 32, copies);
        Shadow::Shared index;
        if (Shadow::Share(mesh, index) != Shadow::Result::Ok) return 6;
        std::printf("32 positions x %u strips, reference %.3f us, indexed %.3f us\n",
                    copies, timeRuns(mesh,nullptr), timeRuns(mesh,&index));
    }
    return groups && skipped ? 0 : 7;
}
