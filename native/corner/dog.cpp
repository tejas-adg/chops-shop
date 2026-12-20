#include "pixels.hpp"

namespace chops::corner::pixels {
namespace {
constexpr Color dark = 0x100d16, far = 0x211624, body = 0x292031, lite = 0x413045,
                rim = 0x594054, tan = 0xb97855, light_tan = 0xdf9d72,
                dim_tan = 0x81503f, collar = 0x9b69ba;
}

void Brush::dog(const Frame& frame, double age, double lift) const {
    const auto pose = frame.pose;
    const double phase = frame.phase, osc = std::sin(tau * phase);
    const int step = static_cast<int>(phase * 8) % 8;
    const bool gait = pose == "walk" || pose == "trot" || pose == "dash" || pose == "carry";
    const bool low = pose == "sniff" || pose == "sip" || pose == "nudge" || pose == "playbow";
    const bool seated = pose == "sit" || pose == "look" || pose == "yawn" || pose == "scratch";
    const bool asleep = pose == "curl";
    const bool jump = pose == "startled" || pose == "toss";
    const bool shake = pose == "shake" || pose == "shiver";
    const int stride = !gait ? 0 : (step <= 2 || step == 7 ? -1 : 1);
    int feet[] = {stride, -stride, -stride, stride};
    int gy = 0;
    if (gait) gy -= (step % 4 == 2) + ((pose == "dash" || pose == "trot") && step % 4 == 1);
    if (pose == "dash") --gy;
    if (jump) gy = -snap(3 * std::sin(pi * phase));
    if (shake && osc > .4) --gy;
    if (pose == "stretch") gy = 1;

    if (frame.arrival == Arrival::none)
        shadow(snap(frame.x), 47, asleep || pose == "stretch" ? 37 : 30);
    cairo_save(cr);
    cairo_translate(cr, snap(frame.x), floor_y - snap(lift));
    cairo_scale(cr, frame.facing * (1 + .35 * frame.squash), 1 - frame.squash);
    if (frame.arrival == Arrival::drop)
        for (int& foot : feet) foot = std::max(-1, foot - 1);

    if (asleep) {
        const int rise = std::sin(age * 1.6) > .05;
        poly(dark, {{-18, -3}, {-17, -7}, {-13, -10-rise}, {-5, -13-rise}, {4, -12-rise},
            {9, -10}, {13, -7}, {17, -6}, {19, -3}, {15, -1}, {-13, -1}});
        poly(body, {{-17, -4}, {-16, -7}, {-10, -11-rise}, {-3, -12-rise}, {5, -11}, {9, -8},
            {8, -5}, {3, -3}, {-14, -2}});
        poly(lite, {{-15, -7}, {-10, -10-rise}, {-2, -11-rise}, {5, -10}, {2, -8}, {-6, -8},
            {-11, -6}});
        poly(far, {{-11, -3}, {-8, -6}, {-4, -7}, {1, -7}, {2, -4}, {6, -3}, {6, -1}, {-9, -1}});
        rect(0, -3, 5, 2, dim_tan);
        poly(body, {{5, -7}, {7, -10}, {12, -10}, {17, -7}, {18, -4}, {15, -2}, {8, -3}});
        rect(5, -7, 2, 4, collar);
        poly(tan, {{12, -6}, {16, -6}, {18, -4}, {16, -2}, {12, -2}, {10, -4}});
        rect(13, -6, 2, 1, light_tan);
        rect(13, -5, 3, 1, dark);
        rect(16, -4, 2, 1, dark);
        rect(-17, -4, 5, 1, rim);
        const double breath = std::fmod(age, 5.);
        if (breath > 0 && breath < 2.6) {
            const int z = snap(1 + 2 * breath);
            poly(0xa47da6, {{17+z, -12-z}, {21+z, -12-z}, {21+z, -11-z}, {19+z, -9-z}, {21+z, -9-z},
                {21+z, -8-z}, {17+z, -8-z}, {17+z, -9-z}, {19+z, -11-z}, {17+z, -11-z}});
        }
        cairo_restore(cr);
        return;
    }

    // Tail and far legs are behind the body, even when the whole pose is mirrored.
    int hip = seated ? -9 : -12;
    constexpr int shoulder = 7;
    const bool wag = pose == "walk" || pose == "shake" || pose == "carry" || pose == "playbow";
    int tail = wag ? -snap(2 * osc) : snap(std::sin(age * 4.8));
    if (jump) tail -= 3;
    if (seated) tail += 4;
    poly(dark, {{hip+2, -10+gy}, {hip-1, -9+gy}, {hip-7, -11+tail+gy}, {hip-10, -15+tail+gy},
        {hip-9, -16+tail+gy}, {hip-6, -14+tail+gy}, {hip-2, -12+gy}, {hip+2, -13+gy}});
    poly(lite, {{hip-7, -14+tail+gy}, {hip-6, -14+tail+gy}, {hip-2, -12+gy}, {hip, -12+gy},
        {hip, -11+gy}, {hip-3, -11+gy}});
    for (int i = seated ? 1 : 0; i < 2; ++i) {
        const int px = i ? shoulder + 2 : hip - 1, height = i ? 10 : 9;
        const int q = px + 2 * feet[i];
        poly(far, {{px-2, -height+gy}, {px+3, -height+gy}, {q+2, -4}, {q+4, -3}, {q+4, -1},
            {q-2, -1}, {q-3, -4}});
        rect(q, -3, 4, 2, dim_tan);
    }

    const int back = (seated ? -14 : -13) + gy - (pose == "stretch" ? 2 : 0);
    const int front = -14 + gy + (low ? 3 : 0) + (pose == "playbow" ? 4 : 0);
    const int mid = -8 + gy;
    poly(dark, {{hip-4, back+3}, {hip-1, back}, {hip+2, back-1}, {1, back-1}, {5, front-1},
        {10, front}, {12, front+4}, {11, mid+3}, {7, mid+5}, {0, mid+3},
        {hip+3, mid+4}, {hip-2, mid+4}, {hip-5, mid+2}});
    poly(body, {{hip-4, back+3}, {hip-1, back+1}, {2, back}, {6, front}, {10, front+1},
        {11, mid+2}, {7, mid+4}, {0, mid+2}, {hip+2, mid+3}, {hip-3, mid+2}});
    poly(lite, {{hip-3, back+3}, {hip, back+1}, {2, back}, {5, front}, {8, front+1},
        {8, front+3}, {2, back+2}, {hip+2, back+2}, {hip-1, back+4}});
    rect(hip+1, back+1, 6, 1, rim);
    if (seated) {
        poly(dark, {{hip-5, -6}, {hip-2, -10}, {hip+2, -10}, {hip+5, -6}, {hip+7, -3},
            {hip+7, 0}, {hip-4, 0}});
        poly(lite, {{hip-4, -5}, {hip-2, -8}, {hip+1, -8}, {hip+4, -5}, {hip+4, -2}, {hip-3, -2}});
        rect(hip+1, -2, 6, 2, tan);
    } else if (pose == "stretch") {
        hip -= 4;
    }
    for (int i = seated ? 1 : 0; i < 2; ++i) {
        const int px = i ? shoulder : hip + 2;
        int height = i ? 11 : 9;
        int q = px + 3 * feet[i + 2], shift = 0;
        if (i == 1) {
            if (low) height -= 2;
            if (pose == "playbow") q += 7;
            if (pose == "nudge" || pose == "switch") {
                q += snap(6 * std::sin(pi * phase));
                shift = -snap(4 * std::sin(pi * phase));
            }
            if (pose == "scratch") {
                q += 2;
                shift = -snap(5 * std::abs(std::sin(phase * tau * 3)));
            }
            if (pose == "startled") shift = gy;
        }
        poly(dark, {{px-3, -height+gy}, {px+3, -height+gy}, {q+2, -4+shift}, {q+5, -3+shift},
            {q+5, 0+shift}, {q-3, 0+shift}, {q-3, -5+shift}});
        poly(lite, {{px-2, -height+gy}, {px+1, -height+gy}, {q+1, -4+shift}, {q-2, -4+shift}});
        poly(tan, {{q-2, -3+shift}, {q+2, -3+shift}, {q+4, -2+shift}, {q+4, -1+shift},
            {q-2, -1+shift}});
        rect(q+2, -2+shift, 2, 1, light_tan);
        rect(q, -1+shift, 1, 1, dim_tan);
    }

    // The collar follows the neck. Eyes, jaw and carried ball follow the head.
    int necky = gy;
    if (low) necky += pose == "playbow" ? 6 : 4;
    if (seated) necky -= 2;
    if (pose == "switch") --necky;
    int heady = -15 + necky;
    int headx = low ? 12 : 9;
    if (pose == "sip") heady += 2 + (osc > 0);
    if (pose == "stretch") {
        headx += 4;
        ++heady;
    }
    if (pose == "toss") {
        heady -= snap(6 * std::sin(pi * phase));
        headx += 2;
    }
    if (pose == "startled") heady -= 3;
    if (pose == "scratch") --headx;
    if (shake) {
        headx += snap(2 * std::sin(tau * phase * 3));
        heady += snap(std::sin(tau * phase * 3));
    }
    poly(body, {{3, -13+necky}, {6, -17+necky}, {13, -16+necky}, {13, -8+necky},
        {9, -5+necky}, {5, -7+necky}});
    poly(dim_tan, {{8, -12+necky}, {12, -12+necky}, {12, -9+necky}, {9, -6+necky},
        {7, -8+necky}});
    poly(collar, {{4, -16+necky}, {7, -17+necky}, {11, -11+necky}, {10, -9+necky},
        {7, -10+necky}});
    rect(8, -11+necky, 3, 1, 0xd49bd6);
    rect(9, -9+necky, 2, 2, 0xd2a86f);
    cairo_translate(cr, headx, heady);
    poly(dark, {{-3, -3}, {0, -6}, {6, -6}, {9, -4}, {10, -1}, {14, 0}, {15, 2}, {14, 5},
        {9, 6}, {5, 4}, {4, 3}, {0, 4}, {-3, 2}});
    poly(body, {{-2, -2}, {1, -5}, {6, -5}, {8, -3}, {9, 0}, {10, 1}, {7, 3}, {4, 3}, {2, 2},
        {-2, 2}});
    poly(lite, {{-1, -2}, {1, -4}, {5, -5}, {7, -4}, {5, -3}, {1, -2}});
    poly(0x27202d, {{-2, -3}, {1, -2}, {3, 1}, {2, 4}, {-1, 5}, {-4, 3}, {-4, 0}});
    poly(0x4b354a, {{-3, -2}, {-1, -2}, {1, 0}, {1, 2}, {-1, 3}, {-2, 2}});
    poly(tan, {{6, 0}, {9, 0}, {13, 1}, {14, 3}, {13, 5}, {9, 5}, {7, 3}, {5, 2}});
    poly(light_tan, {{7, 0}, {9, 0}, {12, 1}, {12, 2}, {9, 2}, {7, 1}});
    rect(12, 0, 3, 2, dark);
    rect(13, 0, 1, 1, 0x786376);
    rect(9, 4, 4, 1, dim_tan);
    const int eye_y = pose == "startled" ? -2 : -1;
    const bool blink = std::fmod(age, 5.7) < .12 && !jump;
    rect(5, eye_y-1, 3, 1, light_tan);
    rect(6, eye_y, 3, 1, dark);
    if (!blink) {
        const bool glance = (pose == "stand" || pose == "walk") && std::sin(age * 1.1) < -.55;
        rect(glance ? 7 : 8, eye_y, 1, 1, 0xf4d9b5);
    }
    if ((pose == "yawn" || pose == "toss") && phase > .18 && phase < .78) {
        poly(dark, {{8, 3}, {13, 3}, {12, 7}, {10, 7}, {8, 6}});
        rect(10, 6, 2, 1, 0xc4768c);
    }
    if (pose == "sip" && osc > 0) rect(13, 4, 2, 1, 0xe88ead);
    if (frame.mouth_ball) ball(15, 5, age);
    if (pose == "startled") {
        rect(7, -11, 1, 3, 0xffd69c);
        rect(7, -7, 1, 1, 0xffd69c);
    }
    cairo_restore(cr);
}

} // namespace chops::corner::pixels
