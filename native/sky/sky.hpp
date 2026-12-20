#pragma once

#include <cairo.h>
#include <cstdint>
#include <memory>

namespace chops {

// A named world is independent of the animation time and view allocation.
// Zero is a valid seed. Classic retains the original 32-bit developer API.
struct SkyConfig {
    enum class Version { classic, sky1 };
    static constexpr std::uint32_t classic_seed = 514929;
    std::uint64_t seed = classic_seed;
    unsigned density = 100;
    unsigned variation = 100;
    Version version = Version::classic;

    static SkyConfig world(std::uint64_t seed, unsigned density = 100, unsigned variation = 100) {
        return {seed, density, variation, Version::sky1};
    }
    bool valid() const {
        if (version == Version::classic)
            return seed <= UINT32_MAX && density == 100 && variation == 100;
        return version == Version::sky1 && density <= 200 && variation <= 200;
    }
};

// All times are microseconds relative to 2000-01-01 12:00:00 UTC. The host
// supplies time. Extra paints, skipped paints and resizes cannot advance it.
class Sky {
public:
    static constexpr std::int64_t epoch_us = 946728000000000LL;
    static constexpr std::uint32_t default_seed = SkyConfig::classic_seed;
    static constexpr unsigned refresh_ms = 120;

    explicit Sky(std::uint32_t seed = default_seed);
    explicit Sky(SkyConfig config);
    ~Sky();
    void reset(SkyConfig config);
    void reset(std::uint32_t seed = default_seed);
    void paint(cairo_t* cr, int width, int height, std::int64_t elapsed_us);
    static std::int64_t tick_at(std::int64_t elapsed_us);

private:
    struct Field;
    std::unique_ptr<Field> field_;
};

} // namespace chops
