#include "motion.hpp"
#include "star_random.hpp"

#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <deque>
#include <functional>
#include <stdexcept>
#include <utility>

namespace chops::corner {
namespace {

using Text = std::string_view;
using Random = chops::detail::StarRandom;
constexpr double left = 15, right = 393, home = 43, bed = 50, couch = 122;
constexpr double water = 39, ground = 44, mouth_y = 32, nose = 14;
constexpr double pi = 3.14159265358979323846;

// The numerical order is also the test fixture catalog order.
enum Approach { direct, nose_led, warm_up, detour, cautious, pounce };
enum Activity {
    window_watch, couch_settle, bed_turn, edge_scan, bowl_drink, bowl_drag,
    bowl_paw, lamp_switch, lamp_move, plant_scent, plant_move, plant_flies,
    ball_fetch, ball_leave, ball_splash, ball_rebound, duck_squeak, radio_tune,
    shade_pull, cushion_toss, paper_catch, rug_straighten, treat_jar, mote_chase,
    mirror_double_take
};
enum Exit { go_home, shake_off, back_away, zoomies, window_check, lounge };
static_assert(pounce + 1 == approach_count && mirror_double_take + 1 == activity_count
              && lounge + 1 == exit_count);

constexpr int id(Approach a, Activity act, Exit e) {
    return (a * activity_count + act) * exit_count + e;
}
constexpr Activity activity(int route) {
    return static_cast<Activity>((route / exit_count) % activity_count);
}
int choose_route(Random& rng, Activity act) {
    auto a = static_cast<Approach>(rng.below(approach_count));
    auto e = static_cast<Exit>(rng.below(exit_count));
    return id(a, act, e);
}

int sign(double x) { return x < 0 ? -1 : 1; }
double unit(double u) { return std::clamp(u, 0., 1.); }
double smooth(double u) { return u * u * (3. - 2. * u); }
double lerp(double a, double b, double u) { return a + (b - a) * u; }
double stage(double x) { return std::clamp(x, left, right); }
double stride(Text pose) {
    if (pose == "walk" || pose == "carry") return 18;
    if (pose == "trot") return 20;
    if (pose == "dash") return 24;
    return 0;
}
double max_speed(Text pose) {
    if (pose == "walk") return 32;
    if (pose == "trot") return 46;
    if (pose == "dash") return 73;
    if (pose == "carry") return 27;
    return 13;
}

using Path = std::function<Point(double)>;
using Prop = double Room::*;
using Switch = bool Room::*;

struct Step {
    Text pose;
    double seconds;
    Text detail;
    int face;
    std::optional<double> to;
    Prop moving = nullptr;
    double goal = 0;
    Switch toggle = nullptr;
    Path path;
    std::optional<bool> carry;
    double splash = 0, offset = 0;

    Step(Text pose, double seconds, Text detail = {}, int face = 0)
        : pose(pose), seconds(seconds), detail(detail), face(face) {}
};

// Each beat snapshots the room at its start. The builder below holds the
// future endpoint, which must never leak into the current paint.
struct Beat {
    Step step;
    double x0, x1;
    Room room;

    Frame sample(double elapsed) const {
        const auto& b = step;
        const double u = unit(elapsed / b.seconds);
        Frame f;
        f.x = lerp(x0, x1, smooth(u));
        f.pose = b.pose;
        f.detail = b.detail;
        f.facing = b.face;
        double cycle;
        if (const auto distance = stride(b.pose)) cycle = f.facing * f.x / distance;
        else if (b.pose == "curl") cycle = elapsed / 3.8;
        else {
            const bool quick = b.pose == "sip" || b.pose == "shake" || b.pose == "scratch";
            cycle = elapsed * (quick ? 2.4 : 1. / b.seconds);
        }
        f.phase = cycle - std::floor(cycle);
        f.room = room;
        if (b.moving) f.room.*b.moving = lerp(room.*b.moving, b.goal, smooth(u));
        if (b.toggle && u >= (b.toggle == &Room::lamp_on ? .54 : .60))
            f.room.*b.toggle = !(room.*b.toggle);
        f.mouth_ball = *b.carry;
        if (f.mouth_ball) f.room.ball.reset();
        else if (b.path) f.room.ball = b.path(elapsed);
        if (elapsed < b.splash) f.splash = b.offset + elapsed;
        return f;
    }
};

struct Builder {
    Room room;
    double x = home;
    int facing = 1;
    bool carrying = false;
    std::deque<Beat> beats;

    void add(Step step) {
        const double dest = step.to ? stage(*step.to) : x;
        if (!step.face) step.face = std::abs(dest - x) > .001 ? sign(dest - x) : facing;
        // Smoothstep reaches 1.5 times the average travel speed.
        step.seconds = std::max({.12, step.seconds, 1.5 * std::abs(dest - x) / max_speed(step.pose)});
        step.carry = step.carry.value_or(carrying);
        beats.push_back({std::move(step), x, dest, room});
        const Step& b = beats.back().step;
        x = dest;
        facing = b.face;
        carrying = *b.carry;
        if (b.moving) room.*b.moving = b.goal;
        if (b.toggle) room.*b.toggle = !(room.*b.toggle);
        if (b.path) room.ball = b.path(b.seconds);
        if (carrying) room.ball.reset();
    }
    void hold(Text pose, double duration, Text label = {}, int face = 0) {
        add(Step(pose, duration, label, face));
    }
    void move(double dest, Text pose = "walk", Text label = {}, int face = 0, double secs = .28) {
        Step b(pose, secs, label, face);
        b.to = dest;
        add(b);
    }
    void toggle(Switch property, double duration, Text label, int face = 0) {
        Step b("switch", duration, label, face);
        b.toggle = property;
        add(b);
    }
    void relocate(Prop prop, double lo, double hi, Random& rng, Text what) {
        const double old = room.*prop;
        const int side = old < (lo + hi) / 2 ? 1 : -1;
        double goal = std::clamp(old + side * rng.uniform(8, 17), lo, hi);
        if (std::abs(goal - old) < 5) goal = std::abs(old - hi) > std::abs(old - lo) ? hi - 4 : lo + 4;
        Step b("nudge", 1.78, what, 1);
        b.to = x + (goal - old);
        b.moving = prop;
        b.goal = goal;
        add(b);
    }
    void pick_up(int face) {
        const Point start = room.ball.value();
        const Point end{x + face * nose, mouth_y};
        Step up("sniff", .49, "ball: lifting", face);
        up.path = [start, end](double t) {
            const double u = smooth(unit(t / .49));
            return Point{lerp(start.x, end.x, u), lerp(start.y, end.y, u)};
        };
        add(std::move(up));
        Step held("stand", .28, "ball: in mouth", face);
        held.carry = true;
        add(held);
    }
    void drop() {
        const Point start{x + facing * nose, mouth_y};
        const double end = std::clamp(start.x + facing * 4, 4., width - 4.);
        Step down("sniff", .43, "ball: setting down");
        down.carry = false;
        down.path = [start, end](double t) {
            const double v = t / .43;
            return Point{lerp(start.x, end, unit(v)), lerp(start.y, ground, unit(std::pow(v, 2.)))};
        };
        add(std::move(down));
    }
};

struct Target { double x; int face; };
Target aim(const Room& room, Activity act) {
    switch (act) {
    case ball_fetch: case ball_leave: case ball_splash: case ball_rebound: {
        const double x = room.ball.value().x;
        const int side = x >= left + nose ? 1 : -1;
        return {stage(x - side * nose), side};
    }
    case bowl_paw: case bowl_drag: case bowl_drink: return {room.bowl - nose, 1};
    case lamp_switch: case lamp_move: return {room.lamp - nose, 1};
    case plant_flies: case plant_move: case plant_scent: return {room.plant - nose, 1};
    case window_watch: return {26, -1};
    case couch_settle: return {couch, 1};
    case bed_turn: return {bed, 1};
    case edge_scan: return {right, 1};
    case duck_squeak: return {163, 1};
    case radio_tune: return {336 - nose, 1};
    case shade_pull: return {28, -1};
    case cushion_toss: return {128, -1};
    case paper_catch: return {183, 1};
    case rug_straighten: return {83, 1};
    case treat_jar: return {267, 1};
    case mote_chase: return {270, -1};
    case mirror_double_take: return {249, 1};
    }
    throw std::logic_error("unknown Corner activity");
}

void approach(Builder& b, Approach mode, Target target) {
    const double x = target.x;
    const int d = std::abs(x - b.x) > 1 ? sign(x - b.x) : target.face;
    const double ahead = stage(x - 24 * d);
    switch (mode) {
    case direct:
        b.hold("stand", .44, "approach: direct", d);
        break;
    case nose_led:
        b.move(stage(b.x + (x - b.x) * .49));
        b.hold("sniff", .91, "approach: scent trail", d);
        b.hold("scratch", .56);
        break;
    case warm_up:
        b.hold("stretch", 1.12, "approach: warm-up", d);
        b.move(ahead, "trot");
        break;
    case detour: {
        const int side = b.x > width / 2 ? -1 : 1;
        double stop = stage(b.x - side * 28);
        if (std::abs(stop - b.x) < 12) stop = stage(b.x + side * 36);
        b.move(stop);
        b.hold("look", .8, "approach: detour", side);
        b.hold("sit", .48);
        break;
    }
    case cautious:
        b.move(ahead);
        b.hold("look", .57, "approach: checking", d);
        b.move(stage(ahead - 12 * d), "walk", "approach: back step", d, .76);
        b.hold("stand", .4, {}, d);
        break;
    case pounce:
        b.hold("playbow", .62, "approach: pounce", d);
        b.move(ahead, "dash");
        b.hold("shake", .53);
        break;
    }
    b.move(x);
    b.hold("look", .26, "arrival", target.face);
}

struct Flight {
    Point start;
    double dest, duration;
    bool wet, bank;

    Point operator()(double t) const {
        const double u = unit(t / duration);
        if (wet) return {lerp(start.x, dest, u), lerp(start.y, water, u) - 28. * u * (1. - u)};
        const double dx = dest - start.x;
        double x;
        if (bank) {
            const double wall = dx >= 0 ? 403. : 5.;
            constexpr double hit = .59;
            x = u < hit ? lerp(start.x, wall, u / hit)
                         : lerp(wall, dest, 1. - std::pow(1. - (u - hit) / (1. - hit), 1.65));
        } else {
            x = start.x + dx * (1. - std::pow(1. - u, 1.42));
        }
        double y = ground;
        if (u < .53) {
            const double v = u / .53;
            y = lerp(start.y, ground, v) - 52. * v * (1. - v);
        } else if (u < .75) {
            const double v = (u - .53) / .22;
            y -= 24. * v * (1. - v);
        } else if (u < .88) {
            const double v = (u - .75) / .13;
            y -= 12. * v * (1. - v);
        }
        return {x, y};
    }
};

void ball_game(Builder& b, Activity act, Random& rng) {
    const double original = b.room.ball.value().x;
    const double bowl = b.room.bowl;
    b.pick_up(b.facing);
    const bool wet = act == ball_splash, bank = act == ball_rebound;
    double dest;
    if (wet) dest = bowl;
    else if (bank) dest = std::clamp(original + (original < width / 2 ? 70 : -70), 78., 318.);
    else {
        const double distance = rng.uniform(33, 120);
        const int d = original < 100 ? 1 : original > 305 ? -1 : rng.below(2) ? 1 : -1;
        dest = std::clamp(original + d * distance, 55., 351.);
        if (std::abs(dest - bowl) < 14) dest = bowl + 17 * sign(dest - bowl);
        if (std::abs(dest - original) < 23) dest = original - d * 41;
    }
    const int face = sign(dest - original);
    b.hold(bank ? "playbow" : "stand", .45, "ball: aiming", face);
    const Point mouth{b.x + face * nose, mouth_y};
    const double duration = std::clamp(.92 + std::abs(dest - mouth.x) * .012, 1.05, 3.15);
    // Toss and tracking are two poses on a single uninterrupted trajectory.
    Flight flight{mouth, dest, duration, wet, bank};
    Step toss("toss", .34, "ball: airborne", face);
    toss.path = flight;
    toss.carry = false;
    b.add(std::move(toss));
    Step watch("look", duration - .34, "ball: tracking flight", face);
    watch.path = [flight](double t) { return flight(.34 + t); };
    b.add(std::move(watch));
    const int chase = sign(dest - b.x);
    const double target = stage(dest - chase * nose);
    if (wet) {
        Step splash("startled", .68, "ball: splash", chase);
        splash.splash = .68;
        b.add(splash);
        Step rescue("dash", .26, "ball: rescue run", chase);
        rescue.to = target;
        rescue.splash = .67;
        rescue.offset = .68;
        b.add(rescue);
        b.hold("sniff", .43, "ball: looking into bowl", chase);
        b.pick_up(chase);
        b.hold("shiver", .54, "ball: dripping", chase);
    } else if (act == ball_leave) {
        b.hold("sit", .8, "ball: waiting", chase);
        b.move(target);
        b.hold("sniff", .78, "ball: left where it landed", chase);
        return;
    } else {
        b.hold("look", .46, "ball: bounced", chase);
        b.move(target, bank ? "trot" : "walk");
        b.hold("sniff", .34, "ball: found", chase);
        b.pick_up(chase);
    }
    b.move(73, "carry", "ball: bringing it home");
    b.hold("look", .35, "ball: choosing a spot", 1);
    b.drop();
}

void interact(Builder& b, Activity act, Random& rng) {
    switch (act) {
    case window_watch:
        b.hold("sit", .9, "window: gazing", -1);
        b.hold("look", 1.15, "window: following a glint", -1);
        b.hold("yawn", .64, "window: quiet", -1);
        break;
    case couch_settle:
        b.hold("playbow", .52, "couch: testing cushion");
        b.move(couch + 5);
        b.hold("curl", 4.1, "couch: resting awake");
        b.hold("look", .49, "couch: up again");
        break;
    case bed_turn:
        b.hold("sniff", .6, "bed: checking");
        b.move(bed + 8);
        b.hold("look", .4, "bed: turning", -1);
        b.move(bed);
        b.hold("stretch", 1.04, "bed: stretching");
        b.hold("sit", .53, "bed: sitting");
        break;
    case edge_scan:
        b.hold("stand", .45, "edge: stopping", 1);
        b.hold("look", 1.07, "edge: scanning", -1);
        b.hold("sit", .63, "edge: keeping watch", -1);
        break;
    case bowl_drink:
        b.hold("sniff", .38, "bowl: checking");
        b.hold("sip", 2.7, "bowl: drinking");
        b.hold("shiver", .68, "bowl: wet whiskers");
        break;
    case bowl_drag:
        b.hold("sip", .64, "bowl: drinking");
        b.relocate(&Room::bowl, 217, 258, rng, "bowl: sliding");
        b.hold("look", .67, "bowl: water settling");
        b.hold("sip", 1.15, "bowl: drinking");
        break;
    case bowl_paw: {
        b.hold("sit", .55, "bowl: looking in");
        Step paw("switch", .61, "bowl: paw splash");
        paw.splash = .61;
        b.add(paw);
        b.hold("startled", .60, "bowl: wet paw");
        b.hold("shake", .66, "bowl: drying paw");
        break;
    }
    case lamp_switch:
        b.hold("look", .60, "lamp: looking up");
        b.toggle(&Room::lamp_on, 1.14, "lamp: switching");
        b.hold("sit", 1., "lamp: watching shade");
        break;
    case lamp_move:
        b.hold("sniff", .64, "lamp: inspecting base");
        b.relocate(&Room::lamp, 286, 318, rng, "lamp: moving");
        b.hold("look", .8, "lamp: settled");
        break;
    case plant_scent:
        b.hold("sniff", 1.5, "plant: scent");
        b.hold("stretch", .9, "plant: reaching");
        b.hold("sniff", .88, "plant: scent");
        break;
    case plant_move:
        b.hold("look", .55, "plant: checking pot");
        b.relocate(&Room::plant, 372, 392, rng, "plant: moving");
        b.hold("sniff", 1.63, "plant: scent");
        break;
    case plant_flies:
        b.hold("look", .84, "plant: tracking flies");
        b.hold("playbow", .64, "plant: following a fly");
        b.hold("startled", .66, "plant: fly dodged");
        b.hold("scratch", .96, "plant: itchy nose");
        break;
    case ball_fetch: case ball_leave: case ball_splash: case ball_rebound:
        ball_game(b, act, rng);
        break;
    case duck_squeak:
        b.hold("sniff", .68, "duck: inspecting");
        b.hold("playbow", .50, "duck: paw raised");
        b.hold("nudge", .78, "duck: squeak");
        b.hold("startled", .75, "duck: it squeaked");
        b.hold("look", .68, "duck: listening");
        break;
    case radio_tune:
        b.hold("look", .76, "radio: checking shelf");
        b.toggle(&Room::radio_on, 1.45, "radio: tuning");
        b.hold("sit", 2.05, "radio: listening");
        b.hold("look", .56, "radio: ear tilt");
        break;
    case shade_pull:
        b.hold("stretch", .65, "shade: reaching", -1);
        b.toggle(&Room::curtain_open, 1.58, "shade: pulling", -1);
        b.hold("look", 1.33, "shade: watching", -1);
        break;
    case cushion_toss:
        b.hold("sniff", .58, "cushion: inspecting", -1);
        b.hold("toss", 1.12, "cushion: tossing", -1);
        b.hold("startled", .42, "cushion: dodge", 1);
        b.move(couch + 3);
        b.hold("curl", 2.78, "cushion: settling");
        break;
    case paper_catch:
        b.hold("nudge", 1.24, "paper: flutter", 1);
        b.move(208, "trot", "paper: flutter");
        b.hold("playbow", .46, "paper: ready");
        b.hold("stand", .77, "paper: caught");
        b.hold("shake", .61, "paper: shook loose");
        break;
    case rug_straighten:
        b.hold("sniff", .69, "rug: curled corner");
        b.move(75, "nudge", "rug: tugging", 1, 1.47);
        b.hold("stretch", .91, "rug: settling");
        b.hold("sit", .63, "rug: satisfied");
        break;
    case treat_jar:
        b.hold("sniff", .91, "treat: smell");
        b.hold("switch", 1.24, "treat: tipping");
        b.hold("sip", 1.04, "treat: munching");
        b.hold("sit", .73, "treat: satisfied");
        break;
    case mote_chase:
        b.hold("look", .77, "mote: spotted", -1);
        b.hold("playbow", .57, "mote: stalking", -1);
        b.move(206, "dash", "mote: pursuit");
        b.hold("startled", .49, "mote: escaped", -1);
        b.hold("look", .60, "mote: escaped", -1);
        break;
    case mirror_double_take:
        b.hold("sniff", .35, "mirror: leaning in", 1);
        b.hold("look", .74, "mirror: leaning in", 1);
        b.move(241, "startled", "mirror: double-take", 1, .76);
        b.hold("look", .54, "mirror: checking reflection", 1);
        b.move(249, "walk", "mirror: approaching again");
        b.hold("playbow", .82, "mirror: greeting reflection", 1);
        b.hold("shake", .54, "mirror: lost interest", -1);
        break;
    }
}

void leave(Builder& b, Exit mode) {
    const int side = b.x >= width / 2 ? -1 : 1;
    switch (mode) {
    case go_home:
        b.move(home);
        b.hold("sit", .9, "exit: home");
        break;
    case shake_off:
        b.hold("shake", .85, "exit: shake off");
        b.move(couch, "trot");
        b.hold("look", .68, "exit: look back");
        break;
    case back_away:
        b.move(b.x + side * 20, "walk", "exit: back away", -side, 1.);
        b.hold("look", .69, "exit: double take", -side);
        b.move(69);
        b.hold("stand", .55);
        break;
    case zoomies:
        b.hold("playbow", .6, "exit: ready to run", side);
        b.move(side < 0 ? left : right, "dash", "exit: zoomies");
        b.hold("look", .55, "exit: around the bend", -side);
        b.move(home);
        b.hold("sit", .56);
        break;
    case window_check:
        b.hold("look", .42, "exit: noticed the window", -1);
        b.move(26);
        b.hold("sit", .68, "exit: at the window", -1);
        b.hold("look", 1.11, "exit: stargazing", -1);
        break;
    case lounge:
        b.hold("scratch", .8, "exit: scratch");
        b.move(couch);
        b.hold("yawn", 1.09, "exit: yawn");
        b.hold("curl", 2.8, "exit: lounge awake");
        break;
    }
}

void sleep(Builder& b) {
    b.move(bed, "walk", "nap: heading to bed");
    b.hold("yawn", 1.44, "nap: yawn");
    b.hold("stretch", .78, "nap: settling");
    b.hold("curl", 310., "nap: sleeping");
    b.hold("look", 1.37, "nap: stirring");
    b.hold("stretch", 1.26, "nap: waking");
    b.move(home, "walk", "nap: up again");
}

} // namespace

struct Scene::Impl {
    Random rng;
    Builder b;
    std::deque<int> forced;
    double start = 0, previous = -1, next_nap, last_splash = -1000.;
    int last_activity = -1, current = -1;
    std::uint64_t routes = 0;
    std::optional<Frame> goal;

    explicit Impl(const Start& config)
        : rng(config.seed), forced(config.script.begin(), config.script.end()),
          next_nap(rng.uniform(175., 245.)) {
        for (int value : forced)
            if (value < 0 || value > nap) throw std::invalid_argument("unknown Corner route");
        if (forced.empty() && config.entry != Entry::scheduled) {
            enter();
            if (config.entry == Entry::arrival) goal = b.beats.front().sample(-start);
        }
    }

    int pick() {
        if (!forced.empty()) {
            int route = forced.front();
            forced.pop_front();
            return route;
        }
        if (start >= next_nap) return nap;
        if (last_activity != ball_splash && start - last_splash > 330 && rng.unit() < .053)
            return choose_route(rng, ball_splash);
        std::array<Activity, activity_count> pool{};
        unsigned size = 0;
        for (int i = 0; i < activity_count; ++i)
            if (i != ball_splash && i != last_activity) pool[size++] = static_cast<Activity>(i);
        const Activity act = pool[rng.below(size)];
        return choose_route(rng, act);
    }

    void next() {
        current = pick();
        ++routes;
        if (current == nap) {
            sleep(b);
            // The reference schedules the next nap after the complete
            // walk, sleep and wake sequence, including its return to home.
            double duration = 0., correction = 0.;
            for (const auto& beat : b.beats) {
                const double value = beat.step.seconds;
                const double sum = duration + value;
                correction += duration >= value ? (duration - sum) + value : (value - sum) + duration;
                duration = sum;
            }
            next_nap = start + (duration + correction) + rng.uniform(175., 245.);
            return;
        }
        const Activity act = activity(current);
        last_activity = act;
        if (act == ball_splash) last_splash = start;
        approach(b, static_cast<Approach>(current / (activity_count * exit_count)), aim(b.room, act));
        interact(b, act, rng);
        leave(b, static_cast<Exit>(current % exit_count));
        b.hold("sit", rng.uniform(2.3, 6.), "interlude: quiet");
    }

    void enter() {
        // A live entry keeps the selected beat and the entire suffix.
        // Select before sampling, so the landing cannot choose a new pose.
        static constexpr std::pair<Activity, Text> safe[] = {
            {window_watch, "window: gazing"}, {couch_settle, "couch: resting awake"},
            {bed_turn, "bed: stretching"}, {edge_scan, "edge: scanning"},
            {bowl_drink, "bowl: drinking"}, {lamp_switch, "lamp: looking up"},
            {plant_scent, "plant: scent"}, {plant_flies, "plant: tracking flies"},
            {duck_squeak, "duck: inspecting"}, {radio_tune, "radio: checking shelf"},
            {treat_jar, "treat: smell"}, {mote_chase, "mote: spotted"},
            {mirror_double_take, "mirror: leaning in"}
        };
        auto [act, label] = safe[rng.below(std::size(safe))];
        const bool moving = rng.unit() < .25;
        if (moving) {
            static constexpr Activity long_walk[] = {edge_scan, bowl_drink, lamp_switch, plant_scent, radio_tune};
            act = long_walk[rng.below(std::size(long_walk))];
        }
        forced.push_back(choose_route(rng, act));
        next();
        std::vector<std::size_t> choices;
        for (std::size_t i = 0; i < b.beats.size(); ++i) {
            const auto& beat = b.beats[i];
            if (moving) {
                if (beat.step.detail == "arrival") break;
                if (stride(beat.step.pose) && std::abs(beat.x1 - beat.x0) >= 20.) choices.push_back(i);
            } else if (beat.step.detail == label) {
                choices.push_back(i);
                break;
            }
        }
        if (choices.empty()) throw std::logic_error("no eligible ambient beat");
        const auto at = moving ? choices[rng.below(static_cast<unsigned>(choices.size()))] : choices.front();
        for (std::size_t i = 0; i < at; ++i) b.beats.pop_front();
        start = -b.beats.front().step.seconds * rng.uniform(.12, .62);
    }

    Frame arrival(double age) const {
        Frame f = *goal;
        if (age < drop_at) {
            f.arrival = Arrival::offstage;
            f.fall_progress = 0;
        } else if (age < touch_at) {
            const double t = (age - drop_at) / (touch_at - drop_at);
            f.arrival = Arrival::drop;
            f.fall_progress = std::pow(t, 1.7);
            f.squash = -.07 * std::sin(pi * t);
        } else {
            const double t = (age - touch_at) / (arrival_end - touch_at);
            f.arrival = Arrival::land;
            f.squash = .27 * std::pow(1. - t, 2.) * std::cos(2. * pi * t);
        }
        return f;
    }

    Frame at(double age) {
        if (!std::isfinite(age) || age < 0.)
            throw std::invalid_argument("Corner time must be finite and nonnegative");
        if (goal) {
            if (age < arrival_end) {
                if (previous >= 0) throw std::invalid_argument("cannot rewind into the entrance");
                return arrival(age);
            }
            age -= arrival_end;
        }
        if (age < previous) throw std::invalid_argument("reset before rewinding Corner time");
        previous = age;
        if (b.beats.empty()) next();
        while (age >= start + b.beats.front().step.seconds) {
            start += b.beats.front().step.seconds;
            b.beats.pop_front();
            if (b.beats.empty()) next();
        }
        return b.beats.front().sample(age - start);
    }
};

Scene::Scene(const Start& start) : impl_(std::make_unique<Impl>(start)) {}
Scene::~Scene() = default;
Scene::Scene(Scene&&) noexcept = default;
Scene& Scene::operator=(Scene&&) noexcept = default;
Frame Scene::at(double seconds) { return impl_->at(seconds); }
int Scene::route() const { return impl_->current; }
std::uint64_t Scene::routes_started() const { return impl_->routes; }
void Scene::skip_arrival() {
    if (impl_->previous < 0) impl_->goal.reset();
}

std::optional<Start> scenario(Text name, std::uint32_t seed) {
    Start start{seed, Entry::scheduled, {}};
    auto& script = start.script;
    if (name == "ambient") start.entry = Entry::ambient;
    else if (name == "arrival") start.entry = Entry::arrival;
    else if (name == "scheduled") return start;
    else if (name == "nap") script = {nap};
    else if (name == "splash") script = {id(direct, ball_splash, shake_off)};
    else if (name == "patrol") script = {id(direct, edge_scan, window_check)};
    else if (name == "furniture")
        script = {id(direct, bowl_drag, lounge), id(warm_up, lamp_move, go_home),
                  id(nose_led, plant_move, window_check), id(direct, lamp_switch, go_home)};
    else if (name == "play")
        script = {id(pounce, ball_fetch, lounge), id(nose_led, ball_leave, go_home),
                  id(warm_up, ball_rebound, go_home)};
    else if (name == "room") {
        for (int act = duck_squeak; act <= mirror_double_take; ++act)
            script.push_back(id(direct, static_cast<Activity>(act), go_home));
    } else {
        for (;;) {
            auto part = name.substr(0, name.find(','));
            if (part.empty() || script.size() >= 64 || part.front() < '0' || part.front() > '9') return {};
            int value = -1;
            const auto* end = part.data() + part.size();
            auto parsed = std::from_chars(part.data(), end, value);
            if (parsed.ec != std::errc{} || parsed.ptr != end || value < 0 || value >= route_count) return {};
            script.push_back(value);
            if (part.size() == name.size()) break;
            name.remove_prefix(part.size() + 1);
        }
    }
    return start;
}

} // namespace chops::corner
