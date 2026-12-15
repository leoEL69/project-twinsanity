// Headless. The geometry is the same template the guest compiles. Link
// game_rules.cpp to exercise the actual platform settings and replay policy.
#include "game/camera_remaster.h"
#include "game/pc_controls.h"
#include "te_host.h"
#include "te_mods.h"
#include "te_services.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

extern "C" int ps2e_system_direct_camera_axes();

namespace
{
te::Settings settings;
bool speedrun;
unsigned checks;
void Check(bool success, int line)
{
    if (!success)
    {
        std::fprintf(stderr, "camera test failed on line %d\n", line);
        std::exit(1);
    }
    ++checks;
}
#define CHECK(condition) Check((condition), __LINE__)
}

namespace te
{
const Settings& GetSettings() { return settings; }
// Other rules in game_rules.cpp can access the real game clock. No part
// of the camera setting may reach the live services in this test.
Services& Services::Get() { std::abort(); }
Clock& Services::clock() { std::abort(); }
namespace mods
{
bool Enabled(const std::string& name) { return name == "speedrun" && speedrun; }
}
}

namespace
{
using namespace CameraRemaster;
struct Point { float x, y, z, w; };
constexpr Point right = {1, 0, 0, 0};
constexpr Point up = {0, 1, 0, 0};
constexpr Point eye = {0, 1, 0, 1};
constexpr Point behind = {0, 1, -10, 1};
int actor, other, room, nextRoom;

void Policy(int mode, bool trace, int legacy)
{
    for (unsigned config = 0; config < 32; ++config)
    {
        settings.camera_invert_x = !(config & 1);
        settings.camera_invert_y = !(config & 2);
        settings.camera_precision = config & 4;
        settings.deterministic = config & 8;
        speedrun = config & 16;
        const unsigned flags = ps2e_system_direct_camera_axes();
        CHECK((flags & 3) == (config & 3));
        CHECK(bool(flags & 4) == (settings.camera_precision && !speedrun));
        CHECK(bool(flags & Draw) == (!speedrun && (mode == 1 || (mode == -1 && !settings.deterministic))));
        CHECK(bool(flags & Orbit) == (!speedrun && mode != 0 && !settings.deterministic));
        CHECK(bool(flags & Trace) == trace);
        CHECK(bool(flags & LegacyCorners) == (legacy == 0 && bool(flags & Draw)));
        CHECK(bool(flags & LegacyRC09) == (legacy == 9 && bool(flags & Draw)));
        CHECK(bool(flags & LegacyRC10) == (legacy == 10 && bool(flags & Draw)));
        for (unsigned step = 0; step < PcControls::SpeedSteps; ++step)
        {
            const unsigned y = PcControls::SpeedSteps - step - 1;
            settings.camera_speed_x = step;
            settings.camera_speed_y = y;
            const unsigned scaled = ps2e_system_direct_camera_axes();
            CHECK((scaled & 255) == (flags & 255));
            CHECK(((scaled >> 8) & 15) == (speedrun || step == 3 ? 0 : step + 1));
            CHECK(((scaled >> 12) & 15) == (speedrun || y == 3 ? 0 : y + 1));
        }
        settings.camera_speed_x = settings.camera_speed_y = PcControls::DefaultSpeed;
    }
}

void Stick()
{
    float x = 0, y = 0;
    Accelerate(x, y);
    CHECK(x == 0 && y == 0);
    x = 0.1f;
    y = -0.1f;
    Accelerate(x, y);
    CHECK(x > 0.1f && x < 0.101f && y < -0.1f && y > -0.101f);
    x = -1;
    y = 1;
    Accelerate(x, y);
    CHECK(x == -1.25f && y == 1.20f);
    unsigned last = 0;
    CHECK(!KeepHeading(last, 100, 4140, false, false));
    CHECK(KeepHeading(last, 9000, 4140, true, false));
    CHECK(KeepHeading(last, 13139, 4140, false, false));
    CHECK(!KeepHeading(last, 13140, 4140, false, false));
    CHECK(KeepHeading(last, 0xfffffff0u, 4140, true, false));
    CHECK(KeepHeading(last, 20, 4140, false, false));
    CHECK(!KeepHeading(last, 21, 4140, true, true));
    CHECK(!KeepHeading(last, 22, 4140, false, false));
}

void Obstructions()
{
    Recovery h = {};
    Point p = behind;
    int rays = 0;
    auto clear = [](Point, Point) { return 10.0f; };
    auto wall = [](Point from, Point to) { return (-6.0f - from.z) / (to.z - from.z); };
    auto sample = [&](unsigned frame, auto cast) {
        p = behind;
        return Resolve(h, &actor, &room, frame, 1.0f/60, eye, right, up, p, cast);
    };
    CHECK(!sample(10, clear));
    CHECK(std::memcmp(&p, &behind, sizeof p) == 0);
    CHECK(!sample(11, [&](Point a, Point b) {
        ++rays;
        return a.x < 0 && b.x < 0 ? 0.8f : 10.0f;
    }));
    CHECK(rays == 5);
    CHECK(sample(12, wall));
    CHECK(std::fabs(p.z + 5.62f) < 0.0001f && p.w == 1);
    const float saved = p.z;
    CHECK(sample(12, clear) && p.z == saved);
    float last = saved;
    for (int i = 13; i < 55; ++i)
    {
        sample(i, clear);
        CHECK(p.z <= last && p.z >= -10 && last - p.z < 0.7f);
        last = p.z;
    }
    CHECK(p.z == -10);
    CHECK(sample(55, [](Point a, Point) { return a.y > 1 || a.x > 0 ? 0.72f : -1.0f; }));
    CHECK(std::fabs(p.z + 6.82f) < 0.0001f);
    CHECK(!sample(56, [](Point, Point) { return 0.05f; }));
    CHECK(!sample(57, [](Point, Point) { return NAN; }));
    CHECK(sample(58, wall));
    CHECK(!sample(60, clear)); // discontinuity
    CHECK(sample(61, wall));
    p = behind;
    CHECK(!Resolve(h, &other, &room, 62, 0.016f, eye, right, up, p, clear));
    CHECK(sample(63, wall));
    p = behind;
    CHECK(!Resolve(h, &actor, &nextRoom, 64, 0.016f, eye, right, up, p, clear));
    CHECK(sample(65, wall));
    p = behind;
    CHECK(!Resolve(h, &actor, &room, 66, 0.016f, Point{4,1,0,1}, right, up, p, clear));
    p = eye;
    CHECK(!Resolve(h, &actor, &room, 67, 0.016f, eye, right, up, p, wall));
}

void UnplacedLens()
{
    const Point player = {6.328f, 1.096f, -39.603f, 1.0f};
    Point lens = {0,0,0,1}, side = right, above = up, forward = {0,0,1,0};
    const Point original = lens;
    int rays = 0;
    auto obstacle = [&](Point, Point) { ++rays; return 0.2f; };
    Recovery h = {&actor, &room, 10, player.x, player.y, player.z, 3.1f, 0.56f};
    CHECK(!RecoverPitch(h, &actor, &room, 11, 1.0f/60, player, lens, side, above, forward, obstacle));
    CHECK(!Resolve(h, &actor, &room, 11, 1.0f/60, player, right, up, lens, obstacle));
    CHECK(!rays && !h.owner && !h.limit);
    CHECK(std::memcmp(&lens, &original, sizeof lens) == 0);
    lens = {0,1,-FarthestDistance,1};
    CHECK(Resolve(h, &actor, &room, 12, 1.0f/60, eye, right, up, lens, obstacle));
    CHECK(rays == 5);
}

void OffCentre()
{
    // An off-axis actor must stay at the same projected x,y throughout
    // the pull, even for a raised camera and a non-centred character.
    for (int i = 0; i < 1000; ++i)
    {
        Recovery h = {};
        Point camera = {0.001f * (i-500), 1.2f + i*0.004f, -7.0f - i*0.004f, 1};
        const Point original = camera;
        const float obstruction = 0.4f + 0.0005f * i;
        CHECK(Resolve(h, &actor, &room, i, 0.016f, eye, right, up, camera,
                      [=](Point, Point) { return obstruction; }));
        CHECK(std::fabs(camera.x / camera.z - original.x / original.z) < 0.00001f);
        CHECK(std::fabs((camera.y - 1) / camera.z - (original.y - 1) / original.z) < 0.00001f);
        CHECK(std::fabs(std::sqrt(Squared(original,eye)) * obstruction -
                        std::sqrt(Squared(camera,eye)) - 0.38f) < 0.0001f);
    }
}

void CornerProjection()
{
    auto dot = [](Point a, Point b) { return a.x*b.x + a.y*b.y + a.z*b.z; };
    for (int heading = 0; heading < 360; heading += 10)
    {
        const float yaw = heading * 0.01745329252f;
        Point baseline = {std::cos(yaw), 0, -std::sin(yaw), 0};
        Recovery prior = {};
        prior.cornerSideX = 1.0f;
        prior.cornerFlat = 0.7f;
        Point tracking = CornerHeading(baseline, prior, 1.0f/60);
        CHECK(std::fabs(dot(tracking, tracking) - 1) < 0.0001f);
        CHECK(dot(tracking, baseline) >= 0.4999f);
        if (dot(baseline, right) > 0.25f)
            CHECK(dot(tracking, right) > 0.94f);
        for (float turn : {-1.66f, -1.42f, -1.25f, -1.08f, -0.96f, -0.84f, -0.72f, -0.55f, -0.36f,
                           -0.18f, 0.0f, 0.18f, 0.36f, 0.55f, 0.72f, 0.84f, 0.96f, 1.08f, 1.25f, 1.42f, 1.66f})
        {
            Point side, above, ahead;
            float angle = std::fabs(turn);
            const float reach = 0.78f - 0.07f * angle - (angle > 1.08f ? (angle - 1.08f)*0.55f : 0);
            Point radial = CornerBasis(baseline, turn, reach, side, above, ahead);
            CHECK(side.y == 0 && above.y > 0);
            CHECK(dot(side, baseline) > 0.34f);
            CHECK(std::fabs(dot(radial, radial) - 1.0f) < 0.0001f);
            CHECK(std::fabs(dot(radial, above)) < 0.0001f);
            CHECK(dot(radial, ahead) < -0.94f);
            // At 4:3 and 45 degrees vertical field of view preserve 20%
            // margin, or at least 1/6 for the three widest shoulder poses.
            float lateral = std::fabs(dot(radial, side) / dot(radial, ahead));
            CHECK(lateral < (angle <= 1.08f ? 0.33f : 0.365f));
            // Simultaneous lag of the original rig and a previous
            // shoulder offset must not add up to a reversed control.
            prior.cornerTurn = turn;
            float applied = 0.0f, flat = 0.0f, dist = 4.35f;
            if (CornerView(eye, tracking, baseline, prior, true, 1.0f/60, dist, side, above,
                           ahead, radial, applied, flat, [](Point, Point) { return 10.0f; }))
            {
                CHECK(dot(side, baseline) > 0.342f);
                CHECK(side.y == 0 && above.y > 0);
            }
        }
    }
}

void AbruptTurn()
{
    Recovery prior = {};
    prior.viewY = 0.8f;
    prior.viewZ = -0.6f;
    Point side = right, above = up, ahead = {0,0,1,0};
    Point offset = {0.6f, 0.8f, 0, 0};
    float distance = 4.35f, flat = 0.60f;
    auto clear = [](Point, Point) { return 10.0f; };
    CHECK(SmoothDirection(prior, 1.0f/60, eye, right, right, true, offset, side, above, ahead,
                          distance, flat, clear));
    CHECK(offset.y * prior.viewY + offset.z * prior.viewZ > 0.995f);
    CHECK(std::fabs(Squared(offset, Point{}) - 1.0f) < 0.0001f);
    CHECK(side.y == 0 && above.y > 0);
    CHECK(distance == 4.35f);
    // A closed passage must never accept an untested smoothed pose.
    offset = {0.6f, 0.8f, 0, 0};
    CHECK(!SmoothDirection(prior, 1.0f/60, eye, right, right, true, offset, side, above, ahead,
                           distance, flat, [](Point, Point) { return 0.2f; }));
}

void CornerMovement()
{
    auto dot = [](Point a, Point b) { return a.x*b.x + a.y*b.y + a.z*b.z; };
    for (int sign : {1, -1})
    {
        Recovery h = {};
        Point camera, side, above, ahead, previous;
        // Inside a right-angled recess: only one shoulder is open.
        auto wall = [sign](Point a, Point b) {
            float hit = 10.0f;
            if (b.z <= -0.60f)
                hit = (-0.60f - a.z) / (b.z - a.z);
            if (sign*b.x <= -0.65f)
            {
                float t = (-0.65f - sign*a.x) / (sign*(b.x - a.x));
                if (t < hit)
                    hit = t;
            }
            return hit;
        };
        for (unsigned frame = 10; frame < 70; ++frame)
        {
            camera = {0,1,-0.4f,1};
            side = right;
            CHECK(RecoverPitch(h, &actor, &room, frame, 1.0f/60, eye, camera, side, above, ahead, wall, true));
            CHECK(camera.z > -0.60f && camera.x * sign > -0.65f);
            CHECK(std::fabs(dot(ahead, ahead) - 1) < 0.0001f);
            CHECK(std::fabs(dot(side, side) - 1) < 0.0001f);
            CHECK(std::fabs(dot(above, above) - 1) < 0.0001f);
            CHECK(std::fabs(dot(ahead, above)) < 0.0001f);
            CHECK(std::fabs(dot(ahead, side)) < 0.0001f);
            CHECK(std::fabs(dot(side, above)) < 0.0001f);
            CHECK(side.y == 0.0f && above.y > 0.0f);
            if (frame > 10)
                CHECK(dot(ahead, previous) > 0.996f);
            previous = ahead;
            for (int i = 0; i < 32; ++i)
            {
                float angle = i * 0.19634954f;
                Point motion = {std::sin(angle), 0, std::cos(angle), 0};
                CHECK(motion.x * dot(side, motion) + motion.z * dot(above, motion) > 0.10f);
            }
        }
        if (!(camera.x * sign > 1.65f && -ahead.y < 0.90f))
            std::fprintf(stderr, "offset %.2f, pitch %.2f, turn %.2f, reach %.2f\n", camera.x, -ahead.y, h.cornerTurn, h.cornerFlat);
        CHECK(camera.x * sign > 1.65f && -ahead.y < 0.90f);
        // A skipped draw must prevent an old offset from leaking across a cut.
        camera = {0,1,-0.4f,1};
        side = right;
        CHECK(RecoverPitch(h, &actor, &room, 90, 1.0f/60, eye, camera, side, above, ahead, wall, true));
        CHECK(camera.x == 0.0f && h.cornerTurn == 0.0f);
    }
}

void Approach()
{
    constexpr float k = 0.70710678f;
    auto clear = [](Point, Point) { return 10.0f; };
    auto walls = [](Point a, Point b) {
        float hit = 10;
        if (b.x <= 0 && a.x > 0)
            hit = a.x / (a.x - b.x);
        if (b.z <= 0 && a.z > 0)
        {
            float t = a.z / (a.z - b.z);
            if (t < hit)
                hit = t;
        }
        return hit;
    };
    Point side = right, above = up, ahead = {}, previous = {}, camera = {0, 5, -5, 1};
    Recovery history = {};
    CHECK(!WallApproach(history, &actor, &room, 1, 1.0f/60, eye, camera, side, above, ahead, clear));
    for (unsigned frame = 10; frame < 100; ++frame)
    {
        float depth = frame < 80 ? 0.65f + (80-frame)*0.06f : 0.65f;
        Point focus = {depth, 1, depth, 1};
        camera = {depth - 3, 5, depth - 3, 1};
        side = {k, 0, -k, 0};
        CHECK(RecoverPitch(history, &actor, &room, frame, 1.0f/60, focus, camera, side, above, ahead,
                           walls, true, true));
        CHECK(history.wallView);
        CHECK(camera.x > 0 && camera.z > 0);
        CHECK(side.y == 0 && above.y > 0);
        CHECK(-ahead.y < 0.82f); // under 55 degrees
        float length = std::sqrt(Squared(focus, camera));
        CHECK(length >= 2.7999f);
        CHECK(std::fabs(focus.x - camera.x - ahead.x*length) < 0.001f);
        CHECK(std::fabs(focus.y - camera.y - ahead.y*length) < 0.001f);
        CHECK(std::fabs(focus.z - camera.z - ahead.z*length) < 0.001f);
        if (frame > 10)
            CHECK(Squared(ahead, previous) < 0.011f);
        previous = ahead;
    }
    unsigned release = 0;
    for (unsigned frame = 100; frame < 180; ++frame)
    {
        Point focus = {0.65f, 1, 0.65f, 1};
        camera = {0.65f, 3, -5.35f, 1};
        side = right;
        if (!RecoverPitch(history, &actor, &room, frame, 1.0f/60, focus, camera, side, above, ahead,
                          clear, true, true))
        {
            release = frame;
            break;
        }
    }
    CHECK(release > 100 && release < 180);
    camera = {0, 5, -5, 1};
    CHECK(!WallApproach(history, &other, &nextRoom, 200, 1.0f/60, eye, camera, side, above, ahead, clear));
}

void ClearJamb()
{
    // The outer lens edge will graze this jamb if the previous turn rate
    // is allowed to carry the camera another tick to the right.
    auto jamb = [](Point a, Point b) {
        if (b.z < -1.6f && a.z > -1.6f)
        {
            const float t = (a.z + 1.6f)/(a.z - b.z);
            if (a.x + (b.x - a.x)*t > 0.19f)
                return t;
        }
        return 10.0f;
    };
    Point side = right, above = up, ahead = {}, camera = {0, 5, -3, 1};
    Recovery history = {&actor, &room, 1, eye.x, eye.y, eye.z, 4.35f};
    history.wallView = true;
    history.viewY = 0.71f;
    history.viewZ = -1.0f;
    history.turnRate = -5.37f;
    CHECK(WallApproach(history, &actor, &room, 2, 1.0f/60, eye, camera, side, above, ahead, jamb));
    CHECK(camera.x < 0);
    CHECK(std::fabs(above.y - 0.71f) < 0.001f);
    CHECK(side.x > 0.995f); // turn less than six degrees
    CHECK(jamb(Offset(eye, side, 0.18f), Offset(camera, side, 0.18f)) > 1.0f);
}

void WalkingBasis()
{
    float x = 0, z = 0;
    WalkHeading live = {&actor, &room, 42, 0.6f, 0.8f};
    CHECK(live.Read(&actor, &room, 42, x, z) && x == 0.6f && z == 0.8f);
    CHECK(live.Read(&actor, &room, 43, x, z));
    CHECK(!live.Read(&actor, &room, 44, x, z));
    CHECK(!live.Read(&other, &room, 42, x, z));
    CHECK(!live.Read(&actor, &nextRoom, 42, x, z));
    CHECK(!WalkHeading{}.Read(&actor, &room, 42, x, z));

    auto clear = [](Point, Point) { return 10.0f; };
    for (int sign : {-1, 1})
    {
        Recovery history = {};
        Point previous = right;
        unsigned released = 0;
        for (unsigned tick = 1; tick < 180; ++tick)
        {
            bool steep = tick < 80;
            // The normalised horizontal forward vector can invert while the
            // side stays defined. Include a full turn, a pole and a reversal.
            float yaw = steep ? sign*(tick - 1)*0.103f : 0.0f;
            Point side = {std::cos(yaw), 0, -std::sin(yaw), 0};
            float projection = !steep ? 0.95f : tick == 40 ? 0.0f : tick == 41 ? -0.005f : 0.01f;
            Point ahead = {-side.z*projection, -std::sqrt(1.0f-projection*projection), side.x*projection, 0};
            Point above = up, camera = Offset(eye, ahead, -5.0f);
            if (!RecoverPitch(history, &actor, &room, tick, 1.0f/60, eye, camera, side, above, ahead,
                              clear, true, true, true))
            {
                released = tick;
                break;
            }
            CHECK(history.wallView && (!steep || history.anchored));
            CHECK(side.y == 0 && above.y > 0);
            CHECK(std::fabs(side.x*side.x + side.z*side.z - 1) < 0.0001f);
            CHECK(std::fabs(side.x*ahead.x + side.z*ahead.z) < 0.0001f);
            CHECK(-side.x*history.basisZ + side.z*history.basisX > 0.18f);
            CHECK(side.x*previous.x + side.z*previous.z > 0.99f);
            if (steep)
            {
                CHECK(side.x > 0.035f); // automatic turn remains below 88 degrees
                CHECK(std::fabs(history.basisX - history.lockX) < 0.0001f);
                CHECK(std::fabs(history.basisZ - history.lockZ) < 0.0001f);
            }
            auto project = [&](Point axis) {
                return (eye.x-camera.x)*axis.x + (eye.y-camera.y)*axis.y + (eye.z-camera.z)*axis.z;
            };
            CHECK(project(ahead) > 1.0f);
            CHECK(std::fabs(project(side)/project(ahead) - shoulderX) < 0.0001f);
            CHECK(std::fabs(project(above)/project(ahead) - shoulderY) < 0.0001f);
            previous = side;
        }
        CHECK(released > 80 && released < 180);
    }
}

void DeliberateOrbit()
{
    auto clear = [](Point, Point) { return 10.0f; };
    for (int sign : {-1, 1})
    {
        Point end[2] = {};
        for (int manual = 0; manual < 2; ++manual)
        {
            Recovery history = {};
            Point last = right;
            for (unsigned tick = 0; tick < 96; ++tick)
            {
                float angle = sign * 0.03f * tick;
                Point side = {std::cos(angle), 0, -std::sin(angle), 0};
                Point ahead = {-side.z*0.1f, -std::sqrt(0.99f), side.x*0.1f, 0};
                Point above = up, camera = Offset(eye, ahead, -5.0f);
                CHECK(RecoverPitch(history, &actor, &room, tick, 1.0f/60, eye, camera, side, above, ahead,
                                  clear, true, true, true, manual != 0));
                CHECK(side.x*last.x + side.z*last.z > 0.99f);
                CHECK(-side.x*history.basisZ + side.z*history.basisX > 0.18f);
                last = side;
            }
            end[manual] = last;
        }
        CHECK(end[0].x > 0.035f);
        CHECK(end[1].x < -0.7f);
    }
}

void TrappedCamera()
{
    Point side = right, above = up, forward = {0,0,1,0}, camera = behind;
    auto clear = [](Point, Point) { return 10.0f; };
    Recovery h = {};
    auto sample = [&](unsigned frame, auto cast)
    {
        return RecoverPitch(h, &actor, &room, frame, 1.0f/60, eye, camera, side, above, forward, cast);
    };
    CHECK(!sample(10, clear));
    camera = {0,1,-0.7f,1};
    CHECK(sample(12, clear));
    CHECK(std::fabs(Squared(camera, eye) - 4.35f * 4.35f) < 0.001f);
    CHECK(side.x == 1 && side.y == 0 && side.z == 0 && camera.z < 0);
    // The wall immediately behind the player needs a steep but unobstructed
    // eye line. Every probe, including those flanking the lens, has to fit.
    camera = {0,1,-0.4f,1};
    auto wall = [](Point a, Point b) { return (-0.60f - a.z) / (b.z - a.z); };
    CHECK(sample(14, wall));
    CHECK(camera.z > -0.6f && camera.z < 0 && camera.y > 3.0f);
    CHECK(forward.z > 0 && forward.y < 0 && forward.x == 0);
    CHECK(std::fabs(above.y * forward.y + above.z * forward.z) < 0.0001f);
    CHECK(std::fabs(forward.y * forward.y + forward.z * forward.z - 1) < 0.0001f);
    Point before = camera;
    CHECK(!sample(15, [](Point, Point) { return 0.08f; }));
    CHECK(std::memcmp(&before, &camera, sizeof camera) == 0);
    // On release, a newly open corridor should not cause a one-frame
    // drop from the top of a wall to shoulder height.
    float previous = std::atan(h.slope);
    for (unsigned i = 15; i < 50; ++i)
    {
        camera = {0,1,-0.4f,1};
        CHECK(sample(i, clear));
        float tilt = std::atan(h.slope);
        CHECK(previous >= tilt && previous - tilt < 0.042f);
        previous = tilt;
    }
    CHECK(h.slope == 0.56f);
    unsigned returned = 0;
    for (unsigned i = 50; i < 80; ++i)
    {
        camera = {0,3,-6,1};
        if (!sample(i, clear))
        {
            returned = i;
            break;
        }
    }
    CHECK(returned > 50 && returned < 80);
    // Keep yaw in all quadrants. Two nearly vertical shots with opposite
    // pitch singularities must never reverse the direction of movement.
    for (int i = 0; i != 360; ++i)
    {
        float angle = i * 0.01745329252f;
        side = {std::cos(angle), 0, -std::sin(angle), 0};
        camera = {0,6,0,1};
        CHECK(sample(100 + i * 2, clear));
        CHECK(std::fabs(side.x * forward.x + side.z * forward.z) < 0.0001f);
        CHECK(forward.z * side.x - forward.x * side.z > 0);
    }
}

void LowObstacle()
{
    auto log = [](Point from, Point to) {
        float t = (-2.0f - from.z) / (to.z - from.z);
        return from.y + t*(to.y-from.y) < 1.55f ? t : 10.0f;
    };
    auto wall = [](Point from, Point to) { return (-3.0f - from.z) / (to.z - from.z); };
    const Point full = {0, 6.8f, -7.4f, 1};
    Point lens = full;
    CHECK(ClearBoom(eye, right, up, lens, log));
    CHECK(Squared(lens, full) == 0);
    CHECK(!ClearBoom(eye, right, up, lens, wall));
    const Point near = {0, 3.1f, -2.0f, 1};
    lens = near;
    CHECK(ClearBoom(eye, right, up, lens, log));
    CHECK(lens.z < -5.5f && lens.x == 0 && lens.w == 1);
    lens = near;
    CHECK(!ClearBoom(eye, right, up, lens, wall));
    CHECK(Squared(lens, near) == 0);
    CHECK(foliage[2].Intersects(-2.58f,-0.55f,28.1f,-3.25f,2.73f,34.07f,0));
    CHECK(!foliage[2].Intersects(-2.58f,-0.55f,28.1f,3.25f,2.73f,24.07f,0));
}

void FramingContinuity()
{
    auto clear = [](Point, Point) { return 10.0f; };
    Point forwards = {0,0,1,0}, above = up, lens = behind;
    Framing<Point> frame = {};
    auto apply = [&](unsigned tick, Point target, auto probe, bool manual = false) {
        return frame.Apply(&actor, &room, tick, 1.0f/60, target, lens, right,
                           above, forwards, false, manual, probe, manual);
    };
    CHECK(!apply(10, eye, clear));
    // Both entry and release of a 15 degree pitch correction must take
    // multiple ticks. The optical basis remains orthonormal throughout.
    for (unsigned i = 11; i <= 42; ++i)
    {
        float angle = i < 26 ? -0.261799f : 0.0f;
        float previous = std::asin(forwards.y);
        forwards = {0, std::sin(angle), std::cos(angle), 0};
        above = {0, std::cos(angle), -std::sin(angle), 0};
        lens = behind;
        apply(i, eye, clear);
        CHECK(std::fabs(std::asin(forwards.y) - previous) < 0.031f);
        CHECK(std::fabs(forwards.y*above.y + forwards.z*above.z) < 0.00001f);
        CHECK(std::fabs(Squared(forwards, Point{}) - 1) < 0.00001f);
        CHECK(std::fabs(Squared(above, Point{}) - 1) < 0.00001f);
    }
    // Never glide into a wall, even when an earlier pose was free.
    lens = {0, 1, -3, 1};
    CHECK(apply(43, eye, [](Point a, Point b) { return (-4-a.z)/(b.z-a.z); }));
    CHECK(lens.z == -3 && viewScale <= 0.45f);
    const float zoom = viewScale;
    lens = behind;
    CHECK(apply(44, eye, clear));
    CHECK(lens.z > -3.4f && lens.z < -3 && viewScale >= zoom && viewScale < zoom+0.04f);
    const auto last = lens;
    lens = behind;
    CHECK(apply(44, eye, clear));
    CHECK(Squared(last, lens) < 1.0e-8f);
    // A replay gap must never hold a previous camera position or zoom.
    lens = behind;
    CHECK(!apply(46, eye, clear));
    CHECK(lens.z == behind.z && viewScale == 1);
    Point jump = eye;
    jump.y += 1.5f;
    CHECK(apply(47, jump, clear));
    CHECK(shoulderY > 0 && shoulderY < 0.03f && shoulderX == 0);
    // A deliberate turn must not pick up the pitch rate limit.
    forwards = {0, -0.28f, 0.96f, 0};
    above = {0, 0.96f, 0.28f, 0};
    apply(48, eye, clear, true);
    CHECK(forwards.y == -0.28f);
}
}

int main(int argc, char** argv)
{
    CHECK(argc == 4);
    const int mode = std::atoi(argv[1]);
    Policy(mode, std::atoi(argv[2]) != 0, std::atoi(argv[3]));
    Stick();
    Obstructions();
    UnplacedLens();
    OffCentre();
    TrappedCamera();
    CornerProjection();
    AbruptTurn();
    CornerMovement();
    Approach();
    ClearJamb();
    WalkingBasis();
    DeliberateOrbit();
    LowObstacle();
    FramingContinuity();
    std::printf("%u checks passed\n", checks);
}
