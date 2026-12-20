#include "compare.hpp"

#include <set>

using namespace chops::corner;
using release::check;

namespace {
int activity(int id) {
    return id == nap ? activity_count : (id / exit_count) % activity_count;
}
}

int main(int argc, char** argv) try {
    check(argc == 2, "expected schedule fixture");
    std::ifstream fixture(argv[1]);
    std::set<int> routes;
    std::set<std::pair<int, int>> edges;
    unsigned seeds = 0;
    const Painter painter;
    int samples = 0, naps = 0, rasters = 0;
    std::string line;
    while (std::getline(fixture, line)) {
        if (line.empty() || line.front() == '#') continue;
        std::istringstream row(line);
        unsigned seed;
        std::string expected;
        check(bool(row >> seed >> expected) && seed == seeds++, "missing seed");
        release::Digest digest, pixels;
        Scene scene(scenario("scheduled", seed).value());
        auto paint = [&](std::int64_t us) {
            const double age = us / 1e6;
            const auto frame = scene.at(age);
            auto image = painter.render(frame, age);
            release::add(pixels, image.get());
            ++rasters;
            return frame;
        };
        int previous = -1, last_awake = -1;
        std::int64_t last_us = -1, last_wet = -1000000000;
        for (unsigned i = 0; i < 32; ++i) {
            int route;
            std::int64_t us;
            char separator;
            check(bool(row >> route >> separator >> us) && separator == ':' && route >= 0 && route <= nap
                  && us > last_us && (i || us == 0), "malformed schedule");
            if (i) {
                paint(us - 40000);
                digest.state(paint(us - 1));
                ++samples;
                check(scene.route() == previous && scene.routes_started() == i, "route ended early");
                edges.emplace(activity(previous), activity(route));
            }
            digest.state(paint(us));
            ++samples;
            check(scene.route() == route && scene.routes_started() == i + 1, "late or wrong route");
            routes.insert(route);
            if (route == nap) {
                ++naps;
                check(previous != nap, "adjacent naps");
            } else {
                const int act = activity(route);
                check(act != last_awake, "unexpected autonomous repeat");
                if (act == 14) {
                    check(us - last_wet >= 330000000, "splash cooldown");
                    last_wet = us;
                }
                last_awake = act;
            }
            paint(us + 40000);
            previous = route;
            last_us = us;
        }
        std::string expected_pixels;
        check(bool(row >> expected_pixels) && (row >> std::ws).eof(), "missing pixels or extra schedule entries");
        check(pixels.hex() == expected_pixels, "handoff raster mismatch for seed " + std::to_string(seed));
        check(digest.hex() == expected, "state mismatch for seed " + std::to_string(seed));
    }
    check(seeds == 256 && samples == 16128 && rasters == 32256, "unexpected schedule length");
    check(routes.size() == route_count + 1, "missing route or nap");
    check(edges.size() == (activity_count + 1) * activity_count, "missing activity pair");
    std::cout << seeds * 32 << " autonomous outings, including " << naps << " naps. "
              << routes.size() << " routes and " << edges.size() << " ordered activity pairs. "
              << samples << " release states and " << rasters << " transition rasters matched.\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
