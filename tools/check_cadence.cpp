// Isolated tests of the same PC frame rate selector and time grid as the game.
#include "desktop_cadence.h"
#include <cassert>
#include <cstdio>
using Pacer = ps2r::ps2e::PresentPacer;
using Rate = Pacer::Rate;

int main() {
    {
        te::gfx::DesktopSwapPhase phase;
        assert(phase.Delay() == 11000000);
        for (int i = 0; i < 180; ++i) {
            const auto before = phase.Delay();
            phase.Observe(4000000);
            assert(phase.Delay() <= before && before - phase.Delay() <= 50000);
        }
        assert(phase.Delay() == 8000000);
        // A single long frame, a stale edge and a timer discontinuity
        // must not undo a stable capture margin.
        phase.Observe(22000000);
        phase.Observe(100000000);
        phase.Observe(-1);
        for (int i = 0; i < 29; ++i) phase.Observe(6000000);
        assert(phase.Delay() == 8000000);
        for (int i = 0; i < 120; ++i) {
            const auto before = phase.Delay();
            phase.Observe(12500000);
            assert(phase.Delay() >= before && phase.Delay() - before <= 100000);
        }
        assert(phase.Delay() == 11000000);
    }
    {
        te::gfx::DesktopSwapPhase phase(true);
        assert(phase.Delay() == 13800000);
        for (int i = 0; i < 120; ++i) phase.Observe(8500000);
        assert(phase.Delay() == 11800000);
        for (int i = 0; i < 120; ++i) phase.Observe(14100000);
        assert(phase.Delay() == 13800000);
    }
    // After a load the first render lacks an edge. The next deadline
    // should be about one field after that swap, with the normal phase
    // recovered in a handful of frames, even for very small CPU sets.
    for (bool limited : {false, true}) {
        constexpr int64_t period = 1000000000LL / 60;
        constexpr int64_t t0 = 357192868941500LL;
        te::gfx::DesktopSwapPhase phase(limited);
        const int64_t normal = phase.Delay();
        assert(phase.Offset(t0, period) == normal);
        for (int64_t age : {500000, 1500000, 4300000, 8800000, 15500000}) {
            phase.StartAt(t0 + age);
            int64_t last = t0 + age;
            for (int i = 1; i <= 12; ++i) {
                const auto edge = t0 + period * i;
                const auto offset = phase.Offset(edge, period);
                assert(offset > 0 && offset <= normal);
                assert(edge + offset - last < 20000000);
                if (i == 12) assert(offset == normal);
                last = edge + offset;
            }
        }
        phase.StartAt(t0);
        assert(phase.Offset(t0 + period * 4, period) == normal);
        phase.StartAt(t0 + 4000000);
        assert(phase.Offset(t0 + period, period) == 4000000);
        assert(phase.Offset(t0 + period * 5, period) == normal);
        phase.StartAt(t0);
        phase.StartAt(); // mode change / movie
        assert(phase.Offset(t0 + period, period) == normal);
    }
    std::puts("OK: first swap, field phase recovery, timer gaps and mode changes");
    for (unsigned i = 0; i < 9; ++i) {
        const auto r = static_cast<Rate>(i);
        Rate result{};
        assert(Pacer::Parse(Pacer::Name(r), &result) && result == r);
        te::gfx::DesktopCadence fixed;
        if (r != Rate::Auto) assert(fixed.Resolve(r, 60, false, 2) == r);
    }
    for (int hz : {24, 48, 50, 59, 60, 72, 75, 90, 100, 119, 120, 143, 144, 165, 170, 179, 180, 200, 240, 360, 480, 500, 1000}) {
        te::gfx::DesktopCadence c;
        for (unsigned game : {50u, 60u}) {
            const auto mode = c.Resolve(Rate::Auto, hz, true, 8, game);
            assert(c.TargetHz() == unsigned(hz));
            if (hz == int(game)) assert(mode == Rate::Rate60);
            else {
                Pacer clock;
                clock.SetRate(mode, c.TargetHz(), game);
                assert(clock.TargetHz() == unsigned(hz) && Pacer::PacedBySlots(mode));
                assert(clock.SlotsPerGameTick() == (hz % game ? 0 : hz / game));
                clock.OnTickEdge(0);
                for (int64_t i = 0; i < 60*hz; ++i) {
                    const int64_t target = i*1000000000LL/hz;
                    auto slot = clock.NextSlotNs(target);
                    assert(slot == target);
                    clock.SlotServed(slot, target);
                }
                assert(clock.Count().slots == 60u*unsigned(hz) && !clock.Count().late);
            }
            c.Resolve(Rate::Auto, hz, true, 4, game);
            assert(c.TargetHz() == unsigned(std::min(120, hz)));
            c.Resolve(Rate::Auto, hz, true, 2, game);
            assert(c.TargetHz() == std::min(game, unsigned(hz)));
            c.Resolve(Rate::Auto, hz, false, 8, game);
            assert(c.TargetHz() == std::min(game, unsigned(hz)));
        }
    }
    for (int hz : {-1, 0, 1, 23, 1001}) {
        te::gfx::DesktopCadence c;
        assert(c.Resolve(Rate::Auto, hz, true, 8) == Rate::Rate60 && c.TargetHz() == 60);
    }
    {
        te::gfx::DesktopPhase phase;
        for (int i=0; i<100; ++i) phase.Update(4700000,16666666,5555555,true);
        assert(phase.Delay() == 0);
        for (int i=0; i<100; ++i) phase.Update(4700000,16666666,4166666,true);
        assert(phase.Delay() == 733334);
        for (int i=0; i<100; ++i) phase.Update(4700000,16666666,6060606,false);
        assert(phase.Delay() == 4900000);
        phase.Update(100000000,16666666,4166666,true);
        assert(phase.Delay() == 5000000);
        for (int i=0; i<100; ++i) phase.Update(100000000,16666666,4166666,true);
        assert(phase.Delay() == 8333333);
    }
    {
        te::gfx::DesktopCadence changed;
        assert(changed.Resolve(Rate::Auto, 165, true, 16) == Rate::Auto && changed.TargetHz() == 165);
        assert(changed.Resolve(Rate::Auto, 75, true, 16) == Rate::Auto && changed.TargetHz() == 75);
        assert(changed.Resolve(Rate::Auto, 240, true, 16) == Rate::Rate240);
        assert(changed.Resolve(Rate::Rate144, 165, true, 16) == Rate::Rate144);
        for (int64_t i = 1; i <= 2000; ++i) changed.Presented(i*20000000,17000000);
        assert(changed.TargetHz() == 144);
        assert(changed.Resolve(Rate::Auto, 180, true, 16) == Rate::Rate180);
        // Alternating short and long swaps still deliver every frame.
        for (int64_t i = 1; i <= 2000; ++i)
            changed.Presented(i*1000000000LL/180 + (i%2)*1900000,3100000);
        assert(changed.TargetHz() == 180);
        // GPU/driver congestion stalls swap despite low CPU draw time.
        for (int64_t i = 1; i <= 400; ++i)
            changed.Presented(2000LL*1000000000LL/180+i*6400000,3000000);
        assert(changed.TargetHz() == 120);
    }
    for (unsigned game : {50u, 60u}) {
        te::gfx::DesktopCadence heavy;
        int64_t now = 1000000000;
        auto target = [&] { return heavy.Resolve(Rate::Auto, 180, true, 8, game); };
        assert(target() == Rate::Rate180);
        heavy.Presented(now, 0);
        // 26.9 fps at a 180 Hz target, including driver wait outside draw time.
        for (int i = 0; i < 10; ++i) heavy.Presented(now += 37174721, 3000000);
        assert(target() == Rate::Rate180);
        heavy.Presented(now += 37174721, 3000000);
        assert(target() == Rate::Rate60 && heavy.TargetHz() == game);
        for (unsigned i = 0; i < 6 * game - 1; ++i) heavy.Presented(now += 1000000000 / game, 2500000);
        assert(target() == Rate::Rate60);
        heavy.Presented(now += 1000000000 / game, 2500000);
        assert(target() == Rate::Rate90);
    }
    {
        te::gfx::DesktopCadence partial;
        int64_t now = 1000000000;
        partial.Resolve(Rate::Auto, 240, true, 8);
        partial.Presented(now, 0);
        for (int i = 0; i < 49; ++i) partial.Presented(now += 8400000, 8000000);
        assert(partial.TargetHz() == 120); // 119 fps can sustain the 120 rung
        // Interrupt a short burst. Events before a pause must not combine
        // with ones afterwards to make up a sustained overload.
        for (int i = 0; i < 7; ++i) partial.Presented(now += 34000000, 1000000);
        partial.Presented(now += 2000000000, 0);
        for (int i = 0; i < 7; ++i) partial.Presented(now += 34000000, 1000000);
        assert(partial.TargetHz() == 120);
        partial.Resolve(Rate::Auto, 165, true, 8);
        for (int i = 0; i < 8; ++i) partial.Presented(now += 34000000, 1000000);
        assert(partial.TargetHz() == 165);
    }
    {
        te::gfx::DesktopCadence stalled;
        int64_t now = 1000000000;
        stalled.Resolve(Rate::Auto, 180, true, 8);
        stalled.Presented(now, 0);
        for (int i = 0; i < 4; ++i) stalled.Presented(now += 100000000, 0);
        assert(stalled.TargetHz() == 180); // too few samples
        for (int i = 0; i < 4; ++i) stalled.Presented(now += 100000000, 0);
        assert(stalled.TargetHz() == 60);
        stalled.Resolve(Rate::Auto, 48, true, 8);
        for (int i = 0; i < 200; ++i) stalled.Presented(now += 40000000, 0);
        assert(stalled.TargetHz() == 48); // keep a real sub-native monitor cap
    }
    te::gfx::DesktopCadence c;
    int64_t wall = 2000000000LL;
    auto get = [&]{return c.Resolve(Rate::Auto, 180, true, 16);};
    auto feed = [&](unsigned n, int64_t work) {
        for (unsigned j = 0; j < n; ++j) {
            wall += 1000000000 / Pacer::Hz(get());
            c.Presented(wall, work);
        }
    };
    assert(get() == Rate::Rate180);
    feed(1,0);
    feed(180,5800000); // one slow second cannot change the setting
    assert(get() == Rate::Rate180);
    feed(180,2000000);
    assert(get() == Rate::Rate180);
    feed(360,5800000);
    assert(get() == Rate::Rate120);
    feed(240,8500000);
    assert(get() == Rate::Rate90);
    feed(180,11400000);
    assert(get() == Rate::Rate60);
    feed(60*5,2000000);
    assert(get() == Rate::Rate60);
    feed(60,2000000);
    assert(get() == Rate::Rate90);
    feed(90*6,2000000);
    assert(get() == Rate::Rate120);
    feed(120*6,2000000);
    assert(get() == Rate::Rate180);
    for (auto rate : {Rate::Rate90, Rate::Rate120, Rate::Rate144, Rate::Rate180, Rate::Rate240}) {
        Pacer p;
        p.SetRate(rate);
        int64_t last = 0;
        for (int64_t k = 0; k < Pacer::Hz(rate)*60; ++k) {
            int64_t now = 7000000000000LL + k*1000000000LL/Pacer::Hz(rate);
            if (k % Pacer::Hz(rate) == 0) p.OnTickEdge(now);
            int64_t planned = p.NextSlotNs(now);
            assert(!k || planned > last);
            assert(now - planned < 20000 && planned <= now+1);
            p.SlotServed(planned,now);
            last = planned;
        }
        assert(p.NextSlotNs(last+500000000)==last+500000000);
    }
    std::puts("OK: manual and auto rates, 24-1000 Hz, PAL and NTSC, 2/4/8+ threads, monitor changes, load, recovery, phase, 60 s grids");
}
