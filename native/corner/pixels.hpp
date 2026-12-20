#pragma once

#include "art.hpp"

#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <utility>

namespace chops::corner::pixels {

constexpr double pi = 3.14159265358979323846;
constexpr double tau = 2 * pi;
constexpr int display_x = 332, display_y = 8;

inline int snap(double n) { return static_cast<int>(std::nearbyint(n)); }

inline double smooth(double x) {
    x = std::clamp(x, 0., 1.);
    return x * x * (3 - 2 * x);
}

using Color = unsigned;
using Vertex = std::pair<double, double>;

struct Brush {
    cairo_t* cr;

    void color(Color ink, double alpha = 1) const;
    void rect(double x, double y, double w, double h, Color ink) const;
    void poly(Color ink, std::initializer_list<Vertex> points) const;
    void shadow(double x, int y, int w, bool deep = false) const;

    void room() const;
    void window(double age) const;
    void bed() const;
    void couch() const;
    void lamp_glow(int x, bool on) const;
    void lamp(int x, bool on) const;
    void bowl(int x, double age) const;
    void plant(int x, double age) const;
    void ball(double x, double y, double age) const;
    void splash(int x, double clock) const;
    void dog(const Frame& frame, double age, double lift = 0) const;

    void curtain(const Frame& frame, double age) const;
    void duck(int x, int y, const Frame& frame, double age) const;
    void radio(const Frame& frame, const Effects& effects) const;
    void rolled_rug(const Frame& frame) const;
    void paper(const Frame& frame) const;
    void cookie(const Frame& frame) const;
    void play_fx(const Frame& frame, double age) const;
    void mirror(const Frame& frame) const;

    void display() const;
    void signal(const std::array<double, 48>& bands, bool awake) const;
    void pulse(double age) const;
};

} // namespace chops::corner::pixels
