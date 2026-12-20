#include "sky.hpp"
#include "options.hpp"
#include <glib.h>

#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

using chops::Sky;
namespace {
constexpr unsigned violet = 0x38233c;

void require(bool ok, const char* why) {
    if (!ok) throw std::runtime_error(why);
}

struct Image {
    int width, height;
    std::vector<unsigned char> rgb;

    Image(Sky& sky, std::int64_t t, int w = 1920, int h = 1080)
        : width(w), height(h), rgb(static_cast<std::size_t>(w)*h*3) {
        std::unique_ptr<cairo_surface_t, decltype(&cairo_surface_destroy)> image(
            cairo_image_surface_create(CAIRO_FORMAT_RGB24, w, h), cairo_surface_destroy);
        std::unique_ptr<cairo_t, decltype(&cairo_destroy)> cr(cairo_create(image.get()), cairo_destroy);
        sky.paint(cr.get(), w, h, t);
        cairo_surface_flush(image.get());
        auto* raw = cairo_image_surface_get_data(image.get());
        auto stride = cairo_image_surface_get_stride(image.get());
        auto dest = rgb.begin();
        for (int y = 0; y < h; ++y) {
            auto* row = reinterpret_cast<const std::uint32_t*>(raw + y * stride);
            for (int x = 0; x < w; ++x) {
                *dest++ = row[x] >> 16;
                *dest++ = row[x] >> 8;
                *dest++ = row[x];
            }
        }
    }

    unsigned at(int x, int y) const {
        auto i = (y*width + x)*3;
        return (rgb[i] << 16) | (rgb[i+1] << 8) | rgb[i+2];
    }

    std::string hash() const {
        g_autofree auto* hex = g_compute_checksum_for_data(G_CHECKSUM_SHA256, rgb.data(), rgb.size());
        return hex;
    }
};

// Freeze the public 1080p RGB output, independent of PNG encoding.
// These digests use the offscreen painter, with no display or external files.
void check_keepsakes() {
    using chops::SkyConfig;
    struct Example {
        SkyConfig settings;
        const char* code;
        const char* rgb[3];
    };
    constexpr std::int64_t times[] = {0, 500000, 2000000};
    const Example examples[] = {
        {{}, "sky1-classic-514929", {
            "f5c8ed979df97cb615f052fa8f5982b9d9da374e4692b96dffbbff81b6252fda",
            "a60fdffad653615e443ad59b7cde6cd0001dff1fb86eb3c5c4261c4c279e8c1d",
            "a01afc4c5de982e071b141e6ff80621db2f22ae19b5933fe86008a6d8cd44417"}},
        {SkyConfig::world(1729, 160, 145), "sky1-1729-160-145", {
            "fba2a3a5b25eda95dff625514f14873c417881658fb80557406767d0d9109c42",
            "293432eebedf2a8d7ebbe9f4a816b1bb98053982533cedb01642d1f4003daae9",
            "cc25231fc1782e09038bc547a9fba087f3487b5866ed325f25699b3d1bebcacd"}}
    };

    for (const auto& example : examples) {
        const auto& original = example.settings;
        require(chops::world_code(original) == example.code, "keepsake export changed");
        SkyConfig config;
        require(chops::parse_world(example.code, config), "keepsake import failed");
        require(config.version == original.version && config.seed == original.seed
                && config.density == original.density && config.variation == original.variation,
                "keepsake applied different settings");

        Sky sky(config);
        for (unsigned i = 0; i < 3; ++i) {
            auto frame = Image(sky, times[i]);
            if (frame.hash() != example.rgb[i])
                throw std::runtime_error(std::string("RGB mismatch for ") + example.code +
                                         " at " + std::to_string(times[i]) + " us");
        }
        for (auto text : {"reset sky2-1729-160-145", "reset sky1-01-100-100",
                          "reset sky1-classic-4294967296", "reset sky1-0-201-0"}) {
            require(!chops::parse_reset(text, config), "invalid code accepted");
            require(chops::world_code(config) == example.code, "rejection changed active world");
        }
        require(chops::parse_reset("reset classic", config)
                && chops::world_code(config) == "sky1-classic-514929", "classic reset failed");
        require(chops::parse_reset(std::string("reset ") + example.code, config)
                && chops::world_code(config) == example.code, "world reset failed");
        sky.reset(config);
        require(Image(sky, 0).hash() == example.rgb[0], "keepsake reset changed first frame");
    }
}

void check_geometry(const Image& im) {
    int count = 0;
    for (int y = 0; y < im.height; ++y) {
        for (int x = 0; x < im.width; ++x) {
            if (y < 4 || y >= 1076 || (x < 1224 && y >= 947)) {
                require(im.at(x,y) == violet, "unexpected paint outside sky");
                continue;
            }
            require(im.at(x,y) == im.at(x - x%3, y - (y-4)%3), "broken pixel grid");
            if (im.at(x,y) != violet) ++count;
        }
    }
    require(count != 0, "empty sky");
}

void check_reference() {
    // Tightly packed RGB scanlines from v1.1.2 Shop.paint through paint_stars.
    // The original painter is a separate, offscreen check of layout and time.
    struct Fixture { int w, h; std::int64_t us; const char* hash; };
    const Fixture fixtures[] = {
        {1920,1080,0, "f5c8ed979df97cb615f052fa8f5982b9d9da374e4692b96dffbbff81b6252fda"},
        {1920,1080,200000, "bdf933ce1e5c3c329f7c3b9707484ef66637915eb40225bac92b699504b4f81f"},
        {1920,1080,850953600166667LL, "5829d9af977eaa10179814754464ed106ce50b01a6fc75cb753f428ef03583fc"},
        {1920,1080,3186172800333333LL, "be80c07f5f41a74331fa6e9bbe2e7d494328a409af5ed518ac09397e93cb1c5e"},
        {1920,1080,3186172800833333LL, "ff2990a2f2ad0c566d6c7b125934521beb589273a60e97a95e3ca49b37e86dae"},
        {1280,720,0, "b520061ff0c2512c214ce959b1afea357664c34ffd72fae3af230e0cc8283f83"},
        {1024,768,0, "340c82e122bf276da27ac740159baab172e378637131099184b698ec381b53b3"},
        {719,1281,500000, "663c3937a73c6eac50823784d72a1550dcbc6c853749154b678c3ce7932bd3a8"},
        {3840,2160,166667, "850d2ef5621f1f65a67430072cb94257697102e48815e8a06135ffd5ef286b00"},
        {1919,1079,400000, "7583115b0d14992a440912eb8463b9b402aadfae4301889276b0c46bd61f8f77"}
    };
    Sky sky;
    for (auto f : fixtures) {
        Image im(sky, f.us, f.w, f.h);
        auto actual = im.hash();
        std::cout << f.w << 'x' << f.h << " @ " << f.us << " us " << actual << '\n';
        require(actual == f.hash, "release RGB mismatch");
        if (f.w == 1920 && f.h == 1080) check_geometry(im);
    }
}

void check_time_and_reset() {
    require(Sky::tick_at(166666) == 0 && Sky::tick_at(166667) == 1, "tick boundary");
    require(Sky::tick_at(333333) == 1 && Sky::tick_at(333334) == 2, "tick boundary");
    require(Sky::tick_at(850953600166667LL) == 5105721601LL, "truncated live time");
    require(Sky::tick_at(3186172800333332LL) == 19117036801LL, "before distant tick");
    require(Sky::tick_at(3186172800333333LL) == 19117036802LL, "release timestamp rounding");
    require(Sky::tick_at(3186172800833333LL) == 19117036805LL, "distant half-second");
    Sky sky(1729);
    auto first = Image(sky, 0).hash();
    std::vector<std::string> frames;
    for (int i = 0; i <= 40; ++i) {
        Image im(sky, i*50000);
        check_geometry(im);
        frames.push_back(im.hash());
        if (i) require((frames[i] != frames[i-1]) == (i*6/20 != (i-1)*6/20),
                       "unexpected change or frozen twinkle");
    }
    sky.reset(0);
    require(Image(sky, 0).hash() != first, "seed ignored");
    sky.reset(1729);
    require(Image(sky, 0).hash() == first, "reset did not replay");
    for (int i = 40; i >= 0; --i)
        require(Image(sky, i*50000).hash() == frames[i], "paint history changed frame");
}

void check_worlds() {
    using chops::SkyConfig;
    // Clean 1920x1080 offscreen renders of the public sky1 settings.
    struct WorldFrame { SkyConfig config; std::int64_t us; const char* rgb; };
    const WorldFrame samples[] = {
        {SkyConfig::world(1729), 0, "0e1541dce803d125add7e98eeae36ac2bf5cabe3bda0503c0063a2e919cc3745"},
        {SkyConfig::world(1729), 2000000, "7dc876e5334b5627177bbf7db0a1947fafe5941f49518ddbd118fe4ad96b0e76"},
        {SkyConfig::world(1729, 60, 40), 0, "7f158e157cc312b71687c1aa16fa96834ea7831ccf0c3f704a75d562fd63cb13"},
        {SkyConfig::world(1729, 160, 145), 2000000, "cc25231fc1782e09038bc547a9fba087f3487b5866ed325f25699b3d1bebcacd"},
        {SkyConfig::world(UINT64_C(3856205626158340977)), 0, "bc7563fe5dc49203b7b1dde9c564824533b83203a2647214a0b98fb2b5f6a045"},
        {SkyConfig::world(UINT64_MAX, 160, 145), 0, "7db4862bcd9827dd632877a385786a9caf264dd86d7920da2314867e7569b14d"}
    };
    Sky sky;
    for (const auto& f : samples) {
        sky.reset(f.config);
        Image im(sky, f.us);
        check_geometry(im);
        require(im.hash() == f.rgb, "sky1 world changed");
        Image resize(sky, 99999999, 997, 541);
        require(Image(sky, f.us).rgb == im.rgb, "resize or seek changed world");
    }
    sky.reset(SkyConfig::world(1729, 0));
    Image clear(sky, 0);
    for (int y = 0; y < clear.height; ++y)
        for (int x = 0; x < clear.width; ++x)
            require(clear.at(x, y) == violet, "zero density left a star");
    auto previous = clear.rgb;
    for (unsigned d : {25, 50, 100, 150, 200}) {
        sky.reset(SkyConfig::world(1729, d));
        Image next(sky, 0);
        bool added = false;
        for (std::size_t i = 0; i < next.rgb.size(); i += 3) {
            const bool before = previous[i] != (violet >> 16);
            const bool after = next.rgb[i] != (violet >> 16);
            require(!before || after, "density moved an existing star");
            added |= after && !before;
        }
        require(added, "density had no effect");
        previous = next.rgb;
    }
    sky.reset(SkyConfig::world(1729, 100, 0));
    const auto uniform = Image(sky, 0).hash();
    require(uniform != Image(sky, 2000000).hash(), "uniform world stopped pulsing");
    require(uniform != samples[0].rgb, "variation ignored");
    sky.reset(SkyConfig::world((UINT64_C(1) << 32) + 1729));
    require(Image(sky, 0).hash() != samples[0].rgb, "upper seed word ignored");
    sky.reset(SkyConfig::world(1729));
    bool failed = false;
    try { sky.reset(SkyConfig::world(999, 201)); }
    catch (const std::invalid_argument&) { failed = true; }
    require(failed && Image(sky, 0).hash() == samples[0].rgb, "invalid reset modified world");
    sky.reset();
    require(Image(sky, 0).hash() ==
        "f5c8ed979df97cb615f052fa8f5982b9d9da374e4692b96dffbbff81b6252fda",
        "classic reset after sky1 failed");
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string_view(argv[1]) == "--keepsakes") {
            check_keepsakes();
            return 0;
        }
        if (argc != 1) return 2;
        check_reference();
        check_time_and_reset();
        check_worlds();
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
