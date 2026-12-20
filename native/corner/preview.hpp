#pragma once

#include "art.hpp"
#include "options.hpp"
#include "sky.hpp"

#include <string>

namespace chops::corner {

struct Options : chops::Options {
    std::string label = "ambient";
    std::optional<std::uint32_t> corner_seed;
};

// The developer clock is intentionally bounded. Live elapsed time is not.
constexpr std::int64_t last_test_us = 7LL * 24 * 60 * 60 * 1000000;

struct Request {
    enum class Action { reset, frame };
    Action action;
    std::string label;
    std::uint32_t seed;
    std::int64_t us;
    Effects effects;
};

bool parse(int argc, char** argv, Options& options);
std::optional<Request> request(std::string_view text, const Options& options);

class Preview {
public:
    explicit Preview(const Options& options);
    void apply(const Request& request);
    void paint(cairo_t* cr, int width, int height, std::int64_t us, std::int64_t sky_us);

private:
    Sky sky_;
    Scene scene_;
    Painter painter_;
    Effects effects_;
};

} // namespace chops::corner
