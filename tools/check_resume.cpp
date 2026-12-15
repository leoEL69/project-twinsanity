// Windows regression test for the real FieldPacer, including repeated in-place restores.
#include "engine/ee/timing/boundary_protocol.h"
#include "engine/ee/timing/field_pacer.h"
#include "engine/ee/timing/tick_source.h"
#include "engine/ee/timing/tick_sync.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <vector>

static int64_t NowNs() {
    return std::chrono::duration_cast<std::chrono::nanoseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}

static bool CheckResume(unsigned hz) {
    TickSource source;
    source.SetPolicy(TickSource::Policy::Play);
    TickSync ticks;
    uint64_t fired = 0;
    ticks.SetBody([&](TickSync::Cause) { return ++fired; });
    BoundaryProtocol protocol(source, ticks);
    std::mutex gate;
    std::atomic<int64_t> thread_start{0};
    FieldPacer pacer(ticks, protocol, hz, [&] {
        std::lock_guard<std::mutex> lock(gate);
        thread_start.store(NowNs());
    });
    const int64_t period = pacer.PeriodNs();
    std::vector<int64_t> immediate;
    constexpr unsigned rounds = 16;
    for (unsigned round = 0; round < rounds; ++round) {
        const auto fail = [&](const char* what) {
            std::fprintf(stderr, "FAIL %u Hz round %u %s\n", hz, round, what);
            return false;
        };
        const uint64_t before = pacer.Ticks();
        const bool resume = round % 4 != 0;
        ticks.NotePending(TickSync::Cause::Demand);  // old work discarded by Clock::Restore
        if (!ticks.RestorePending(0)) return fail("restoring pending ticks");
        thread_start.store(0);
        {
            // Hold the producer before its first edge. Seeing the previous
            // train here would date the restored picture before the load.
            std::lock_guard<std::mutex> lock(gate);
            if (resume) pacer.Start(true);
            else pacer.Start();
            int64_t stale = 0;
            if (!pacer.Running() || ticks.Pending() || pacer.EdgeOfTickNs(before + 1, &stale))
                return fail("stale edge during restart");
        }
        int64_t first = 0;
        for (unsigned n = 1; n <= 2; ++n) {
            protocol.ParkForPacerTick();
            if (!ticks.Pending()) return fail("no pending tick at wake");
            int64_t edge = 0;
            if (!pacer.EdgeOfTickNs(before + n, &edge) || pacer.Ticks() < before + n)
                return fail("woke before the edge was published");
            if (ticks.FirePendingOne() != 1 || fired != round * 2 + n)
                return fail("wrong number of fields");
            if (n == 1) {
                first = edge;
                const int64_t started = thread_start.load();
                const int64_t elapsed = edge - started;
                if (!started || elapsed < 0 || (!resume && elapsed < period - 200))
                    return fail("incorrect first edge");
                if (resume) immediate.push_back(elapsed);
            } else if (edge - first < period - 200 || edge - first > period + 200) {
                return fail("second edge was not one field later");
            }
        }
        pacer.Stop();
        if (pacer.Running() || pacer.Ticks() < before + 2) return fail("stop or lifetime tick count");
    }
    // Use the median to tolerate a preempted worker on busy hosts.
    std::sort(immediate.begin(), immediate.end());
    const int64_t median = immediate[immediate.size() / 2];
    std::printf("%u Hz, %u starts (%zu immediate), %llu fields, median thread start to first resume edge %lld ns\n",
                hz, rounds, immediate.size(), static_cast<unsigned long long>(fired), static_cast<long long>(median));
    if (median >= period / 2 || ticks.ConcurrentBodies()) {
        std::fprintf(stderr, "FAIL %u Hz delayed restart or concurrent tick bodies\n", hz);
        return false;
    }
    return true;
}

int main() {
    if (!CheckResume(60) || !CheckResume(50)) return 1;
    std::puts("OK");
}
