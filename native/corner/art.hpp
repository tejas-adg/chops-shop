#pragma once

#include "motion.hpp"

#include <cairo.h>
#include <array>
#include <memory>

namespace chops::corner {

using Surface = std::unique_ptr<cairo_surface_t, decltype(&cairo_surface_destroy)>;

struct Effects {
    std::array<double, 48> spectrum{};
    std::optional<double> display_exit_age;
    bool entrance = false;
};

// Transparent upper wall, opaque furnishings. All positions are in art pixels.
class Painter {
public:
    Painter();
    Surface render(const Frame& frame, double age, const Effects& effects = {}) const;
    void paint(cairo_t* cr, int w, int h, const Frame& frame, double age,
               const Effects& effects = {}) const;

private:
    Surface room_;
};

} // namespace chops::corner
