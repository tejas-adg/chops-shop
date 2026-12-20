#include "pixels.hpp"

namespace chops::corner::pixels {
namespace {
bool starts(std::string_view s, std::string_view prefix) { return s.substr(0, prefix.size()) == prefix; }
bool has(std::string_view s, std::string_view word) { return s.find(word) != std::string_view::npos; }
}

void Brush::curtain(const Frame& frame, double age) const {
    const auto detail = frame.detail;
    const double phase = frame.phase;
    const bool pulling = detail == "shade: pulling";
    if (!frame.room.curtain_open || pulling) {
        // Reconstruct the old position across the persistent state change.
        const bool was_open = frame.room.curtain_open != (phase >= .6);
        const double f = smooth(phase);
        const int drop = pulling ? 3 + snap(20 * (was_open ? f : 1 - f)) : 23;
        rect(10, 6, 24, drop, 0x694861);
        for (int yy = 8; yy < 6 + drop; yy += 3) rect(11, yy, 22, 1, 0x886177);
        rect(10, 5+drop, 24, 1, 0xab7e86);
        rect(32, 6+drop, 1, 6, 0xad8592);
        rect(31, 12+drop, 2, 1, 0xcc9a98);
    } else if (starts(detail, "window:") || starts(detail, "rain:")) {
        const auto tick = static_cast<std::int64_t>(age * 6);
        for (int i = 0; i < 7; ++i) {
            const int px = 11 + (i * 7 + tick / 4) % 20;
            const int py = 7 + (i * 5 + tick) % 24;
            if (px > 13 && px < 33 && py < 30 && px != 21 && px != 22 && py != 19) {
                rect(px, py, 1, 1, 0xba879d);
                if (i % 3 == 1 && py < 28 && py != 18) rect(px - 1, py + 1, 1, 1, 0x966f94);
            }
        }
        if (has(detail, "glint")) rect(27 - snap(7 * phase), 14 + snap(7 * phase), 2, 1, 0xebc8a7);
    }
}

void Brush::duck(int x, int y, const Frame& frame, double) const {
    const auto detail = frame.detail;
    const bool action = starts(detail, "duck:");
    const double phase = frame.phase, f = std::sin(pi * phase);
    if (action && (has(detail, "roll") || has(detail, "pounce"))) {
        x += snap(8 * f);
        y -= snap(4 * std::abs(std::sin(phase * pi * 2)));
    }
    const int sy = action && f > .68;
    constexpr Color c1 = 0xba7755, c2 = 0xf0b675, c3 = 0xffd194;
    shadow(x, 47, 11);
    poly(c1, {{x-5, y-3}, {x-2, y-1}, {x+1, y-1}, {x+3, y-4+sy}, {x+6, y-4+sy}, {x+7, y-1},
        {x+6, y+1}, {x+3, y+2}, {x-3, y+2}, {x-5, y}});
    rect(x-4, y-1, 9, 2, c2);
    rect(x+3, y-4+sy, 3, 3, c2);
    rect(x-3, y-1, 4, 1, c3);
    rect(x+5, y-3+sy, 1, 1, 0x4a2c3b);
    rect(x+6, y-2+sy, 2, 1, 0xe77e61);
    if (action) {
        for (int i = 0; i < 3; ++i) {
            const int dx = 4 + i * 3, yy = y - 8 - i * 2 - snap(3 * std::abs(std::sin(phase * 2 * pi)));
            if (phase > (i + 1) * .09 && phase < .86) {
                rect(x+dx, yy, 2, 1, 0xd59187);
                rect(x+dx+1, yy-1, 1, 1, 0xedb39d);
            }
        }
    }
}

void Brush::radio(const Frame& frame, const Effects& effects) const {
    signal(effects.spectrum, frame.room.radio_on);
    const double phase = frame.phase;
    if (!starts(frame.detail, "radio:") || !frame.room.radio_on || phase <= .07 || phase >= .96) return;
    constexpr Color notes[] = {0xb98cae, 0xcf95b1, 0xdca28c};
    for (int i = 0; i < 3; ++i) {
        const double f = std::fmod(phase * 1.7 + i * .28, 1.);
        if (f > .79) continue;
        const int x = display_x + 27 + snap(17 * f) + 2 * i;
        const int y = 17 - snap(13 * f);
        rect(x, y, 2, 1, notes[i]);
        rect(x + 1, y - 3, 1, 3, notes[i]);
        rect(x + 2, y - 3, 2, 1, notes[i]);
    }
}

void Brush::rolled_rug(const Frame& frame) const {
    if (!starts(frame.detail, "rug:")) return;
    const int x = 75 + snap(17 * std::sin(pi * frame.phase));
    poly(0x9b6274, {{x-4, 49}, {x+1, 44}, {x+7, 45}, {x+9, 49}, {x+8, 51}, {x-5, 51}});
    rect(x, 48, 7, 1, 0xc18a89);
    rect(x+3, 46, 3, 1, 0xd09990);
    rect(x+4, 49, 5, 1, 0x76516a);
}

void Brush::paper(const Frame& frame) const {
    const double phase = frame.phase;
    const bool caught = frame.detail == "paper: caught";
    const double f = caught ? 1. : starts(frame.detail, "paper:") ? phase : 0.;
    int x = 199 + snap(48 * f);
    int y = 23 - snap(15 * std::sin(pi * f)) + snap(19 * std::pow(f, 3));
    if (f >= .89) {
        x = 244 + snap((f - .89) * 34);
        y = 42;
    }
    if (caught) {
        if (phase > .63) return;
        x = 230 - snap(10 * std::sin(pi * phase));
        y = 34 + snap(9 * phase);
    }
    poly(0xc398a7, {{x-4, y+2}, {x+5, y}, {x+2, y+4}, {x, y+3}, {x-2, y+4}});
    rect(x+1, y+1, 3, 1, 0xecc2b0);
    rect(x-3, y+2, 4, 1, 0xdcc0be);
    if (f > .12 && f < .88) {
        rect(x - 9, y + 4, 3, 1, 0x926b9b);
        rect(x - 13, y + 5, 2, 1, 0x684e78);
    }
}

void Brush::cookie(const Frame& frame) const {
    constexpr int x = 280;
    rect(x-6, 35, 13, 2, 0x553b50);
    rect(x-3, 30, 7, 5, 0x785368);
    rect(x-4, 29, 9, 1, 0xad7c78);
    rect(x-2, 30, 5, 1, 0xc29282);
    rect(x-1, 33, 3, 1, 0xd59b76);
    rect(x+2, 31, 1, 3, 0xb78c8f);
    const double phase = frame.phase;
    if (frame.detail == "treat: tipping" && phase < .92) {
        const int xx = x - snap(8 * phase);
        const int yy = 30 + snap(14 * phase - 10 * std::sin(pi * phase));
        rect(xx, yy, 4, 2, 0xd8a16f);
        rect(xx+1, yy, 2, 1, 0xf3bf90);
    }
    if (frame.detail == "treat: munching" && phase > .20) {
        rect(x-9, 42, 1, 1, 0xe9b283);
        rect(x-5, 43, 1, 1, 0xbd8068);
    }
}

void Brush::play_fx(const Frame& frame, double age) const {
    const int side = frame.facing, x = snap(frame.x) + side * 17;
    const auto detail = frame.detail;
    const double phase = frame.phase;
    if (starts(detail, "plant:") && (has(detail, "tracking") || has(detail, "dodged") || has(detail, "fly"))) {
        const int y = 25 + snap(5 * std::sin(age * 3.5));
        rect(x+3*side, y, 1, 1, 0xe5b7ac);
        rect(x+6*side, y-2, 1, 1, 0xc28b9a);
    }
    if (starts(detail, "treat:") && phase > .67) {
        const int y = 23 - snap(4 * (phase - .67) * 3);
        rect(x, y - 1, 1, 3, 0xe8b987);
        rect(x-1, y, 3, 1, 0xe8b987);
        rect(x+side*4, y-4, 1, 1, 0xd0a184);
    }
    if (detail == "mote: pursuit" || detail == "mote: escaped") {
        const bool escaped = detail == "mote: escaped";
        if (escaped && phase > .73) return;
        const int fly_x = x + side * (8 + snap(10 * std::abs(std::sin(pi * phase))));
        int fly_y = 17 + snap(10 * std::sin(phase * 2 * pi));
        if (escaped) fly_y -= snap(17 * phase);
        rect(fly_x-1, fly_y, 3, 1, 0xaa7589);
        rect(fly_x, fly_y-1, 1, 3, 0xaa7589);
        rect(fly_x, fly_y, 1, 1, 0xffe1a1);
        rect(fly_x-4*side, fly_y+2, 1, 1, 0xae838a);
        if (static_cast<std::int64_t>(age * 12) % 3 == 1)
            rect(fly_x - 7 * side, fly_y + 3, 1, 1, 0x604f7d);
    }
    if ((starts(detail, "cushion:") || has(detail, "testing cushion")) && phase > .1 && phase < .9) {
        const int xx = 117 + snap(6 * std::sin(pi * phase));
        const int yy = 32 - snap(7 * std::sin(pi * phase));
        poly(0xc38972, {{xx-4, yy-1}, {xx-2, yy-3}, {xx+3, yy-2}, {xx+4, yy+1}, {xx+1, yy+3},
            {xx-4, yy+2}});
        rect(xx-2, yy-1, 4, 1, 0xf3bb8b);
        rect(xx+2, yy+1, 2, 1, 0x8d5c69);
    }
}

void Brush::mirror(const Frame& frame) const {
    const auto detail = frame.detail;
    const double phase = frame.phase;
    if (!starts(detail, "mirror:") || has(detail, "lost interest")) return;
    const bool twice = has(detail, "double-take");
    const int yy = 18 + has(detail, "leaning");
    const int xx = 264 + (twice && phase > .32);
    poly(0x352a3d, {{xx+3, yy-2}, {xx+2, yy-4}, {xx, yy-4}, {xx-2, yy-2}, {xx-4, yy-1},
        {xx-3, yy+1}, {xx-1, yy+1}, {xx+1, yy+3}, {xx+4, yy+3}, {xx+4, yy+1}});
    rect(xx-3, yy-1, 2, 1, 0x9e786d);
    rect(xx-1, yy-2, 1, 1, 0xc4a293);
    rect(xx+1, yy+1, 1, 1, 0x9b77a2);
    if (twice && phase > .18 && phase < .81) {
        const int pos = 267 - snap(6 * phase);
        rect(pos, 16, 3, 1, 0xb98671);
        rect(pos+1, 15, 1, 3, 0xd5a986);
    }
    if (has(detail, "greeting") && phase > .23 && phase < .68)
        rect(264, 12, 1, 1, 0xc29585);
}

} // namespace chops::corner::pixels
