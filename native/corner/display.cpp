#include "pixels.hpp"

#include <vector>

namespace chops::corner::pixels {
namespace {
constexpr int cx = display_x + 12, cy = display_y + 8;
constexpr Color dark = 0x1c152a, amber = 0xf8cb90;
constexpr Color tints[] = {amber, 0xf1b082, 0xeea1a0, 0xd88cb8, 0xb680ce, 0xad87d9, 0xd99bd2, 0xf6baa6};

struct Sample {
    int dx, dy;
    double distance;
    int sector;
    double bell;
};

const std::vector<Sample>& samples() {
    static const std::vector<Sample> points = [] {
        std::vector<Sample> result;
        for (int x = -7; x <= 7; ++x) {
            for (int y = -7; y <= 7; ++y) {
                const double radius = std::hypot(x, y);
                if (radius == 0 || radius > 7) continue;
                double angle = std::fmod(std::atan2(y, x) + tau / 4 + tau / 16, tau);
                if (angle < 0) angle += tau;
                const double phase = angle / (tau / 8);
                const int sector = static_cast<int>(phase);
                const double bell = .5 - .5 * std::cos(tau * (phase - sector));
                result.push_back({x, y, radius, sector, bell});
            }
        }
        return result;
    }();
    return points;
}

void glass(cairo_t* cr) {
    cairo_save(cr);
    cairo_rectangle(cr, display_x + 2, display_y + 1, 21, 15);
    cairo_clip(cr);
}

void pixel(cairo_t* cr, int dx, int dy, Color ink, double strength) {
    auto channel = [=](int shift) {
        const double a = ((dark >> shift) & 255) / 255.;
        const double b = ((ink >> shift) & 255) / 255.;
        return a + (b - a) * strength;
    };
    cairo_set_source_rgb(cr, channel(16), channel(8), channel(0));
    cairo_rectangle(cr, cx + dx, cy + dy, 1, 1);
    cairo_fill(cr);
}
} // namespace

void Brush::display() const {
    constexpr int x = display_x, y = display_y, shelf_x = x - 2, shelf_width = 34;
    rect(shelf_x, 27, shelf_width, 2, 0x593955);
    rect(shelf_x+1, 27, shelf_width-2, 1, 0x8d606d);
    rect(shelf_x+3, 29, 3, 2, 0x442b46);
    rect(shelf_x+shelf_width-6, 29, 3, 2, 0x442b46);
    rect(x+4, 24, 5, 3, 0x654960);
    rect(x+22, 24, 5, 3, 0x654960);
    poly(0xac86a1, {{x+23, y+1}, {x+24, y+1}, {x+29, y-4}, {x+29, y-6}, {x+28, y-6}, {x+28, y-4}});
    rect(x+28, y-6, 2, 1, 0xe8b99a);
    auto shell = [this](int x, int y, int w, int h, Color ink) {
        poly(ink, {{x+2,y}, {x+w-2,y}, {x+w-1,y+1}, {x+w,y+3},
                   {x+w,y+h-3}, {x+w-1,y+h-1}, {x+w-2,y+h}, {x+2,y+h},
                   {x+1,y+h-1}, {x,y+h-3}, {x,y+3}, {x+1,y+1}});
    };
    shell(x + 1, y + 1, 30, 17, 0x171022);
    shell(x, y, 30, 17, 0x806279);
    shell(x + 1, y + 1, 28, 15, dark);
    rect(x+3, y, 19, 1, 0xb88b99);
    rect(x+4, y+1, 17, 1, 0x37243d);
    rect(x+23, y+4, 1, 9, 0x302239);
    for (int dy : {5, 7, 9, 11}) rect(x + 25, y + dy, 2, 1, 0x59425e);
}

// Pure display input. Nothing here opens audio devices or desktop services.
void Brush::signal(const std::array<double, 48>& bands, bool awake) const {
    std::array<double, 8> levels;
    for (int i = 0; i < 8; ++i) {
        const auto first = bands.begin() + i * 6;
        const auto peak = *std::max_element(first, first + 6);
        levels[i] = std::pow(std::clamp((peak - .035) / .965, 0., 1.), .62);
    }
    const double energy = *std::max_element(levels.begin(), levels.end());
    if (energy * 3 < 1) pixel(cr, 0, 0, amber, 1 - energy * 3);
    if (energy) {
        const double base = 1 + 2.6 * energy;
        glass(cr);
        for (const auto& p : samples()) {
            const double radius = base + 3.4 * levels[p.sector] * p.bell;
            const double strength = std::min({1., energy * 3.5, std::max(0., 1.17 - std::abs(p.distance - radius))});
            if (strength >= .04) pixel(cr, p.dx, p.dy, tints[p.sector], strength);
        }
        cairo_restore(cr);
    }
    rect(display_x + 25, display_y + 13, 1, 1, awake || energy > .08 ? 0xa8e6a4 : 0x70bb88);
}

void Brush::pulse(double age) const {
    rect(display_x + 25, display_y + 13, 1, 1, 0xf27478);
    constexpr double duration = 1.45;
    if (age >= duration) return;
    const double outer = .5 + 6.5 * smooth(age / .78);
    const double inner = 6.76 * smooth((age - .16) / 1.16);
    const double fade = 1 - smooth((age - .94) / (duration - .94));
    auto draw = [&](int dx, int dy, double distance) {
        const double coverage = std::min({1., outer + .5 - distance, distance + .7 - inner});
        if (coverage <= 0) return;
        color(amber, coverage * fade);
        cairo_rectangle(cr, cx + dx, cy + dy, 1, 1);
        cairo_fill(cr);
    };
    glass(cr);
    draw(0, 0, 0);
    for (const auto& p : samples()) draw(p.dx, p.dy, p.distance);
    cairo_restore(cr);
}

} // namespace chops::corner::pixels
