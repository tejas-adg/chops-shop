#include "preview.hpp"
#include "pixels.hpp"

#include <sstream>
#include <vector>

namespace chops::corner {

bool parse(int argc, char** argv, Options& options) {
    std::vector<char*> sky_args{argv[0]};
    bool label = false;
    for (int i = 1; i < argc; ++i) {
        const std::string_view arg(argv[i]);
        if (arg == "--dev-case") {
            if (label || ++i >= argc || !scenario(argv[i], 0)) return false;
            options.label = argv[i];
            label = true;
        } else if (arg == "--dev-corner-seed") {
            if (options.corner_seed || ++i >= argc || !number(argv[i], options.corner_seed.emplace()))
                return false;
        } else {
            sky_args.push_back(argv[i]);
            if (arg != "--dev-control" && arg != "--print-world" && ++i < argc)
                sky_args.push_back(argv[i]);
        }
    }
    if (!parse_options(static_cast<int>(sky_args.size()), sky_args.data(), options)) return false;
    if (options.time_us && *options.time_us > last_test_us) return false;
    if (options.print_world && (label || options.corner_seed)) return false;
    if (options.control) options.time_us = 0;
    if (!options.corner_seed && (options.time_us || label)) options.corner_seed = 42;
    return true;
}

std::optional<Request> request(std::string_view text, const Options& options) {
    Request r{Request::Action::frame, options.label, options.corner_seed.value(), 0, {}};
    if (text == "reset" || text.substr(0, 6) == "reset ") {
        r.action = Request::Action::reset;
        if (text == "reset") return r;
        text.remove_prefix(6);
        const auto split = text.find(' ');
        r.label = text.substr(0, split);
        if (split == text.npos || !number(text.substr(split + 1), r.seed) || !scenario(r.label, r.seed))
            return {};
        return r;
    }
    if (text.substr(0, 6) != "frame ") return {};
    text.remove_prefix(6);
    const auto split = text.find(' ');
    if (!number(text.substr(0, split), r.us) || r.us < options.time_us.value() || r.us > last_test_us)
        return {};
    if (split == text.npos) return r;
    text.remove_prefix(split + 1);
    if (text.substr(0, 6) == "pulse ") {
        std::int64_t elapsed;
        if (!number(text.substr(6), elapsed) || elapsed > last_test_us) return {};
        r.effects.display_exit_age = elapsed / 1000000.;
    } else if (text.substr(0, 6) == "bands ") {
        std::istringstream levels{std::string(text.substr(6))};
        for (double& value : r.effects.spectrum)
            if (!(levels >> value) || !(value >= 0 && value <= 1)) return {};
        if (!(levels >> std::ws).eof()) return {};
    } else return {};
    return r;
}

Preview::Preview(const Options& options)
    : sky_(options.config), scene_(scenario(options.label, options.corner_seed.value()).value()) {
    effects_.entrance = options.label == "arrival";
}

void Preview::apply(const Request& r) {
    if (r.action == Request::Action::reset) scene_ = Scene(scenario(r.label, r.seed).value());
    effects_ = r.effects;
    effects_.entrance = r.label == "arrival";
}

void Preview::paint(cairo_t* cr, int w, int h, std::int64_t us, std::int64_t sky_us) {
    const double age = us / 1000000.;
    const auto frame = scene_.at(age);
    if (effects_.entrance && age < 1.65) {
        pixels::Brush{cr}.color(0x38233c);
        cairo_paint(cr);
        if (age > .18) {
            // Isolate the transparent stars without changing the Sky renderer.
            // XOR of two opaque bases clears the group, so its next paint is
            // the original star plane. Fade that plane alone over violet.
            cairo_push_group(cr);
            cairo_paint(cr);
            cairo_set_operator(cr, CAIRO_OPERATOR_XOR);
            sky_.paint(cr, w, h, sky_us);
            cairo_pop_group_to_source(cr);
            cairo_paint_with_alpha(cr, pixels::smooth((age - .18) / (1.65 - .18)));
        }
    } else {
        sky_.paint(cr, w, h, sky_us);
    }
    painter_.paint(cr, w, h, frame, age, effects_);
}

} // namespace chops::corner
