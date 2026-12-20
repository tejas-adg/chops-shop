#include "preview.hpp"
#include "release.hpp"

#include <algorithm>
#include <cmath>
#include <string>

using namespace chops::corner;
using release::check;

namespace {
Options config(std::initializer_list<std::string> args) {
    Options result;
    std::vector<char*> argv;
    for (const auto& arg : args) argv.push_back(const_cast<char*>(arg.c_str()));
    if (!parse(static_cast<int>(argv.size()), argv.data(), result)) throw std::invalid_argument("options");
    return result;
}
void reject(std::initializer_list<std::string> args) {
    try { config(args); }
    catch (const std::invalid_argument&) { return; }
    throw std::runtime_error("accepted invalid option");
}
void controls() {
    auto o = config({"corner","--dev-control","--dev-case","splash","--world","sky1-1729-160-145"});
    check(o.control && o.label == "splash" && o.corner_seed == 42 && o.config.seed == 1729, "wrong seeds");
    check(o.time_us == 0, "wrong origin");
    o.time_us = 1;
    for (auto s : {"frame 0", "frame -1", "frame 1000000000000", "frame 4 bands 0",
                   "reset 1000 42", "reset 1 4294967296", "reset 1, 42", "frame 9 pulse nan"})
        check(!request(s,o), "accepted invalid test request");
    check(request("reset",o)->us == 0 && request("reset room 12",o)->seed == 12, "reset");
    check(request("frame 1234 pulse 1",o)->effects.display_exit_age == .000001, "pulse");
    std::string bands = "frame 2 bands";
    for (int i = 0; i < 48; ++i) bands += " 0.5";
    check(request(bands,o)->effects.spectrum.back() == .5 && !request(bands + " 1",o), "bands");
    for (std::string value : {"-1", "4294967296", "", "abc"})
        reject({"corner","--dev-corner-seed",value});
    reject({"corner","--dev-time-us","604800000001"});
    reject({"corner","--dev-case","bad"});
    reject({"corner","--world","sky2-1-20-100"});
}

template<class Draw>
Surface image(int w, int h, Draw draw) {
    Surface s(cairo_image_surface_create(CAIRO_FORMAT_RGB24,w,h), cairo_surface_destroy);
    std::unique_ptr<cairo_t, decltype(&cairo_destroy)> cr(cairo_create(s.get()), cairo_destroy);
    draw(cr.get());
    check(cairo_status(cr.get()) == CAIRO_STATUS_SUCCESS, "draw failed");
    cairo_surface_flush(s.get());
    return s;
}

void isolation(const char* code, int w, int h) {
    auto o = config({"corner", "--world", code, "--dev-case","splash","--dev-control"});
    Preview preview(o);
    chops::Sky sky(o.config);
    auto sample = [&](std::int64_t t) {
        return image(w,h,[&](cairo_t* cr) { preview.paint(cr,w,h,t,t); });
    };
    auto first = sample(0);
    constexpr std::int64_t us = 6280000;
    auto corner = sample(us);
    auto plain = image(w,h,[&](cairo_t* cr) { sky.paint(cr,w,h,us); });
    auto reset = request("reset",o);
    preview.apply(*reset);
    auto second = sample(0);
    check(std::memcmp(cairo_image_surface_get_data(first.get()), cairo_image_surface_get_data(second.get()),
                      w*h*4) == 0, "inexact reset");
    int changes = 0;
    const double scale = std::min(w / 1920., h / 1072.);
    const double left = (w - 1920 * scale) / 2, bottom = (h + 1072 * scale) / 2;
    for (int y = 0; y < h; ++y) for (int x = 0; x < w; ++x) {
        const int offset = 4 * (y * w + x);
        if (std::memcmp(cairo_image_surface_get_data(corner.get()) + offset,
                        cairo_image_surface_get_data(plain.get()) + offset, 3) == 0) continue;
        ++changes;
        check(x >= int(left) && x < std::ceil(left + 1224 * scale)
              && y >= int(bottom - 160 * scale) && y < std::ceil(bottom), "room escaped its clip");
    }
    check(changes > 1000, "room absent");
}
} // namespace

int main() try {
    controls();
    for (auto code : {"sky1-classic-514929", "sky1-1729-160-145"}) {
        isolation(code, 1920, 1080);
        isolation(code, 1280, 720);
        isolation(code, 1440, 900);
        isolation(code, 2132, 1080);
    }
    std::cout << "8 world/viewport combinations and developer controls passed\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
