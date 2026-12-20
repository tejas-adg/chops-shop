#include "compare.hpp"
#include <set>

using namespace chops::corner;
using release::check;

const char* arrival_label(Arrival a) {
    switch (a) {
        case Arrival::none: return "";
        case Arrival::drop: return "drop";
        case Arrival::offstage: return "offstage";
        case Arrival::land: return "land";
    }
    throw std::runtime_error("unknown entrance");
}

int main(int argc, char** argv) try {
    check(argc == 2, "expected ambient fixture");
    std::ifstream stream(argv[1]);
    std::string line;
    std::getline(stream, line);
    std::set<std::pair<int,int>> seen;
    Painter painter;
    int still = 0, stride = 0, images = 0, states = 0;
    while (std::getline(stream, line)) {
        std::istringstream row(line);
        std::string kind, expected;
        std::uint32_t seed;
        int route, position, end;
        check(bool(row >> seed >> route >> kind >> position >> end >> expected), "invalid entry row");
        check(seen.emplace(route, position).second, "duplicate starting beat");
        if (kind == "stride") ++stride;
        else if (kind == "still") ++still;
        else throw std::runtime_error("unknown start");
        release::Digest digest;
        auto sample = [&](Scene& s, int us) {
            const double age = us / 1e6;
            const auto f = s.at(age);
            digest.state(f);
            digest.text(arrival_label(f.arrival));
            ++states;
            if (f.arrival == Arrival::none) {
                auto image = painter.render(f, age);
                release::add(digest, image.get());
                ++images;
            }
        };
        Scene ambient(scenario("ambient", seed).value());
        check(ambient.route() == route, "wrong ambient route");
        for (int us : {0, end / 2, end - 1, end}) sample(ambient, us);
        const auto config = scenario("arrival", seed).value();
        Scene arrival(config);
        for (int us : {2129999, 2130000, 2746000, 3149999, 3150000, 3420000, 3769999, 3770000})
            sample(arrival, us);
        for (int us : {1330000, 2650000, 3500000}) {
            Scene interrupted(config);
            sample(interrupted, us);
            interrupted.skip_arrival();
            sample(interrupted, us);
        }
        check(digest.hex() == expected, "entry mismatch for seed " + std::to_string(seed));
    }
    check(still == 468 && stride == 330, "incomplete ambient coverage");
    std::cout << still << " resting and " << stride << " moving starts. "
              << states << " states and " << images << " room rasters matched\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
