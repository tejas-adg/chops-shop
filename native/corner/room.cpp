#include "pixels.hpp"

namespace chops::corner::pixels {

void Brush::color(Color ink, double alpha) const {
    cairo_set_source_rgba(cr, (ink >> 16) / 255., ((ink >> 8) & 255) / 255.,
                          (ink & 255) / 255., alpha);
}

void Brush::rect(double x, double y, double w, double h, Color ink) const {
    if (w <= 0 || h <= 0) return;
    color(ink);
    cairo_rectangle(cr, snap(x), snap(y), snap(w), snap(h));
    cairo_fill(cr);
}

void Brush::poly(Color ink, std::initializer_list<Vertex> points) const {
    color(ink);
    for (auto [x, y] : points) cairo_line_to(cr, x, y);
    cairo_close_path(cr);
    cairo_fill(cr);
}

void Brush::shadow(double x, int y, int w, bool deep) const {
    rect(x-w/2+2, y-1, w-4, 3, deep ? 0x170f20 : 0x22172b);
    rect(x-w/2, y, w, 1, deep ? 0x21152a : 0x27192e);
}

void Brush::room() const {
    struct Stripe { int top, h; Color ink; };
    constexpr Stripe bands[] = {
        {0, 3, 0x38233c}, {3, 5, 0x302039}, {8, 8, 0x2b1d34}, {16, 8, 0x271b30},
        {24, 6, 0x23182c}, {30, 1, 0x392642}, {31, 9, 0x26182e}, {40, 1, 0x352340},
        {41, 2, 0x1d1226}, {43, 3, 0x38273d}, {46, 7, 0x312136}
    };
    // Only the wall fades into the sky. The radio antenna, window, etc.
    // retain their own opaque pixels in the first ten rows.
    for (auto [top, h, c] : bands) {
        const int end = top + h;
        for (int y = top; y < std::min(end, 10); ++y) {
            color(c, smooth((y - 1) / 8.));
            cairo_rectangle(cr, 0, y, width, 1);
            cairo_fill(cr);
        }
        const int start = std::max(top, 10);
        rect(0, start, width, end-start, c);
    }
    for (int x = 4; x < width; x += 16) {
        rect(x, 34, 1, 5, 0x2d1e35);
        rect(x+1, 34, 1, 1, 0x26182e);
    }
    for (int x = -25; x < width + 13; x += 14) {
        const int dx = static_cast<int>(std::floor((x - 204) / 36.));
        poly(0x291b32, {{x, 43}, {x+1, 43}, {x+dx+2, 53}, {x+dx, 53}});
    }
    rect(0, 47, width, 1, 0x3b2a42);
    rect(0, 51, width, 1, 0x35253a);
    for (int x = 3; x < width; x += 13) {
        rect(x, 44+(x/13)%7, 3+(x/13)%4, 1, 0x422e46);
    }

    // Rug, gallery shelf, books, painting, clock, radio and mirror.
    poly(0x44293f, {{77, 44}, {175, 44}, {182, 51}, {69, 51}});
    rect(74, 46, 104, 1, 0x624050);
    rect(71, 49, 109, 1, 0x654351);
    rect(77, 50, 97, 1, 0x51354a);
    for (int x = 76; x < 175; x += 5) {
        rect(x, 51, 2, 1, 0x624557);
    }
    rect(166, 28, 39, 2, 0x55354f);
    rect(168, 30, 3, 2, 0x36243e);
    rect(199, 30, 3, 2, 0x36243e);
    struct Book { int x, y, w; Color ink; };
    constexpr Book books[] = {
        {167,22,2,0x704653}, {170,21,3,0x6c557d}, {174,24,2,0x8c595c}, {177,20,2,0x6a476e},
        {180,21,3,0x795347}, {184,24,2,0x53436e}, {188,23,3,0x714374}, {192,24,2,0x8c626c}
    };
    for (auto [x, y, sz, c] : books) {
        rect(x, y, sz, 28-y, c);
        rect(x, y+2, sz, 1, 0xa47c78);
    }
    rect(198, 24, 4, 4, 0x624958);
    rect(199, 23, 2, 1, 0x94737f);
    rect(110, 8, 21, 12, 0x593950);
    rect(111, 9, 19, 10, 0x37223a);
    rect(112, 10, 17, 8, 0x514166);
    poly(0x2e253f, {{112, 17}, {117, 12}, {121, 16}, {125, 13}, {129, 16}, {129, 18}, {112, 18}});
    rect(114, 11, 1, 1, 0xe1a288);
    poly(0x58405c, {{216, 7}, {223, 7}, {225, 9}, {225, 15}, {223, 17}, {216, 17}, {214, 15},
        {214, 9}});
    rect(216, 9, 7, 6, 0x33283e);
    rect(219, 10, 1, 4, 0xbf8c79);
    rect(220, 13, 2, 1, 0xbf8c79);
    display();
    poly(0x5b405b, {{258, 11}, {268, 11}, {271, 14}, {271, 21}, {268, 24}, {258, 24}, {255, 21},
        {255, 14}});
    poly(0x352940, {{259, 12}, {267, 12}, {270, 15}, {270, 20}, {267, 23}, {259, 23}, {256, 20},
        {256, 15}});
    poly(0x463953, {{259, 14}, {267, 14}, {269, 16}, {269, 20}, {267, 22}, {259, 22}, {257, 20},
        {257, 16}});
    poly(0x55445e, {{258, 19}, {265, 13}, {267, 13}, {258, 22}});
    rect(259, 12, 7, 1, 0x76546d);
}

void Brush::window(double age) const {
    constexpr int x = 7;
    rect(x, 4, 31, 31, 0x191222);
    rect(x+1, 4, 28, 30, 0x67435a);
    rect(x+2, 5, 26, 28, 0xa26975);
    rect(x+3, 6, 24, 26, 0x463157);
    struct Stripe { int y, h; Color ink; };
    constexpr Stripe sunset[] = {
        {7,4,0x47406d}, {11,4,0x655080}, {15,4,0x955979},
        {19,4,0xbe6878}, {23,2,0xcf857e}, {25,5,0x725774}
    };
    for (auto [y, h, c] : sunset) rect(x + 4, y, 22, h, c);
    rect(x+7, 9, 1, 1, 0xefc4a8);
    rect(x+23, 12, 1, 1, std::sin(age*.8)>.0 ? 0xe8a8aa : 0xc383ab);
    rect(x+16, 11, 4, 3, 0xe4a98c);
    rect(x+17, 10, 2, 5, 0xe4a98c);
    rect(x+18, 10, 2, 2, 0x655080);
    constexpr int skyline[][3] = {{4,26,2}, {6,23,2}, {8,27,3}, {11,25,2}, {14,27,2},
                                  {16,24,4}, {20,27,2}, {22,25,2}, {24,22,2}};
    for (const auto& [a, b, c] : skyline) {
        rect(x + a, b, c, 30 - b, 0x4d3a59);
        if (b < 26) rect(x + a + 1, b + 1, 1, 1, 0xd88e89);
    }
    const int wind = std::sin(age * .8) > .68;
    poly(0x332440, {{x+7, 30}, {x+9, 30}, {x+11, 21}, {x+10, 20}, {x+9, 26}});
    poly(0x332440, {{x+11, 20}, {x+7, 18}, {x+4, 20}, {x+9, 20}, {x+5, 23}, {x+9, 22},
        {x+11, 21}, {x+13, 23}, {x+15+wind, 23}, {x+12, 20}, {x+16+wind, 19},
        {x+13, 18}});
    rect(x+14, 6, 2, 26, 0x714b66);
    rect(x+3, 19, 24, 1, 0x714b66);
    rect(x, 32, 30, 2, 0x9c6675);
    rect(x-1, 34, 32, 1, 0x583f57);
    poly(0x3e293e, {{x+5, 35}, {x+17, 35}, {x+34, 45}, {x+4, 45}});
    rect(x+7, 44, 23, 1, 0x513648);
}

void Brush::bed() const {
    shadow(50, 47, 35);
    poly(0x25182a, {{32, 43}, {35, 39}, {40, 37}, {58, 37}, {65, 39}, {68, 43}, {65, 47},
        {35, 47}});
    poly(0x845776, {{34, 41}, {39, 37}, {60, 37}, {66, 42}, {65, 45}, {36, 45}});
    poly(0x563d5d, {{37, 41}, {42, 39}, {59, 39}, {64, 43}, {62, 45}, {39, 45}});
    rect(37, 44, 27, 2, 0xad7585);
    rect(40, 45, 21, 1, 0xc18d98);
    rect(46, 42, 4, 1, 0x664968);
    rect(56, 42, 3, 1, 0x6c4d6f);
    rect(38, 40, 1, 2, 0xc394a4);
    rect(63, 41, 1, 1, 0xba8791);
}

void Brush::couch() const {
    shadow(122, 47, 51);
    rect(99, 45, 4, 2, 0x523245);
    rect(140, 45, 4, 2, 0x523245);
    poly(0x4e3051, {{101, 36}, {102, 29}, {106, 26}, {137, 26}, {142, 29}, {144, 36}, {145, 43},
        {141, 45}, {101, 45}, {97, 42}, {97, 36}});
    poly(0x915b79, {{103, 34}, {104, 29}, {107, 27}, {136, 27}, {140, 29}, {141, 35}, {137, 36},
        {105, 36}});
    poly(0x774c6b, {{104, 35}, {106, 30}, {109, 29}, {119, 29}, {121, 31}, {122, 29}, {134, 29},
        {138, 31}, {139, 35}});
    rect(121, 31, 1, 5, 0x6b4261);
    for (int x : {111, 133}) rect(x, 32, 1, 1, 0xa57188);
    poly(0xa46982, {{102, 37}, {105, 34}, {135, 34}, {140, 36}, {141, 40}, {101, 40}});
    rect(104, 36, 16, 2, 0xb87b90);
    rect(123, 36, 13, 2, 0xad718b);
    rect(103, 40, 38, 3, 0x774761);
    rect(103, 43, 38, 1, 0x986776);
    for (int ax : {97, 138}) {
        poly(0x8b5570, {{ax, 35}, {ax+5, 34}, {ax+8, 36}, {ax+8, 42}, {ax+6, 44}, {ax, 43}});
        rect(ax+1, 35, 4, 1, 0xba8293);
        rect(ax+1, 40, 1, 3, 0x754761);
    }
    poly(0xd59872, {{106, 31}, {109, 30}, {113, 31}, {114, 35}, {111, 37}, {106, 35}});
    rect(108, 31, 3, 1, 0xefb686);
    rect(111, 34, 2, 1, 0xa86d68);
    poly(0x64487d, {{132, 32}, {136, 32}, {138, 34}, {140, 38}, {138, 42}, {135, 42}, {137, 38}});
    rect(135, 34, 2, 1, 0xa979a6);
    rect(136, 39, 3, 1, 0x9a6aa2);
}

void Brush::lamp_glow(int x, bool on) const {
    if (!on) return;
    struct Wash { int offset; Color ink; double alpha; };
    constexpr Wash light[] = {{19,0xbb668d,.065}, {14,0xec8f81,.073}, {9,0xffbc7b,.075}};
    for (auto [off, ink, alpha] : light) {
        color(ink, alpha);
        cairo_move_to(cr, x - 5, 18);
        cairo_line_to(cr, x + 5, 18);
        cairo_line_to(cr, x + off, 42);
        cairo_line_to(cr, x + off - 2, 47);
        cairo_line_to(cr, x - off + 2, 47);
        cairo_line_to(cr, x - off, 42);
        cairo_close_path(cr);
        cairo_fill(cr);
    }
}

void Brush::lamp(int x, bool on) const {
    shadow(x, 47, 18);
    rect(x-6, 44, 12, 2, 0x775365);
    rect(x-5, 44, 10, 1, 0xa87676);
    rect(x, 20, 1, 25, on ? 0xad7a78 : 0x805967);
    rect(x+1, 22, 1, 22, 0x523745);
    poly(on ? 0xc58979 : 0x644962, {{x-4, 13}, {x+5, 13}, {x+8, 21}, {x+7, 23}, {x-7, 23}, {x-8, 21}});
    poly(on ? 0xe9af84 : 0x8b697f, {{x-3, 14}, {x+4, 14}, {x+6, 20}, {x+5, 22}, {x-5, 22}, {x-6, 20}});
    rect(x-3, 15, 4, 4, on ? 0xffd19c : 0x9d7387);
    rect(x-6, 22, 13, 1, on ? 0xffd4aa : 0xad8291);
    rect(x-3, 24, 7, 1, on ? 0xcea58b : 0x51394e);
    rect(x+5, 23, 1, 4, 0x806170);
    rect(x+5, 26, 1, 1, on ? 0xdbac83 : 0xad8291);
}

void Brush::bowl(int x, double age) const {
    shadow(x, 47, 18);
    poly(0x725379, {{x-8, 40}, {x-6, 38}, {x+6, 38}, {x+8, 40}, {x+6, 45}, {x+3, 46}, {x-4, 46},
        {x-6, 44}});
    poly(0xbb91ac, {{x-7, 40}, {x-5, 39}, {x+5, 39}, {x+7, 40}, {x+5, 42}, {x-5, 42}});
    rect(x-5, 40, 11, 1, 0x6276a4);
    rect(x-3+static_cast<std::int64_t>(age*2)%4, 40, 2, 1, 0xd4b1cd);
    rect(x-4, 43, 7, 1, 0x957594);
    rect(x-4, 45, 8, 1, 0xa6869d);
}

void Brush::plant(int x, double age) const {
    shadow(x, 47, 14);
    poly(0x875667, {{x-6, 37}, {x+6, 37}, {x+5, 43}, {x+3, 46}, {x-3, 46}, {x-5, 43}});
    rect(x-6, 36, 13, 2, 0xb07781);
    rect(x-4, 39, 2, 5, 0xb6787b);
    rect(x+2, 40, 2, 4, 0x654354);
    rect(x-3, 45, 7, 1, 0xa87a83);
    const int sway = snap(std::sin(age * 1.6));
    poly(0x6e875e, {{x-1, 36}, {x+1, 36}, {x+2+sway, 26}, {x+sway, 26}});
    poly(0x749372, {{x, 34}, {x-4, 30}, {x-7, 30}, {x-6, 33}, {x-3, 35}});
    poly(0x879c71, {{x+1, 34}, {x+4, 30}, {x+7, 29}, {x+7, 32}, {x+4, 34}});
    const int u = x + 1 + sway;
    rect(u-1, 22, 3, 7, 0xdb7e97);
    rect(u-3, 24, 7, 3, 0xdc7899);
    rect(u-2, 23, 2, 2, 0xf29eb2);
    rect(u+1, 26, 2, 2, 0xa95181);
    rect(u, 25, 1, 1, 0xffd4a2);
    for (int i = 0; i < 3; ++i) {
        const double t = age * (1.75 + .41 * i) + i * 2.08;
        const int fx = x + snap((6 + 3 * i) * std::cos(t));
        const int fy = 24 + snap((3 + 2 * i) * std::sin(t + i));
        rect(fx, fy, 1, 1, 0xcaa9a9);
        if (static_cast<std::int64_t>(age * 11 + i) % 3 == 0)
            rect(fx - 1, fy, 1, 1, 0x786780);
    }
}

void Brush::ball(double x, double y, double) const {
    poly(0xdc789a, {{x-1, y-2}, {x+2, y-2}, {x+3, y}, {x+2, y+2}, {x-1, y+2}, {x-2, y}});
    rect(x-1, y-1, 2, 1, 0xffc3aa);
    rect(x, y+1, 2, 1, 0xa94a78);
}

void Brush::splash(int x, double clock) const {
    if (clock < 0 || clock >= 1.35) return;
    constexpr int velocity[][2] = {{-8,-14}, {-5,-22}, {-2,-15}, {1,-26},
                                   {4,-21}, {9,-13}, {14,-11}};
    constexpr Color water[] = {0xbfd9e6, 0x8c9bc6, 0xf4d4dc};
    for (int i = 0; i < 7; ++i) {
        const double t = clock - i * .014;
        if (t < 0) continue;
        const auto& [vx, vy] = velocity[i];
        const double yy = 39 + t * vy + 21 * t * t;
        if (yy <= 41) rect(x + t * vx, yy, 1 + (i % 3 == 0 && t < .55), 1, water[i % 3]);
    }
    const int a = static_cast<int>(clock * 8);
    if (a < 9) {
        rect(x-a, 40, 1, 1, 0xe8c3d9);
        rect(x+a, 41, 1, 1, 0xc59fbb);
    }
}

} // namespace chops::corner::pixels
