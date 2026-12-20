#pragma once

#include "sky.hpp"
#include <charconv>
#include <optional>
#include <string>
#include <string_view>

namespace chops {

struct Options {
    SkyConfig config;
    std::optional<std::int64_t> time_us;
    const char* png = nullptr;
    int width = 1920;
    int height = 1080;
    bool control = false;
    bool random_seed = false;
    bool print_world = false;
    bool unsupported_revision = false;
};

template<class Integer>
bool number(std::string_view s, Integer& result) {
    if (s.empty() || s.front() < '0' || s.front() > '9') return false;
    auto end = s.data() + s.size();
    auto parsed = std::from_chars(s.data(), end, result);
    return parsed.ec == std::errc{} && parsed.ptr == end;
}

inline std::string world_code(SkyConfig c) {
    if (c.version == SkyConfig::Version::classic)
        return "sky1-classic-" + std::to_string(c.seed);
    return "sky1-" + std::to_string(c.seed) + "-" + std::to_string(c.density)
         + "-" + std::to_string(c.variation);
}

inline bool unsupported_revision(std::string_view text) {
    if (text.substr(0, 3) != "sky") return false;
    const auto dash = text.find('-');
    return dash != text.npos && text.substr(0, dash) != "sky1";
}

inline bool parse_world(std::string_view text, SkyConfig& result) {
    constexpr std::string_view classic = "sky1-classic-";
    if (text.substr(0, classic.size()) == classic) {
        SkyConfig config;
        if (!number(text.substr(classic.size()), config.seed)
            || !config.valid() || world_code(config) != text) return false;
        result = config;
        return true;
    }
    if (text.substr(0, 5) != "sky1-") return false;
    const auto a = text.find('-', 5);
    if (a == text.npos) return false;
    const auto b = text.find('-', a+1);
    if (b == text.npos) return false;
    auto config = SkyConfig::world(0);
    if (!number(text.substr(5, a-5), config.seed)
        || !number(text.substr(a+1, b-a-1), config.density)
        || !number(text.substr(b+1), config.variation)
        || !config.valid() || world_code(config) != text) return false;
    result = config;
    return true;
}

// Reset changes the active world atomically. A number preserves the current
// generator and both percentages, including the old 32-bit developer mode.
inline bool parse_reset(std::string_view text, SkyConfig& config) {
    if (text == "reset") return true;
    if (text.substr(0, 6) != "reset ") return false;
    const auto arg = text.substr(6);
    if (arg == "classic") {
        config = SkyConfig{};
        return true;
    }
    if (arg.substr(0, 5) == "sky1-") return parse_world(arg, config);
    auto next = config;
    if (!number(arg, next.seed) || !next.valid()) return false;
    config = next;
    return true;
}

inline bool parse_options(int argc, char** argv, Options& opts) {
    bool size_set = false, old_seed = false, world = false;
    bool seed = false, density = false, variation = false;
    auto& cfg = opts.config;
    for (int i = 1; i < argc; ++i) {
        const std::string_view arg(argv[i]);
        if (arg == "--dev-control" && !opts.control) {
            opts.control = true;
            continue;
        }
        if (arg == "--print-world" && !opts.print_world) {
            opts.print_world = true;
            continue;
        }
        if (++i >= argc) return false;
        const std::string_view value(argv[i]);
        if (arg == "--seed" && !seed) {
            opts.random_seed = value == "random";
            if (!opts.random_seed && !number(value, cfg.seed)) return false;
            seed = true;
        } else if (arg == "--density" && !density) {
            if (!number(value, cfg.density)) return false;
            density = true;
        } else if (arg == "--variation" && !variation) {
            if (!number(value, cfg.variation)) return false;
            variation = true;
        } else if (arg == "--world" && !world) {
            if (!parse_world(value, cfg)) {
                opts.unsupported_revision = unsupported_revision(value);
                return false;
            }
            world = true;
        } else if (arg == "--dev-seed" && !old_seed) {
            if (!number(value, cfg.seed)) return false;
            old_seed = true;
        } else if (arg == "--dev-time-us" && !opts.time_us) {
            if (!number(value, opts.time_us.emplace())) return false;
        } else if (arg == "--dev-png" && !opts.png && !value.empty()) {
            opts.png = argv[i];
        } else if (arg == "--dev-size" && !size_set) {
            auto x = value.find('x');
            if (x == value.npos || !number(value.substr(0, x), opts.width)
                || !number(value.substr(x+1), opts.height)
                || opts.width < 1 || opts.height < 1 || opts.width > 8192 || opts.height > 8192
                || opts.width * opts.height > 33554432) return false;
            size_set = true;
        } else {
            return false;
        }
    }
    const bool custom = seed || density || variation;
    if ((custom && world) || (old_seed && (custom || world))) return false;
    if (custom) cfg.version = SkyConfig::Version::sky1;
    if (!cfg.valid() || (size_set && !opts.png)) return false;
    if (opts.print_world && (opts.control || opts.png || opts.time_us))
        return false;
    if (opts.control && (opts.png || opts.time_us)) return false;
    return !opts.png || opts.time_us.has_value();
}

} // namespace chops
