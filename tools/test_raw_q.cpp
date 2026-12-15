// Compare the actual PC_RAW_VERTICES shader with the CPU fallback on real GL.
#include "engine/platform/host/platform.h"
#include PS2R_GL_HEADER
#include "engine/gs/hle/ir/draw_ir.h"
#include "engine/gs/hle/texsrc/texture_source.h"
#include "engine/platform/sdl/gl_context.h"
#include "engine/platform/sdl/window.h"
#include "engine/render/backends/gl/gl_device.h"

#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

using namespace ps2r;
using namespace ps2r::render;

int main() {
    platform::Window win;
    platform::GlContext ctx;
    if (!win.Create(true, 64, 64, "test_raw_q") || !ctx.Create(win)) return 77;
    GlDevice dev;
    assert(dev.Init([] {}));
    dev.SetWindowSize(64, 64);
    SurfaceDesc desc{};
    desc.width = desc.height = 64;
    desc.format = SurfaceFormat::Rgba8;
    desc.renderable = true;
    const auto color = dev.CreateSurface(desc);
    desc.renderable = false;
    desc.format = SurfaceFormat::Depth32f;
    const auto depth = dev.CreateSurface(desc);
    desc.width = desc.height = 16;
    desc.format = SurfaceFormat::Rgba8;
    const auto image = dev.CreateSurface(desc);
    assert(image.id && color.id && depth.id);
    for (int level = 0; level <= 4; ++level) {
        int side = 16 >> level;
        std::vector<uint32_t> data(side * side);
        for (int i = 0; i < side * side; ++i)
            data[i] = 0xff000000u | (uint32_t(level) << 20) | (i << 8) | (255 - i);
        if (level) dev.UploadLevel(image, level, side, side, data.data());
        else dev.Upload(image, {0, 0, side, side}, data.data(), side * 4);
    }
    dev.FinishMipChain(image, 4, false);
    const Rect full{0, 0, 64, 64};
    gs::DrawIr ir{};
    ir.prim_type = 3;
    ir.vertex_count = 3;
    ir.raster.frame.fbw = 64;
    ir.raster.scissor = {0, 0, 63, 63};
    ir.raster.test.zte = true;
    ir.raster.test.ztst = 1;
    ir.raster.colclamp = true;
    ir.tex.fst = false;
    ir.tex.tcc = 1;
    DrawParams p{};
    p.color = color;
    p.depth = depth;
    p.render_w = p.render_h = p.target_w = p.target_h = 64;
    RawVertex tri[] = {{0, 0, 123456, 0.1f, 0.1f, 128, 128, 128, 128, 1},
                       {64, 0, 234567, 1, 0, 128, 128, 128, 128, 0.5f},
                       {0, 64, 345678, 0, 1, 128, 128, 128, 128, 1.5f}};
    const float box[] = {0, 0, 64, 64};
    constexpr uint32_t bg = 0x44332211u;
    struct Readback { uint32_t color[4096]; float depth[4096]; };
    auto read = [&](Readback& r) {
        dev.Readback(color, full, r.color, 64 * 4);
        dev.Readback(depth, full, r.depth, 64 * 4);
        assert(glGetError() == GL_NO_ERROR);
        assert(r.color[0] != bg && r.color[4095] == bg);
        assert(r.depth[0] != 0.25f && r.depth[4095] == 0.25f);
    };
    int comparisons = 0;
    for (int mode = 0; mode <= 2; ++mode) {
        gs::TextureSource ts{};
        ir.tex_enabled = ts.enabled = mode != 0;
        if (mode) {
            ts.owner.kind = gs::TextureSource::OwnerKind::Decoded;
            ts.owner.surface = image;
            ts.owner.owned = true;
            ts.transform.uv_pre_w = ts.transform.uv_tex_w = 16;
            ts.transform.uv_pre_h = ts.transform.uv_tex_h = 16;
            ts.sampler.mag_linear = true;
            ts.sampler.mmin = mode == 2 ? 4 : 1;
            ts.transform.mip_levels = ts.owner.levels = mode == 2 ? 4 : 0;
        }
        assert(dev.DrawsRaw(ir, ts, p));
        uint32_t reference_pixel = 0;
        // Both zeros, infinities, signed quiet/signaling NaNs, subnormals,
        // the largest finite magnitudes, and ordinary positive/negative Q.
        for (uint32_t bits : {0u, 0x80000000u, 0x7f800000u, 0xff800000u, 0x7fc01234u,
                              0xffc12345u, 0x7f800001u, 0xff800001u, 1u, 0x80000001u,
                              0x7f7fffffu, 0xff7fffffu, 0x3f800000u, 0x3e800000u, 0xbf000000u}) {
            std::memcpy(&tri[0].q, &bits, 4);
            ir.verts.resize(3);
            for (int i = 0; i < 3; ++i) {
                const auto& v = tri[i];
                auto& rec = ir.verts[i];
                rec.x = v.x; rec.y = v.y; rec.z = v.z;
                rec.s = v.s; rec.t = v.t;
                rec.q = std::isfinite(v.q) && v.q != 0.f ? v.q : 1.f;
                rec.r = v.r; rec.g = v.g; rec.b = v.b; rec.a = v.a;
                rec.draw_kick = 1;
            }
            Readback expected{}, actual{};
            dev.Clear(color, depth, bg, 0.25f, kClearColor | kClearDepth);
            assert(dev.Draw(ir, ts, p).drew);
            read(expected);
            ir.verts.clear();
            dev.Clear(color, depth, bg, 0.25f, kClearColor | kClearDepth);
            assert(dev.DrawRaw(ir, ts, p, tri, 3, box).drew);
            read(actual);
            if (std::memcmp(&expected, &actual, sizeof actual)) {
                std::fprintf(stderr, "Mismatch mode=%d Q=0x%08x\n", mode, unsigned(bits));
                return 1;
            }
            if (!bits) reference_pixel = expected.color[0];
            if (mode && bits == 0x3e800000u) assert(expected.color[0] != reference_pixel);
            ++comparisons;
        }
    }
    dev.Shutdown();
    std::printf("%d matching RGBA and depth images (%zu bytes)\n", comparisons, comparisons * sizeof(Readback));
}
