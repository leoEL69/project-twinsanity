// Exercise the port's actual SDL backend and InputSystem on raw virtual devices.
// Build and record evidence with test_controllers.py.
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <string>
#include "engine/platform/sdl/input/gamepad_backend.h"
#include "engine/platform/sdl/input/input_system.h"

using namespace ps2r::platform::sdl;

namespace {
struct Layout {
    int buttons, axes, hats;
    int face[4]; // Cross, Circle, Square, Triangle
    int back, start, l1, r1, l3, r3;
    int sticks[4]; // LX, LY, RX, RY
    int triggers[2]; // axis numbers, or button numbers for digital
    bool analog;
};
constexpr Layout xbox{11,6,1, {0,1,2,3}, 6,7,4,5,8,9, {0,1,3,4}, {2,5}, true};
constexpr Layout sony{15,6,1, {1,2,0,3}, 8,9,4,5,10,11, {0,1,2,5}, {3,4}, true};
constexpr Layout pro{14,4,1, {1,0,3,2}, 8,9,4,5,10,11, {0,1,2,3}, {6,7}, false};
constexpr Layout usb{12,4,1, {1,2,0,3}, 8,9,4,5,10,11, {0,1,2,3}, {6,7}, false};
constexpr Layout legacy{15,6,0, {0,1,2,3}, 4,6,9,10,7,8, {0,1,2,3}, {4,5}, true};
constexpr Layout remap{12,4,1, {2,1,0,3}, 8,9,4,5,10,11, {0,1,2,3}, {6,7}, false};

struct Device { const char* name; const char* guid; Layout layout; };
// Raw control numbers above are independent of the mappings returned by
// the DLL. The same XInput path serves the three Microsoft device IDs.
constexpr Device profiles[] = {
    {"Xbox360", "030000005e0400008e02000000007801", xbox},
    {"XboxOne", "030000005e040000ea02000000007801", xbox},
    {"XboxSeries", "030000005e040000120b000000007801", xbox},
    {"DualShock4", "030000004c050000cc09000000000000", sony},
    {"DualSense", "030000004c050000e60c000000000000", sony},
    {"SwitchPro", "030000007e0500000920000000000000", pro},
    {"DualAction", "030000006d04000016c2000000000000", usb},
    {"USB-POV", nullptr, usb},
    {"USB-buttons", nullptr, legacy},
    {"USB-override", nullptr, remap},
};

void need(bool ok, const std::string& what) {
    if (!ok) throw std::runtime_error(what + " (" + SDL_GetError() + ")");
}

void pump(InputSystem& input) {
    SDL_Event e;
    while (SDL_PollEvent(&e)) input.HandleEvent(e);
}

std::string virtualGuid(int index) {
    char text[33]{};
    SDL_JoystickGetGUIDString(SDL_JoystickGetDeviceGUID(index), text, sizeof text);
    return text;
}

int attach(const Device& d, int product) {
    SDL_VirtualJoystickDesc desc{};
    desc.version = SDL_VIRTUAL_JOYSTICK_DESC_VERSION;
    desc.type = SDL_JOYSTICK_TYPE_UNKNOWN; // exercise the joystick mapping path
    desc.vendor_id = 0xf000;
    desc.product_id = product;
    desc.name = d.name;
    desc.naxes = d.layout.axes;
    desc.nbuttons = d.layout.buttons;
    desc.nhats = d.layout.hats;
    const int i = SDL_JoystickAttachVirtualEx(&desc);
    need(i >= 0 && SDL_JoystickIsVirtual(i), "virtual attach");
    return i;
}

void disconnect(SDL_Joystick* stick) {
    // Other controllers can change indices while testing. Only detach our own.
    const auto id = SDL_JoystickInstanceID(stick);
    for (int i = 0; i < SDL_NumJoysticks(); ++i) {
        if (SDL_JoystickGetDeviceInstanceID(i) != id) continue;
        need(SDL_JoystickIsVirtual(i), "expected virtual device");
        SDL_JoystickClose(stick);
        need(SDL_JoystickDetachVirtual(i) == 0, "virtual detach");
        return;
    }
    throw std::runtime_error("test device missing");
}

void exercise(const Device& d, int product) {
    const Layout& l = d.layout;
    const bool custom = std::string(d.name) == "USB-override";
    const bool fallback = !custom && !d.guid;
    const int index = attach(d, product);
    const auto guid = virtualGuid(index);
    need(!SDL_IsGameController(index), "pre-existing virtual mapping");
    InputSettings settings;
    settings.kbm_enabled = false;
    if (d.guid) {
        // Copy the complete native SDL profile, changing only the target GUID.
        char* raw = SDL_GameControllerMappingForGUID(SDL_JoystickGetGUIDFromString(d.guid));
        need(raw != nullptr, std::string("missing SDL profile ") + d.guid);
        const std::string row = raw;
        SDL_free(raw);
        need(row.compare(0, 32, d.guid) == 0, "wrong SDL profile");
        need(SDL_GameControllerAddMapping((guid + row.substr(32)).c_str()) == 1, "map virtual controller");
        std::printf("mapping\t%s\t%s\n", d.name, row.c_str());
    } else if (custom) {
        settings.gamecontrollerdb_path = "gamecontrollerdb.txt";
        std::ofstream db(settings.gamecontrollerdb_path);
        db << guid << ",USB-override,a:b2,b:b1,x:b0,y:b3,back:b8,start:b9,leftstick:b10,rightstick:b11,"
              "leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,"
              "leftx:a0,lefty:a1,rightx:a2,righty:a3,dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8,platform:Windows,\n";
        need(bool(db), "controller database");
    }

    InputSystem input;
    input.Init(settings);
    auto* pad = input.Gamepad();
    auto* joy = SDL_JoystickOpen(index);
    need(joy != nullptr, "open joystick");
    const auto id = SDL_JoystickInstanceID(joy);
    pad->SetSelection(id); // isolate the test pad from real hardware
    pump(input);
    const auto n = pad->OpenPads();
    bool found = false;
    for (const auto& info : pad->Snapshot())
        if (info.instance_id == id && info.guid == guid && info.generic_mapping == fallback) found = true;
    need(found && input.Connected() && pad->PreferredGuid() == guid, "controller identity");
    int samples = 0;
    auto axis = [&](int a, int value) { need(SDL_JoystickSetVirtualAxis(joy, a, Sint16(value)) == 0, "axis"); };
    auto button = [&](int b, bool down) { need(SDL_JoystickSetVirtualButton(joy, b, down) == 0, "button"); };
    auto expect = [&](const char* test, unsigned buttons, int lx=128, int ly=128, int rx=128, int ry=128) {
        pump(input);
        const auto p = input.Frame(1.f/60);
        if (p.buttons != buttons || p.lx != lx || p.ly != ly || p.rx != rx || p.ry != ry) {
            std::fprintf(stderr, "%s %s: expected %04x %d %d %d %d, got %04x %u %u %u %u\n",
                         d.name, test, buttons, lx, ly, rx, ry, p.buttons, p.lx, p.ly, p.rx, p.ry);
            throw std::runtime_error(test);
        }
        ++samples;
    };
    auto reset = [&]() {
        if (d.guid && l.analog) for (int a : l.triggers) axis(a, -32768);
        pump(input);
        input.ResetPending();
        expect("rest", 0);
    };
    reset();
    const int physical[] = {l.face[0],l.face[1],l.face[2],l.face[3],l.back,l.start,l.l1,l.r1,l.l3,l.r3};
    constexpr unsigned bits[] = {kBtnCross,kBtnCircle,kBtnSquare,kBtnTriangle,kBtnSelect,kBtnStart,kBtnL1,kBtnR1,kBtnL3,kBtnR3};
    for (int i = 0; i < 10; ++i) {
        button(physical[i], true); expect("button", bits[i]); expect("held", bits[i]);
        button(physical[i], false); expect("release", 0);
    }
    const unsigned dpad[] = {kBtnUp,kBtnDown,kBtnLeft,kBtnRight};
    const int hats[] = {SDL_HAT_UP,SDL_HAT_DOWN,SDL_HAT_LEFT,SDL_HAT_RIGHT};
    for (int i = 0; i < 4; ++i) {
        if (l.hats) need(SDL_JoystickSetVirtualHat(joy, 0, hats[i]) == 0, "hat");
        else button(11 + i, true);
        expect("d-pad", dpad[i]);
        if (l.hats) need(SDL_JoystickSetVirtualHat(joy, 0, SDL_HAT_CENTERED) == 0, "hat release");
        else button(11 + i, false);
        expect("d-pad release", 0);
    }
    if (l.hats) {
        need(SDL_JoystickSetVirtualHat(joy, 0, SDL_HAT_RIGHTUP) == 0, "hat diagonal");
        expect("d-pad diagonal", kBtnRight | kBtnUp);
        need(SDL_JoystickSetVirtualHat(joy, 0, SDL_HAT_CENTERED) == 0, "hat center");
    }
    for (int i = 0; i < 2; ++i) {
        const int trigger = l.triggers[i];
        const unsigned bit = i ? kBtnR2 : kBtnL2;
        if (l.analog) {
            axis(trigger, d.guid ? -19661 : 6553); expect("20% trigger", 0);
            axis(trigger, d.guid ? -13107 : 9830); expect("30% trigger", bit);
            axis(trigger, 32767); expect("full trigger", bit);
            axis(trigger, d.guid ? -32768 : 0);
        } else {
            button(trigger, true); expect("digital trigger", bit);
            button(trigger, false);
        }
        expect("trigger release", 0);
    }
    for (int a : l.sticks) axis(a, 2000);
    expect("deadzone", 0);
    for (int i = 0; i < 4; ++i) {
        for (int a : l.sticks) axis(a, 0);
        for (int sign : {-1,1}) {
            int bytes[] = {128,128,128,128};
            bytes[i] = sign < 0 ? 0 : 255;
            axis(l.sticks[i], sign < 0 ? -32768 : 32767);
            expect("stick", 0, bytes[0],bytes[1],bytes[2],bytes[3]);
        }
    }
    for (int i = 0; i < 4; ++i) axis(l.sticks[i], i % 2 ? 16384 : -16384);
    expect("both diagonals", 0, 43,212,43,212);
    for (int a : l.sticks) axis(a, 0);
    button(l.face[0], true);
    SDL_JoystickUpdate();
    button(l.face[0], false);
    SDL_JoystickUpdate();
    expect("tap", kBtnCross);
    expect("tap consumed", 0);

    button(l.start, true);
    expect("start held before unplug", kBtnStart);
    disconnect(joy);
    pump(input);
    need(pad->OpenPads() + 1 == n && pad->Selection() == GamepadBackend::kSelectionAuto, "hot unplug");
    const int second = attach(d, product);
    joy = SDL_JoystickOpen(second);
    need(joy != nullptr, "reopen");
    pump(input);
    need(pad->OpenPads() == n && pad->Selection() == SDL_JoystickInstanceID(joy)
         && pad->Selection() != id && virtualGuid(second) == guid, "hot plug by GUID");
    reset();
    button(l.face[0], true); expect("reconnected", kBtnCross);
    disconnect(joy);
    pump(input);
    need(pad->OpenPads() + 1 == n, "detach after test");
    std::printf("pass\t%s\t%s\t%d\n", d.name, fallback ? "generic" : custom ? "file" : "SDL", samples);
}
}  // namespace

int main() {
    SDL_SetMainReady();
    try {
        need(SDL_Init(SDL_INIT_GAMECONTROLLER) == 0, "SDL init");
        SDL_version version;
        SDL_GetVersion(&version);
        std::printf("SDL\t%u.%u.%u\n", version.major, version.minor, version.patch);
        int product = 0x4200;
        for (const auto& profile : profiles) exercise(profile, ++product);
        SDL_Quit();
        return 0;
    } catch (const std::exception& e) {
        std::fprintf(stderr, "controllers: %s\n", e.what());
        SDL_Quit();
        return 1;
    }
}
