// Exercise the real Win32 priority class of this short-lived test process only.
#include "engine/platform/ps2e/play_priority.h"
#include "engine/platform/host/platform.h"
#include <initializer_list>

namespace {
using ps2r::ps2e::PlayPriority;
const HANDLE self = GetCurrentProcess();

void Expect(DWORD expected, const char* scenario) {
    const DWORD actual = GetPriorityClass(self);
    if (actual != expected) {
        std::fprintf(stderr, "%s: expected 0x%lx, got 0x%lx\n", scenario, expected, actual);
        throw "Wrong process priority";
    }
}

void SetClass(DWORD value) {
    if (!SetPriorityClass(self, value)) throw "SetPriorityClass failed";
    Expect(value, "test setup");
}

void CheckFocus(unsigned cpus, DWORD focused) {
    SetClass(NORMAL_PRIORITY_CLASS);
    {
        PlayPriority policy;
        policy.Enable(cpus);
        policy.Focus(false);
        Expect(NORMAL_PRIORITY_CLASS, "initially unfocused");
        policy.Focus(true);
        policy.Focus(true);
        Expect(focused, "focus gained twice");
        policy.Focus(false);
        policy.Focus(false);
        Expect(NORMAL_PRIORITY_CLASS, "focus lost twice");
        policy.Focus(true);
        Expect(focused, "focus regained");
    }
    Expect(NORMAL_PRIORITY_CLASS, "destroyed while focused");
}

void CheckExternalPriority() {
    for (DWORD initial : {BELOW_NORMAL_PRIORITY_CLASS, ABOVE_NORMAL_PRIORITY_CLASS}) {
        SetClass(initial);
        {
            PlayPriority policy;
            policy.Enable(2);
            policy.Focus(true);
            Expect(initial, "launcher priority on focus");
            policy.Focus(false);
        }
        Expect(initial, "launcher priority on exit");
    }
    SetClass(NORMAL_PRIORITY_CLASS);
    {
        PlayPriority policy;
        policy.Enable(2);
        SetClass(BELOW_NORMAL_PRIORITY_CLASS);
        policy.Focus(true);
        Expect(BELOW_NORMAL_PRIORITY_CLASS, "external change before focus");
        SetClass(NORMAL_PRIORITY_CLASS);
        policy.Focus(true);
        Expect(NORMAL_PRIORITY_CLASS, "policy stays disabled after external change");
    }
    for (bool blur : {false, true}) {
        SetClass(NORMAL_PRIORITY_CLASS);
        {
            PlayPriority policy;
            policy.Enable(2);
            policy.Focus(true);
            Expect(ABOVE_NORMAL_PRIORITY_CLASS, "focused before external change");
            SetClass(BELOW_NORMAL_PRIORITY_CLASS);
            if (blur) policy.Focus(false);
        }
        Expect(BELOW_NORMAL_PRIORITY_CLASS, "external change preserved on blur or exit");
    }
}
}

int main() {
    const DWORD original = GetPriorityClass(self);
    DWORD_PTR allowed = 0, system = 0;
    if (!original || !GetProcessAffinityMask(self, &allowed, &system) || !allowed) return 1;
    int result = 0;
    try {
        CheckFocus(0, NORMAL_PRIORITY_CLASS); // unknown CPU count
        for (unsigned count : {2u, 4u, 8u}) {
            // Pick only processors originally available to this process. On a
            // smaller PC still cover the decision for the unavailable count.
            DWORD_PTR mask = 0, remaining = allowed;
            unsigned selected = 0;
            while (selected < count && remaining) {
                mask |= remaining & (0 - remaining);
                remaining &= remaining - 1;
                ++selected;
            }
            if (!SetProcessAffinityMask(self, mask)) throw "SetProcessAffinityMask failed";
            const unsigned available = ps2r::host::ProcessCpus();
            if (available != selected) throw "Wrong CPU count for test mask";
            CheckFocus(count, count == 8 ? NORMAL_PRIORITY_CLASS : ABOVE_NORMAL_PRIORITY_CLASS);
            if (count == 2) CheckExternalPriority();
            std::printf("OK: %u CPUs (%u available), focus and destruction\n", count, available);
        }
    } catch (const char* error) {
        std::fprintf(stderr, "%s\n", error);
        result = 1;
    }
    const bool affinity_restored = SetProcessAffinityMask(self, allowed) != 0;
    DWORD_PTR restored = 0;
    if (!SetPriorityClass(self, original) || GetPriorityClass(self) != original ||
        !affinity_restored || !GetProcessAffinityMask(self, &restored, &system) || restored != allowed) {
        std::fprintf(stderr, "Failed to restore test process settings\n");
        return 1;
    }
    if (!result) std::puts("OK: launcher priority, external changes and restoration");
    return result;
}
