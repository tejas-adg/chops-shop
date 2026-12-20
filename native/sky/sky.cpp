#include "sky.hpp"
#include "star_random.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <stdexcept>
#include <utility>
#include <vector>

namespace chops {
namespace {

constexpr int width = 240 * 8;
constexpr int height = 67 * 16;
constexpr int pixel = 3;
constexpr int grid_w = (width + pixel - 1) / pixel;
constexpr int grid_h = (height + pixel - 1) / pixel;
constexpr int room_x = 153 * 8;
// The ten-row fade is part of the wall drawn above us. Leave sky behind it.
constexpr int room_y = height - (53 - 10) * pixel;
constexpr int hz = 6;
constexpr double tau = 6.283185307179586476925286766559;

constexpr unsigned violet = 0x38233c;
constexpr std::array<unsigned, 8> palette = {
    0x452d49, 0x523756, 0x624768, 0x83668c, 0xbca1ba, 0x573e60, 0x462d49, 0x493452
};

void color(cairo_t* cr, unsigned rgb, double alpha) {
    cairo_set_source_rgba(cr, (rgb >> 16) / 255., ((rgb >> 8) & 255) / 255.,
                          (rgb & 255) / 255., alpha);
}

void check(cairo_status_t status) {
    if (status != CAIRO_STATUS_SUCCESS) throw std::runtime_error(cairo_status_to_string(status));
}

struct Star {
    double x, y, drift_x, drift_y, period, phase;
    int size;
    double shape;
    double sway_x = .19, sway_y = .19;
};

std::array<Star, 224> originals() {
    detail::StarRandom rng(73140);
    constexpr int cutoffs[] = {27, 51, 75, 92};
    std::array<Star, 224> stars;
    for (auto& s : stars) {
        s.x = rng.uniform(.2, .8);
        s.y = rng.uniform(.2, .8);
        s.drift_x = rng.uniform(16, 48);
        s.drift_y = rng.uniform(19, 65);
        s.period = rng.uniform(1.25, 18);
        s.phase = rng.unit();
        const double roll = rng.unit() * 100;
        s.size = 1 + static_cast<int>(std::upper_bound(std::begin(cutoffs), std::end(cutoffs), roll) - cutoffs);
        s.shape = rng.uniform(.5, 2.5);
    }
    return stars;
}

double fraction(double x) { return x - std::floor(x); }

// Match round-to-nearest, ties-to-even in the release (not std::round).
int nearest(double x) { return static_cast<int>(std::nearbyint(x)); }

// Indexed SplitMix64 samples. These numeric lanes are part of sky1's format.
// Each star keeps the same traits when another star is added or removed.
enum class Lane : unsigned {
    density = 0, phase = 1, sway_x = 2, sway_y = 3, drift_x = 4, drift_y = 5,
    pulse = 6, shape = 7
};

std::uint64_t mix(std::uint64_t n) {
    n = (n ^ (n >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    n = (n ^ (n >> 27)) * UINT64_C(0x94d049bb133111eb);
    return n ^ (n >> 31);
}

struct Traits {
    std::uint64_t seed;
    int index;

    std::uint64_t bits(Lane lane) const {
        constexpr auto step = UINT64_C(0x9e3779b97f4a7c15);
        auto key = static_cast<std::uint64_t>(index) * 16 + static_cast<unsigned>(lane);
        return mix(mix(seed) + step * (1 + key));
    }
    double signed_unit(Lane lane) const {
        return static_cast<double>(bits(lane) >> 11) * 0x1p-52 - 1.;
    }
};

// The original template supplies correlated size and twinkle characteristics.
// Add small independent accents instead of assigning unrelated colors or noise.
void vary(Star& s, Traits traits, unsigned variation) {
    const double v = variation / 100.;
    const double spread = v <= 1 ? v : 1 + .35 * (v - 1);
    auto around = [spread](double center, double x) { return center + spread * (x - center); };
    auto limit = [](double x, double value) { return std::min({value, x, 1. - x}); };
    const double sway = .19 * std::min(v, 1.);
    s.sway_x = limit(s.x, sway * (1 + .12 * traits.signed_unit(Lane::sway_x)));
    s.sway_y = limit(s.y, sway * (1 + .12 * traits.signed_unit(Lane::sway_y)));
    s.phase = fraction(s.phase + .025 * traits.signed_unit(Lane::phase));
    s.drift_x = around(32., s.drift_x * (1 + .04 * traits.signed_unit(Lane::drift_x)));
    s.drift_y = around(42., s.drift_y * (1 + .04 * traits.signed_unit(Lane::drift_y)));
    s.period = std::max(1., around(9.625, s.period * (1 + .03 * traits.signed_unit(Lane::pulse))));
    s.shape = std::max(.35, around(1.5, s.shape + .08 * traits.signed_unit(Lane::shape)));
    s.size = std::clamp(nearest(3. + v * (s.size - 3)), 1, 5);
}

// Thin a fixed first field, then add a second field at higher densities.
// Ranking, rather than taking the first N slots, covers the whole canvas.
// At any density the surviving stars retain their original order and motion.
std::vector<bool> membership(SkyConfig config, int count) {
    const int wanted = (count * static_cast<int>(config.density) + 50) / 100;
    const int offset = wanted > count ? count : 0;
    std::vector<bool> include(offset + count, true);
    if (wanted != offset + count) {
        std::vector<std::pair<std::uint64_t, int>> order;
        order.reserve(count);
        for (int i = offset; i < offset + count; ++i)
            order.emplace_back(Traits{config.seed, i}.bits(Lane::density), i);
        std::sort(order.begin(), order.end());
        for (int k = wanted - offset; k < count; ++k) include[order[k].second] = false;
    }
    return include;
}

using Surface = std::unique_ptr<cairo_surface_t, decltype(&cairo_surface_destroy)>;
using Context = std::unique_ptr<cairo_t, decltype(&cairo_destroy)>;

} // namespace

struct Sky::Field {
    int cols, rows;
    std::vector<Star> stars;
    Surface frame{nullptr, cairo_surface_destroy};
    std::int64_t cached_tick{};

    explicit Field(SkyConfig config) {
        if (!config.valid()) throw std::invalid_argument("invalid Sky configuration");
        auto choices = originals();
        // Preserve the established base layout family in the low word.
        detail::StarRandom rng(static_cast<std::uint32_t>(config.seed));
        // 52x28 is the historical density reference. 78.5 rounds to 78.
        constexpr int area = 52 * 28;
        constexpr int sparse = std::min(36, area / 62);
        constexpr int dense = std::min(static_cast<int>(choices.size()), area / 7);
        const int reference = nearest(sparse + .30 * (dense - sparse));
        const int count = nearest(1.10 * reference * grid_w * grid_h / (138 * 146));
        cols = static_cast<int>(std::ceil(std::sqrt(double(count * grid_w) / grid_h)));
        rows = (count + cols - 1) / cols;
        const auto include = membership(config, count);
        stars.reserve(include.size());
        for (int i = 0; i < static_cast<int>(include.size()); ++i) {
            const auto index = i % choices.size();
            if (index == 0) {
                for (unsigned n = choices.size(); n > 1; --n)
                    std::swap(choices[n-1], choices[rng.below(n)]);
            }
            auto s = choices[index];
            s.phase = fraction(s.phase + rng.unit());
            if (!include[i]) continue;
            if (config.version == SkyConfig::Version::sky1)
                vary(s, Traits{config.seed, i}, config.variation);
            const int zone = static_cast<int>((i % count + .5) * cols * rows / count);
            s.x += zone % cols;
            s.y += zone / cols;
            stars.push_back(s);
        }
    }

    cairo_surface_t* at(std::int64_t tick) {
        if (frame && cached_tick == tick) return frame.get();

        Surface next(cairo_image_surface_create(CAIRO_FORMAT_ARGB32, grid_w, grid_h),
                     cairo_surface_destroy);
        Context cr(cairo_create(next.get()), cairo_destroy);
        cairo_set_antialias(cr.get(), CAIRO_ANTIALIAS_NONE);
        const double t = static_cast<double>(tick) / hz;
        std::array<std::vector<std::pair<int, int>>, palette.size()> dots;
        for (const auto& s : stars) {
            auto angle = [&](double period) { return tau * fraction(t / period + s.phase); };
            const double wave = .5 + .5 * std::cos(angle(s.period));
            if (wave <= .24) continue;
            const double pulse = std::pow((wave - .24) / .76, s.shape);
            const int level = std::min(s.size - 1, static_cast<int>(pulse * s.size));
            const int x = nearest((s.x + s.sway_x * std::sin(angle(s.drift_x))) * grid_w / cols);
            const int y = nearest((s.y + s.sway_y * std::cos(angle(s.drift_y))) * grid_h / rows);
            dots[level].emplace_back(x, y);
            if (level >= 3) {
                auto& halo = dots[level == 4 ? 5 : 6];
                halo.insert(halo.end(), {{x+1,y}, {x-1,y}, {x,y+1}, {x,y-1}});
            }
            if (level == 4 && pulse > .92) {
                dots[7].emplace_back(x, y+2);
                dots[7].emplace_back(x, y-2);
            }
        }
        // One fill per ink, including overlaps. Halos are below the centres.
        for (int ink : {7, 6, 5, 0, 1, 2, 3, 4}) {
            color(cr.get(), palette[ink], .70);
            for (auto [x, y] : dots[ink]) cairo_rectangle(cr.get(), x, y, 1, 1);
            cairo_fill(cr.get());
        }
        check(cairo_status(cr.get()));
        frame = std::move(next);
        cached_tick = tick;
        return frame.get();
    }
};

Sky::Sky(std::uint32_t seed) : Sky(SkyConfig{seed}) {}
Sky::Sky(SkyConfig config) { reset(config); }
Sky::~Sky() = default;
void Sky::reset(std::uint32_t seed) { reset(SkyConfig{seed}); }
void Sky::reset(SkyConfig config) { field_ = std::make_unique<Field>(config); }

std::int64_t Sky::tick_at(std::int64_t elapsed_us) {
    // The release rounds to a binary64 Unix timestamp before subtracting
    // the epoch. That ordering can move a distant tick boundary by one us.
    // Splitting first also avoids overflow for a full-range int64 input.
    constexpr std::int64_t million = 1000000;
    constexpr std::int64_t epoch_s = epoch_us / million;
    const double unix_s = static_cast<double>(elapsed_us / million + epoch_s)
                        + static_cast<double>(elapsed_us % million) / million;
    return static_cast<std::int64_t>((unix_s - epoch_s) * hz);
}

void Sky::paint(cairo_t* cr, int view_w, int view_h, std::int64_t elapsed_us) {
    if (view_w <= 0 || view_h <= 0) return;
    auto* surface = field_->at(tick_at(elapsed_us));
    const double scale = std::min(double(view_w) / width, double(view_h) / height);
    cairo_save(cr);
    color(cr, violet, 1.);
    cairo_paint(cr);
    cairo_translate(cr, (view_w - width * scale) * .5, (view_h - height * scale) * .5);
    cairo_scale(cr, scale, scale);
    cairo_rectangle(cr, 0, 0, width, room_y);
    cairo_rectangle(cr, room_x, room_y, width - room_x, height - room_y);
    cairo_clip(cr);
    cairo_scale(cr, pixel, pixel);
    cairo_set_source_surface(cr, surface, 0, 0);
    cairo_pattern_set_filter(cairo_get_source(cr), CAIRO_FILTER_NEAREST);
    cairo_paint(cr);
    cairo_restore(cr);
    check(cairo_status(cr));
}

} // namespace chops
