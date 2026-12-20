#include "pixels.hpp"

#include <stdexcept>

namespace chops::corner {
namespace {
using namespace pixels;
using Context = std::unique_ptr<cairo_t, decltype(&cairo_destroy)>;

void check(cairo_status_t status) {
    if (status != CAIRO_STATUS_SUCCESS) throw std::runtime_error(cairo_status_to_string(status));
}

Surface canvas() {
    Surface surface(cairo_image_surface_create(CAIRO_FORMAT_ARGB32, width, height), cairo_surface_destroy);
    check(cairo_surface_status(surface.get()));
    return surface;
}

Context context(cairo_surface_t* surface) {
    Context cr(cairo_create(surface), cairo_destroy);
    check(cairo_status(cr.get()));
    cairo_set_antialias(cr.get(), CAIRO_ANTIALIAS_NONE);
    return cr;
}

void shade(cairo_t* cr, double amount, bool arriving, double scale, double cx, double cy) {
    if (!arriving) {
        cairo_set_source_rgba(cr, 0, 0, 0, amount);
    } else {
        const double strength = smooth((cy / scale + 51) / 75);
        const double inner = amount * (1 - .92 * strength);
        auto* glow = cairo_pattern_create_radial(cx, cy, 0., cx, cy, 132 * scale);
        constexpr double stops[][2] = {{0,0}, {.28,0}, {.47,.14}, {.66,.50}, {.85,.89}, {1,1}};
        for (const auto& [stop, blend] : stops)
            cairo_pattern_add_color_stop_rgba(glow, stop, 0, 0, 0, inner + (amount - inner) * blend);
        cairo_set_source(cr, glow);
        cairo_pattern_destroy(glow);
    }
    cairo_paint(cr);
}
} // namespace

Painter::Painter() : room_(canvas()) {
    auto cr = context(room_.get());
    Brush{cr.get()}.room();
    check(cairo_status(cr.get()));
    cairo_surface_flush(room_.get());
}

Surface Painter::render(const Frame& f, double age, const Effects& effects) const {
    auto surface = canvas();
    auto cr = context(surface.get());
    cairo_set_source_surface(cr.get(), room_.get(), 0, 0);
    cairo_paint(cr.get());
    const Brush brush{cr.get()};
    const auto& room = f.room;
    const int lamp = snap(room.lamp), bowl = snap(room.bowl);

    brush.lamp_glow(lamp, room.lamp_on);
    brush.window(age);
    brush.curtain(f, age);
    brush.bed();
    brush.couch();
    brush.rolled_rug(f);
    brush.paper(f);
    brush.cookie(f);
    if (!effects.display_exit_age) brush.radio(f, effects);
    brush.mirror(f);
    brush.duck(177, 44, f, age);
    brush.lamp(lamp, room.lamp_on);
    brush.plant(snap(room.plant), age);
    brush.bowl(bowl, age);
    if (room.ball) {
        brush.shadow(room.ball->x, 46, 5);
        brush.ball(room.ball->x, room.ball->y, age);
    }
    if (f.arrival == Arrival::none) {
        brush.dog(f, age);
        brush.play_fx(f, age);
    } else if (f.arrival == Arrival::land) {
        brush.shadow(snap(f.x), 47, 30);
    }
    if (f.splash) brush.splash(bowl, *f.splash);
    if (effects.display_exit_age) brush.pulse(*effects.display_exit_age);
    check(cairo_status(cr.get()));
    cairo_surface_flush(surface.get());
    return surface;
}

void Painter::paint(cairo_t* cr, int w, int h, const Frame& f, double age,
                    const Effects& effects) const {
    if (w <= 0 || h <= 0) return;
    constexpr int logical_w = 1920, logical_h = 1072, pixel = 3;
    constexpr int origin = logical_h - pixel * height;
    const double scale = std::min(double(w) / logical_w, double(h) / logical_h);
    const double left = (w - logical_w * scale) / 2;
    const double offset = (h - logical_h * scale) / 2;
    const double top = offset + origin * scale;
    const double step = pixel * scale;
    const double opacity = effects.entrance ? smooth((age - 1.73) / (3.10 - 1.73)) : 1.;
    const double dim = effects.entrance ? .91 * smooth((age - 1.68) / (2.06 - 1.68))
        * (1 - smooth((age - drop_at) / (arrival_end + .53 - drop_at))) : 0;
    cairo_save(cr);
    if (opacity > 0) {
        auto image = render(f, age, effects);
        cairo_save(cr);
        if (!dim && opacity == 1) {
            cairo_translate(cr, left, offset);
            cairo_scale(cr, scale, scale);
            cairo_rectangle(cr, 0, origin - 1, width * pixel, height * pixel + 1);
            cairo_clip(cr);
            cairo_translate(cr, 0, origin);
            cairo_scale(cr, pixel, pixel);
        } else {
            cairo_translate(cr, left, top);
            cairo_scale(cr, step, step);
        }
        cairo_set_source_surface(cr, image.get(), 0, 0);
        cairo_pattern_set_filter(cairo_get_source(cr), CAIRO_FILTER_NEAREST);
        cairo_paint_with_alpha(cr, opacity);
        cairo_restore(cr);
    }

    // During the drop, the sprite and its light cross the room boundary.
    const bool arriving = f.arrival == Arrival::drop || f.arrival == Arrival::land;
    const double lift = (top / step + floor_y + 9) * (1 - f.fall_progress);
    if (dim > 0) {
        const double cx = left + snap(f.x) * step;
        const double cy = top + (floor_y - snap(lift) - 12) * step;
        shade(cr, dim, arriving, scale, cx, cy);
    }
    if (arriving) {
        cairo_translate(cr, left, top);
        cairo_scale(cr, step, step);
        Brush{cr}.dog(f, age, lift);
    }
    cairo_restore(cr);
    check(cairo_status(cr));
}

} // namespace chops::corner
