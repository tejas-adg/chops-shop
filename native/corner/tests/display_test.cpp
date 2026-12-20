#include "compare.hpp"

using namespace chops::corner;
using release::check;

namespace {
std::array<double, 48> levels(int i) {
    std::array<double, 48> bands{};
    if (i < 2) return bands;
    if (i < 98) bands[(i - 2) / 2] = i % 2 == 0 ? .034 : 1.;
    else if (i < 114) bands.fill((i - 98) / 15.);
    else for (int j = 0; j < 48; ++j) bands[j] = ((i * 17 + j * 11) % 101) / 100.;
    return bands;
}
}

int main(int argc, char** argv) try {
    check(argc == 2, "expected display fixture");
    std::ifstream fixture(argv[1]);
    std::string line;
    std::getline(fixture, line);
    Painter painter;
    for (auto name : {"quiet", "music", "pulse"}) {
        std::string label, expected;
        check(bool(fixture >> label >> expected) && label == name, "invalid display entry");
        Scene scene(scenario("102,102", 42).value());
        release::Digest digest;
        for (int i = 0; i < 256; ++i) {
            const double age = i / 25. + 14;
            Effects effects;
            if (label == "music") effects.spectrum = levels(i);
            if (label == "pulse") effects.display_exit_age = i / 100.;
            auto s = painter.render(scene.at(age), age, effects);
            release::add(digest, s.get());
        }
        check(digest.hex() == expected, "display mismatch in " + label);
    }
    std::cout << "768 matched silent, synthetic spectrum and exit pulse rasters\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
