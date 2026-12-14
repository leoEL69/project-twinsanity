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
    for (int hz : {60, 90, 120, 144, 180, 240}) {
        te::gfx::DesktopCadence c;
        assert(Pacer::Hz(c.Resolve(Rate::Auto, hz, true, 8)) == unsigned(hz == 240 ? 120 : hz));
        assert(Pacer::Hz(c.Resolve(Rate::Auto, hz, true, 4)) == unsigned(std::min(120, hz)));
        assert(Pacer::Hz(c.Resolve(Rate::Auto, hz, true, 2)) == 60);
        assert(Pacer::Hz(c.Resolve(Rate::Auto, hz, false, 8)) == 60);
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
    feed(180,11000000);
    assert(get() == Rate::Rate60);
    feed(60*14,2000000);
    assert(get() == Rate::Rate60);
    feed(60,2000000);
    assert(get() == Rate::Rate90);
    feed(90*15,2000000);
    assert(get() == Rate::Rate120);
    feed(120*15,2000000);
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
    std::puts("OK: manual and auto rates, 60-240 Hz, 2/4/8+ threads, overload, recovery, 60 s grids");
}
