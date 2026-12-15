// Synthetic test of the production queue, submission and GL hand-over code.
#include "engine/platform/ps2e/ppm_writer.h"
#include <algorithm>
#include <cassert>
#include <fstream>
#include <iterator>
#include <memory>

using namespace ps2r;
using Writer = ps2e::PpmWriter;
struct Device {
    std::thread::id owner = std::this_thread::get_id();
    uint8_t value = 0;
    bool ReadPresented(std::vector<uint8_t>* rgba, int* w, int* h) {
        assert(owner == std::this_thread::get_id());
        *w = 1;
        *h = 2;
        *rgba = {value,1,2,255,3,4,5,255};
        return value != 255;
    }
};
struct ps2e_draw {
    bool render_thread = false;
    std::unique_ptr<Writer> render_ppm;
    Device storage;
    Device* device = &storage;
    struct Window { int Handle() { return 0; } } window;
    struct Context {
        bool IsCreated() { return true; }
        bool MakeCurrent(Window&) { return true; }
    } context;
};
int SDL_GL_MakeCurrent(int, void*) { return 0; }
#include "capture.inc"

static const auto producer = std::this_thread::get_id();
static std::mutex gate;
static std::condition_variable ready;
static bool release;
static unsigned seen;
static int Stall(const char* path, const std::vector<uint8_t>& data, int w, int h, bool flip) {
    std::unique_lock<std::mutex> lock(gate);
    ready.wait(lock, [] { return release; });
    assert(std::this_thread::get_id() != producer);
    assert(flip && w == 1 && h == 1 && data.size() == 4);
    assert(data.front() == seen && path == std::to_string(seen));
    ++seen;
    return seen != 2; // Fail once, continue in order.
}
static void TestLimit(size_t slots, size_t bytes) {
    seen = 0;
    release = false;
    {
        Writer writer(Stall);
        auto push = [&](unsigned i) {
            std::vector<uint8_t> rgba(4, uint8_t(i));
            rgba.reserve(bytes);
            assert(writer.Submit(std::to_string(i).c_str(), rgba, 1, 1));
        };
        for (unsigned i = 0; i < slots; ++i) push(i);
        std::thread unblock([&] {
            const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(3);
            while (!writer.Snapshot().waits) {
                assert(std::chrono::steady_clock::now() < end);
                std::this_thread::yield();
            }
            auto s = writer.Snapshot();
            assert(!s.written && s.peak == slots && s.peak_bytes == slots * bytes);
            std::lock_guard<std::mutex> lock(gate);
            release = true;
            ready.notify_one();
        });
        push(unsigned(slots));
        unblock.join();
        const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(3);
        while (writer.Snapshot().written < slots) {
            assert(std::chrono::steady_clock::now() < end);
            std::this_thread::yield();
        }
        auto s = writer.Snapshot();
        assert(s.failures == 1 && s.waits == 1 && s.peak == slots && s.peak_bytes <= Writer::kBytes);
    }
    assert(seen == slots + 1);
}
static int VerifySize(const char*, const std::vector<uint8_t>& data, int, int, bool) {
    assert((data.capacity() > Writer::kBytes) == (std::this_thread::get_id() == producer));
    assert(data[0] == seen++);
    return 1;
}
static void TestOversize() {
    seen = 0;
    Writer writer(VerifySize);
    std::vector<uint8_t> small(4), huge(4, 1);
    huge.reserve(Writer::kBytes + 1);
    assert(writer.Submit("small", small, 1, 1));
    assert(writer.Submit("huge", huge, 1, 1));
    assert(writer.Snapshot().written == 2 && writer.Snapshot().peak_bytes == 4);
}
static std::string Name(int i) {
    return "frames/frame_" + std::to_string(100000 + i) + ".ppm";
}
static void Check(int n) {
    for (int i = 0; i < n; ++i) {
        std::ifstream file(Name(i), std::ios::binary);
        std::string expected = "P6\n1 2\n255\n";
        expected.append({3,4,5,char(i),1,2});
        assert(std::string(std::istreambuf_iterator<char>(file), {}) == expected);
    }
}
static void Draw(ps2e_draw& d, int n) {
    d.device->owner = std::this_thread::get_id();
    d.device->value = 255;
    assert(!ps2e_draw_write_ppm(&d, "frames/frame_999999.ppm"));
    for (int i = 0; i < n; ++i) {
        d.device->value = uint8_t(i);
        assert(ps2e_draw_write_ppm(&d, Name(i).c_str()));
    }
}
// The runner's global render thread is signalled and joined by its destructor.
// Keep the last frames pending until then, after the static main writer exits.
struct ExitRenderer {
    ps2e_draw draw;
    std::thread thread;
    bool stop = false;
    ~ExitRenderer() {
        if (!thread.joinable()) return;
        {
            std::lock_guard<std::mutex> lock(gate);
            stop = true;
        }
        ready.notify_one();
        thread.join();
    }
} exit_renderer;
int main(int argc, char** argv) {
    if (argc > 1 && !std::strcmp(argv[1], "verify")) {
        Check(96); // Previous process returned from main with the queue live.
        return 0;
    }
    _putenv_s("TE_GFX_DUMP_TRACE", "1");
    _putenv_s("TE_GFX_DUMP_EVERY", "1");
    _putenv_s("TE_GFX_DUMP_SYNC", "");
    _putenv_s("TE_GFX_DUMP_DIR", "");
    assert(!ps2e::AsyncPpmPath(Name(0).c_str()));
    _putenv_s("TE_GFX_DUMP_DIR", "frames");
    assert(!ps2e::AsyncPpmPath("other/frame_000000.ppm"));
    assert(!ps2e::AsyncPpmPath("frames/frame_000000_i500.ppm"));
    assert(ps2e::AsyncPpmPath(Name(0).c_str()));
    if (argc > 1) {
        assert(ps2e_draw_bind_thread(&exit_renderer.draw, 0));
        exit_renderer.thread = std::thread([] {
            std::unique_lock<std::mutex> lock(gate);
            ready.wait(lock, [] { return exit_renderer.stop; });
            lock.unlock();
            auto& d = exit_renderer.draw;
            assert(ps2e_draw_bind_thread(&d, 1));
            Draw(d, 96);
            assert(ps2e_draw_bind_thread(&d, 0));
        });
        return 0;
    }
    _putenv_s("TE_GFX_DUMP_EVERY", "2");
    assert(!ps2e::AsyncPpmPath(Name(0).c_str()));
    _putenv_s("TE_GFX_DUMP_EVERY", "1");
    TestLimit(16, 4);
    TestLimit(2, Writer::kBytes/2);
    TestOversize();
    ps2e_draw d;
    _putenv_s("TE_GFX_DUMP_SYNC", "1");
    Draw(d, 1);
    assert(!MainPpmWriter());
    Check(1);
    _putenv_s("TE_GFX_DUMP_SYNC", "");
    assert(ps2e_draw_bind_thread(&d, 0));
    std::thread renderer([&] {
        assert(ps2e_draw_bind_thread(&d, 1));
        Draw(d, 48);
        assert(d.render_ppm);
        assert(ps2e_draw_bind_thread(&d, 0));
        assert(!d.render_ppm);
    });
    renderer.join();
    Check(48);
    Draw(d, 96);
    assert(MainPpmWriter());
    return 0;
}
