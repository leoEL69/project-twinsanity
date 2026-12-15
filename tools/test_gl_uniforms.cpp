// Run through test_gl_uniforms.py. The two .inc files come from the production
// draw executor and shader library. No desktop window or GL context is needed.
#include "engine/platform/host/platform.h"
#include PS2R_GL_HEADER
#include "engine/render/backends/gl/gl_uniform_cache.h"
#include "engine/render/backends/gl/gl_shader_library.h"

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>

using ps2r::render::GlUniformCache;
using ps2r::render::GlUniformLocations;
#include "constants.inc"

static void Check(bool ok, const char* what) {
    if (!ok) {
        std::fprintf(stderr, "%s\n", what);
        std::exit(1);
    }
}

// The fixture writes small integers (exactly representable as floats) and
// floats. Record each program's state separately, including every array lane.
using Value = std::array<float, 32>;
using Uniforms = std::array<Value, 128>;
struct Screen {
    Uniforms held[2]{};
    unsigned program = 0;
    void UseProgram(unsigned id) { program = id; }
};
static Screen* active;
static Value& Slot(unsigned program, int location) {
    Check(program >= 1 && program <= 2 && location >= 0 && location < 128, "Invalid GL write");
    return active->held[program - 1][location];
}

PFNGLPROGRAMUNIFORM1IPROC glProgramUniform1i = [](unsigned p, int l, int a) { Slot(p, l) = {float(a)}; };
PFNGLPROGRAMUNIFORM1FPROC glProgramUniform1f = [](unsigned p, int l, float a) { Slot(p, l) = {a}; };
PFNGLPROGRAMUNIFORM2IPROC glProgramUniform2i = [](unsigned p, int l, int a, int b) { Slot(p, l) = {float(a), float(b)}; };
PFNGLPROGRAMUNIFORM2FPROC glProgramUniform2f = [](unsigned p, int l, float a, float b) { Slot(p, l) = {a, b}; };
PFNGLPROGRAMUNIFORM3FPROC glProgramUniform3f = [](unsigned p, int l, float a, float b, float c) { Slot(p, l) = {a, b, c}; };
PFNGLPROGRAMUNIFORM4FPROC glProgramUniform4f = [](unsigned p, int l, float a, float b, float c, float d) {
    Slot(p, l) = {a, b, c, d};
};
PFNGLPROGRAMUNIFORM4FVPROC glProgramUniform4fv = [](unsigned p, int l, int n, const float* v) {
    Check(n >= 0 && n <= 8, "Invalid GL array length");
    std::memcpy(Slot(p, l).data(), v, size_t(n) * 4 * sizeof(float));
};
// Only the single-program fallback uses the bound-program API.
PFNGLUNIFORM1IPROC glUniform1i = [](int l, int x) { Slot(1, l)[0] = float(x); };
PFNGLUNIFORM1FPROC glUniform1f = nullptr;
PFNGLUNIFORM2IPROC glUniform2i = nullptr;
PFNGLUNIFORM2FPROC glUniform2f = nullptr;
PFNGLUNIFORM3FPROC glUniform3f = nullptr;
PFNGLUNIFORM4FPROC glUniform4f = nullptr;
PFNGLUNIFORM4FVPROC glUniform4fv = nullptr;

struct GlShaderLibrary {
    GlUniformLocations loc;
    bool on = true, reflection = true;
    bool ReflectionDepth() const { return reflection; }
    using FastConstant = FastConstantSpec;
    static const FastConstant* FastConstants(int* n) {
        *n = int(std::size(kFastConstants));
        return kFastConstants;
    }
    const GlUniformLocations& Locations() const { return loc; }
    unsigned Ps2FastProgram() const { return 2; }
    unsigned Ps2Program() const { return 1; }
    bool Ps2FastEnabled() const { return on; }
};

struct FakeDevice {
    GlUniformCache u;
    Screen screen;
    GlShaderLibrary sh;
    GlUniformCache& Uniforms() { return u; }
    Screen& State() { return screen; }
    GlShaderLibrary& Shaders() { return sh; }
};

struct FixtureDrawState { bool reflection_depth = false; };

struct Test {
    FakeDevice dev_;
    unsigned draws_ps2_fast = 0, draws_ps2_full = 0;
    bool variant_known_ = false, variant_fast_ = false;
    uint32_t variant_gen_ = 0;
    uint64_t variant_watch_ = 0;
    Test& Census() { return *this; }
    bool Draw(FixtureDrawState s = {}, int again = 0, int mesh = 0, int tex_w = 0, int tex_h = 0, int first = 0) {
#include "desktop.inc"
    }

    void Relink(bool defer, int generation) {
        active = &dev_.screen;
        auto& u = dev_.u;
        _putenv_s("TE_GFX_UNIFORM_SYNC", defer ? "1" : "0");
        dev_.screen = {};
        u.SetMirror({});
        u.SetPrograms(0, 0);
        u.Clear();
        Check(!u.Deferred(), "Single shader must stay immediate");
        u.Set1i(3, 42);
        Check(Slot(1, 3)[0] == 42, "Single shader did not receive update");

        std::vector<std::pair<int, int>> pairs;
        for (int i = 16; i < 48; ++i) pairs.emplace_back(i, i + 60);
        u.SetMirror(pairs);
        u.SetPrograms(1, 2);
        u.Clear();
        Check(u.Deferred() == defer, "Deferred mode mismatch");
        int i = generation;
        for (auto& c : kFastConstants) {
            int& loc = dev_.sh.loc.*(c.field);
            loc = i++ % int(std::size(kFastConstants));
            u.Set1i(loc, c.value);
        }
        for (int k = 16; k < 48; ++k) {
            if (k != 22) u.Set1i(k, 0);
        }
    }

    void Step(int i, unsigned random, bool mixed) {
        auto& u = dev_.u;
        active = &dev_.screen;
        int a = int(random % 80);
        if (mixed) {
            dev_.sh.on = i % 251 > 3;
            const auto& c = kFastConstants[(i / 21) % std::size(kFastConstants)];
            u.Set1i(dev_.sh.loc.*(c.field), i % 21 < 5 ? 1 - c.value : c.value);
            if (i % 11 == 0) u.Set1i(16, -100);
            if (i % 293 == 0) u.Set1i(53, a);  // no mirror
        }
        if (i % 3 == 0) u.Set1i(16, a);
        if (i % 7 == 0) u.Set1f(17, float(a) * .45f);
        if (i % 4 == 0) u.Set2i(18, a, a * 2);
        if (i % 2 == 0) u.Set2f(19, float(a), float(a * 3));
        if (i % 12 == 0) u.Set3f(20, float(a), float(a + 1), float(a * 8));
        if (i % 26 == 0) u.Set4f(21, float(a), float(a * 2), float(a + 5), float(-a));
        if (i % 5 == 0) {
            float array[28] = {};
            array[0] = float(a);
            array[27] = float(2 * a);
            u.Set4fv(22, 7, array);
        }
        u.Set1i(-1, a);
        Draw();
        bool expected = dev_.sh.on;
        for (auto& c : kFastConstants) expected = expected && u.Holds1i(dev_.sh.loc.*(c.field), c.value);
        Check(dev_.screen.program == (expected ? 2u : 1u), "Stale shader selection");
    }
};

int main() {
    // A material change must select the matching depth path even when
    // the folded uniforms and their generation remain unchanged.
    for (bool defer : {false, true}) {
        Test probe;
        probe.Relink(defer, 0);
        for (bool enabled : {true, false}) {
            probe.dev_.sh.reflection = enabled;
            for (bool marked : {false, true, true, false}) {
                probe.Draw({marked});
                Check(probe.dev_.screen.program == (marked && enabled ? 1u : 2u),
                      "Reflection state leaked through the uniform cache");
            }
        }
    }
    std::mt19937 rng(180);
    for (bool mixed : {false, true}) {
        Test ref, candidate;
        for (int i = 0; i < 30000; ++i) {
            if (i % 1250 == 0) {
                ref.Relink(false, i / 1250);
                candidate.Relink(true, i / 1250);
            }
            auto a = rng();
            ref.Step(i, a, mixed);
            candidate.Step(i, a, mixed);
            unsigned p = ref.dev_.screen.program - 1;
            Check(candidate.dev_.screen.program == p + 1, "Variant mismatch");
            Check(!std::memcmp(&ref.dev_.screen.held[p], &candidate.dev_.screen.held[p], sizeof(Uniforms)),
                  "Program data mismatch");
        }
        auto& u = candidate.dev_.u;
        Check(u.CheckedSyncs() == 30000 && !u.CheckMismatches(), "Uniform check failures");
        Check(u.Sent() < ref.dev_.u.Sent(), "No call reduction");
        std::printf("%s fast=%u full=%u calls before=%llu after=%llu checks=%llu mismatches=%llu\n",
                    mixed ? "mixed" : "fast-only", candidate.draws_ps2_fast, candidate.draws_ps2_full,
                    ref.dev_.u.Sent(), u.Sent(), u.CheckedSyncs(), u.CheckMismatches());
    }
}
