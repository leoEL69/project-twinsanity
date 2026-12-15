// Real GL regression test for TE_GFX_PC_MASK_CACHE. See test_gl_masks.py.
#include "engine/platform/host/platform.h"
#include PS2R_GL_HEADER
#include "engine/gs/hle/ir/draw_ir.h"
#include "engine/gs/hle/texsrc/texture_source.h"
#include "engine/platform/sdl/gl_context.h"
#include "engine/platform/sdl/window.h"
#include "engine/render/backends/gl/gl_device.h"

#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <vector>

using namespace ps2r;
using namespace ps2r::render;

int main(int argc, char** argv) {
    assert(argc == 2);
    std::ofstream file(argv[1], std::ios::binary);
    platform::Window win;
    platform::GlContext ctx;
    if (!win.Create(true, 64, 64, "test_gl_masks") || !ctx.Create(win)) return 77;
    GlDevice dev;
    assert(dev.Init([] {}));
    dev.SetWindowSize(64, 64);
    SurfaceDesc desc{};
    desc.width = desc.height = 64;
    desc.format = SurfaceFormat::Rgba8;
    desc.renderable = true;
    const auto color = dev.CreateSurface(desc), copy = dev.CreateSurface(desc);
    desc.renderable = false;
    desc.format = SurfaceFormat::Depth32f;
    const auto depth = dev.CreateSurface(desc);
    desc.format = SurfaceFormat::DepthStencil24_8;
    const auto stencil = dev.CreateSurface(desc);
    assert(color.id && depth.id && copy.id && stencil.id);
    const Rect full{0, 0, 64, 64}, corner{0, 0, 16, 16};
    std::vector<uint32_t> pixels(64 * 64);
    std::vector<float> z(64 * 64);
    std::vector<uint8_t> mask(64 * 64);
    auto save = [&](const auto& data) {
        assert(glGetError() == GL_NO_ERROR);
        file.write(reinterpret_cast<const char*>(data.data()), data.size() * sizeof(data[0]));
        assert(file.good());
    };
    auto read = [&] {
        dev.Readback(color, full, pixels.data(), 64 * 4);
        dev.Readback(depth, full, z.data(), 64 * 4);
        save(pixels);
        save(z);
    };
    gs::DrawIr ir{};
    ir.prim_type = 3;
    ir.vertex_count = 3;
    ir.raster.frame.fbw = 64;
    ir.raster.scissor = {0, 0, 63, 63};
    ir.raster.test.zte = true;
    ir.raster.test.ztst = 1;
    ir.raster.colclamp = true;
    ir.tex.fst = false;
    gs::TextureSource texture{};
    DrawParams p{};
    p.color = color;
    p.depth = depth;
    p.render_w = p.render_h = p.target_w = p.target_h = 64;
    const RawVertex tri[] = {{0, 0, 1000, 0, 0, 255, 0, 0, 128, 1},
                             {64, 0, 1000, 0, 0, 255, 0, 0, 128, 1},
                             {0, 64, 1000, 0, 0, 255, 0, 0, 128, 1}};
    const float box[] = {0, 0, 64, 64};
    auto raw = [&](uint32_t protect, bool no_depth) {
        ir.raster.frame.fbmsk = protect;
        ir.raster.zbuf.zmsk = no_depth;
        assert(dev.DrawRaw(ir, texture, p, tri, 3, box).drew);
    };
    constexpr uint32_t bg = 0x44332211u;
    dev.Clear(color, depth, bg, 0.25f, kClearColor | kClearDepth);
    assert(dev.DrawsRaw(ir, texture, p));

    // Count actual calls to the driver's write-mask functions after a warmup.
    static const auto depth_call = glDepthMask;
    static const auto color_call = glColorMask;
    static unsigned depths = 0, colors = 0;
    raw(0, false);
    glDepthMask = [](GLboolean d) { ++depths; depth_call(d); };
    glColorMask = [](GLboolean r, GLboolean g, GLboolean b, GLboolean a) { ++colors; color_call(r, g, b, a); };
    constexpr unsigned n = 512;
    for (unsigned i = 0; i < n; ++i) raw(0xff000000u, true);
    raw(0, false);
    glColorMask = color_call;
    glDepthMask = depth_call;
    const bool reset = std::getenv("TE_GFX_PC_MASK_CACHE") != nullptr;
    std::printf("%s: %u masked draws, glColorMask %u, glDepthMask %u\n", reset ? "reset" : "cached", n, colors, depths);
    assert(depths == (reset ? 2 * n : 2) && colors == depths);

    // Every combination of writable color channels and depth, entered
    // from a fully masked draw. No clear between the two draws.
    for (unsigned bits = 0; bits < 32; ++bits) {
        uint32_t protect = 0;
        for (unsigned j = 0; j < 4; ++j)
            if (bits & (1u << j)) protect |= 255u << (8 * j);
        dev.Clear(color, depth, bg, 0.25f, kClearColor | kClearDepth);
        raw(~0u, true);
        raw(protect, bits & 16);
        read();
        assert(pixels[0] == ((0xff0000ffu & ~protect) | (bg & protect)));
        assert((z[0] == 0.25f) == bool(bits & 16));
        assert(pixels.back() == bg && z.back() == 0.25f);
    }
    // End on fully disabled masks, then copy every texel, including alpha.
    dev.CopyRect(color, full, copy, full, 0);
    dev.Readback(copy, full, pixels.data(), 64 * 4);
    save(pixels);
    assert(pixels[0] == bg);
    p.do_frame_clear = true;
    p.clear_color = true;
    raw(~0u, true);
    p.do_frame_clear = false;
    read();
    assert(pixels[0] == 0 && z[0] == 0.0f);

    // Switch passes to a stencil-only target, then composite into color.
    dev.ClearStencil(stencil, 5);
    dev.ClearStencilIn(stencil, 7, &corner, 1);
    assert(dev.ReadbackStencil(stencil, full, mask.data()));
    save(mask);
    assert(mask[0] == 7 && mask.back() == 5);
    StencilState test{};
    test.enabled = true;
    test.func = StencilState::kEqual;
    test.ref = 7;
    dev.DrawConstQuad(color, stencil, full, bg, true, test);
    read();
    assert(pixels[0] == bg && pixels.back() == 0);

    // A HUD-style draw after an invisible volume, then scanout after
    // another fully masked draw. Check both the source and the resolved image.
    raw(~0u, true);
    ir.raster.test.zte = false;
    raw(0, true);
    read();
    assert(pixels[0] == 0xff0000ffu && z[0] == 0.0f);
    raw(~0u, true);
    dev.ArmPresentCapture(true);
    ScanoutDesc frame{};
    frame.source = color;
    frame.src = frame.dst = full;
    frame.to_window = false;
    dev.Present(frame);
    std::vector<uint8_t> rgba;
    int w = 0, h = 0;
    assert(dev.ReadPresented(&rgba, &w, &h) && w == 64 && h == 64);
    save(rgba);
    assert(rgba[4 * (56 * 64 + 8)] == 255);
    dev.Shutdown();
}
