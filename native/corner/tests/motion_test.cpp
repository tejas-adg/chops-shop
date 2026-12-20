#include "release.hpp"
#include <cmath>
#include <limits>
#include <set>

using namespace chops::corner;
using release::check;

namespace {
void matrix(const char* file) {
    int samples = 0;
    std::set<std::string_view> poses;
    release::each(file, [&](const release::Case& c) {
        Scene scene(scenario(c.control, c.seed).value());
        release::Digest digest;
        for (int i = 0; i < c.samples; ++i) {
            auto f = scene.at(i / 25.);
            const auto& r = f.room;
            check(f.x >= 15 && f.x <= 393 && f.phase >= 0 && f.phase < 1, "pose bounds");
            check(f.mouth_ball != r.ball.has_value(), "ball ownership");
            check(r.bowl >= 217 && r.bowl <= 258 && r.lamp >= 286 && r.lamp <= 318
                  && r.plant >= 372 && r.plant <= 392, "room bounds");
            digest.state(f);
            poses.insert(f.pose);
            ++samples;
        }
        auto hex = digest.hex();
        check(hex == c.states, "motion digest " + hex + " expected " + c.states);
    });
    check(samples == 720847 && poses.size() == 20, "incomplete catalog");
    std::cout << samples << " samples, " << poses.size() << " poses\n";
}

void boundaries() {
    // Distinguish free and carried sprites, and check both sides of release
    // boundaries. Decimal microseconds avoid repeated addition of 0.04.
    Scene wet(scenario("splash", 42).value());
    check(!wet.at(2.689999).mouth_ball && wet.at(2.690001).mouth_ball, "pickup");
    check(wet.at(3.419999).mouth_ball && wet.at(3.420001).room.ball.has_value(), "release");
    auto before = wet.at(3.759999);
    auto after = wet.at(3.760001);
    check(before.pose == "toss" && after.pose == "look"
          && std::abs(before.room.ball->x - after.room.ball->x) < .001, "broken toss");
    check(!wet.at(6.091999).splash && wet.at(6.092001).splash, "wet landing");
    check(wet.at(7.441999).splash && !wet.at(7.442001).splash, "splash cleanup");
    auto returned = wet.at(24.);
    check(returned.room.ball->x == 91 && returned.room.ball->y == 44
          && returned.detail == "interlude: quiet", "rescue return");

    Scene lamp(scenario("42,42", 42).value());
    check(lamp.at(13.446849).room.lamp_on && !lamp.at(13.446851).room.lamp_on, "switch threshold");
    check(!lamp.at(29).room.lamp_on && !lamp.at(43).room.lamp_on && lamp.at(44).room.lamp_on, "second toggle");
    Scene asleep(scenario("nap", 42).value());
    check(asleep.at(2.548125).pose == "curl" && asleep.at(312.548124).pose == "curl"
          && asleep.at(312.548126).detail == "nap: stirring", "sleep length");

    Scene dense(scenario("scheduled", 9).value());
    Scene sparse(scenario("scheduled", 9).value());
    for (int i = 0; i < 5000; ++i) dense.at(i);
    release::Digest a, b;
    a.state(dense.at(5000)); b.state(sparse.at(5000));
    check(a.hex() == b.hex() && dense.routes_started() == sparse.routes_started(), "skipped paints");

    for (double invalid : {-1., 4999., std::numeric_limits<double>::infinity(),
                           std::numeric_limits<double>::quiet_NaN()}) {
        try { sparse.at(invalid); }
        catch (const std::invalid_argument&) { continue; }
        throw std::runtime_error("accepted invalid time");
    }
    for (auto value : {"", "900", "-1", "1,", ",1", "1,,2", "9x", "room,play", "bogus"})
        check(!scenario(value, 0), "accepted invalid test opening");
}

void entrance() {
    for (unsigned seed = 0; seed < 300; ++seed) {
        Scene arrival(scenario("arrival", seed).value()), ambient(scenario("ambient", seed).value());
        auto initial = ambient.at(0.);
        check(arrival.at(2.129999).arrival == Arrival::offstage, "early entrance");
        auto drop = arrival.at(drop_at);
        check(drop.arrival == Arrival::drop && drop.x == initial.x && !drop.fall_progress, "drop");
        auto land = arrival.at(touch_at);
        check(land.arrival == Arrival::land && land.fall_progress == 1 && land.squash == .27, "landing");
        release::Digest a, b;
        a.state(arrival.at(arrival_end)); b.state(initial);
        check(a.hex() == b.hex(), "landing changed the selected pose");
        Scene interrupted(scenario("arrival", seed).value());
        interrupted.at(2.6);
        interrupted.skip_arrival();
        check(interrupted.at(2.6).arrival == Arrival::none, "prologue interruption");
    }
}
} // namespace

int main(int argc, char** argv) try {
    check(argc == 2, "expected fixture path");
    boundaries();
    entrance();
    matrix(argv[1]);
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
