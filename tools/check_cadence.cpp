// Isolated tests of the same PC frame rate selector and time grid as the game.
#include "desktop_cadence.h"
#include <cassert>
#include <cstdio>
using Pacer = ps2r::ps2e::PresentPacer;
using Rate = Pacer::Rate;

int main() {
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
