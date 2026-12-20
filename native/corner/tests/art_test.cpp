#include "compare.hpp"

using namespace chops::corner;
using release::check;

namespace {
void seam(const Painter& painter) {
    auto image = painter.render(Frame{}, 0);
    check(cairo_image_surface_get_width(image.get()) == width &&
          cairo_image_surface_get_height(image.get()) == height, "room size changed");
    const auto* data = cairo_image_surface_get_data(image.get());
    auto alpha = [=](int x, int y) {
        guint32 pixel;
        std::memcpy(&pixel, data + (y * width + x) * 4, sizeof pixel);
        return pixel >> 24;
    };
    check(alpha(0, 0) == 0 && alpha(0, 1) == 0 && alpha(0, 9) == 255,
          "wall must start transparent and become opaque");
    for (int y = 2; y < 10; ++y)
        check(alpha(0, y) > alpha(0, y - 1), "wall must fade monotonically");
    check(alpha(360, 2) == 255 && alpha(10, 5) == 255, "foreground cannot inherit wall opacity");
}

bool quick(const release::Case& c) {
    if (c.name == "nap" || c.name == "splash" || c.name == "revisits") return true;
    if (c.name.size() != 4 || c.name[0] != 'r' || c.name == "room") return false;
    const int id = std::stoi(c.control), activity = (id / exit_count) % activity_count;
    return id / (activity_count * exit_count) == activity % approach_count &&
           id % exit_count == (activity + 1) % exit_count;
}
} // namespace

int main(int argc, char** argv) try {
    const std::string_view mode = argc == 3 ? argv[2] : "";
    const bool history = mode == "--history";
    check(argc == 2 || (argc == 3 && (mode == "--full" || mode == "--probes" || history)),
          "usage: corner-art-test release.tsv [--full | --probes | --history]");
    const Painter painter;
    seam(painter);
    int cases = 0, frames = 0, extra = 0;
    auto compare = [&](const release::Case& c) {
        if (argc == 2 && !quick(c)) return;
        auto config = scenario(c.control, c.seed);
        check(config.has_value(), "unsupported input");
        Scene scene(*config);
        const bool probes = !c.probes.empty();
        if (history) check(probes == (cases % 2 == 1), "expected alternating regular and boundary rows");
        else check(probes == (mode == "--probes"), "wrong fixture type");
        release::Digest pixels, states;
        for (int i = 0; i < c.samples; ++i) {
            const double age = (probes ? c.probes.at(i) : i * 40000LL) / 1000000.;
            const auto frame = scene.at(age);
            states.state(frame);
            auto image = painter.render(frame, age);
            release::add(pixels, image.get());
        }
        check(states.hex() == c.states, "motion mismatch");
        check(pixels.hex() == c.pixels, "ARGB mismatch " + pixels.hex());
        if (probes) extra += c.samples;
        frames += c.samples;
        ++cases;
    };
    if (history) {
        release::records(argv[1], 26, compare);
        check(frames - extra == 29805 && extra == 4305, "incomplete history sampling");
    } else {
        release::each(argv[1], compare);
        check(cases == (argc == 2 ? 28 : 928), "case selection changed");
        check(frames == (argc == 2 ? 36275 : mode == "--probes" ? 92593 : 720847), "incomplete sampling");
    }
    std::cout << "Exact release ARGB32 across " << frames << " frames in " << cases << " traces\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
