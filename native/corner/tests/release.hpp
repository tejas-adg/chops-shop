#pragma once
#include "motion.hpp"
#include <glib.h>
#include <array>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace release {

inline void check(bool test, const std::string& message) {
    if (!test) throw std::runtime_error(message);
}

class Digest {
    std::unique_ptr<GChecksum, decltype(&g_checksum_free)> hash_{g_checksum_new(G_CHECKSUM_SHA256), g_checksum_free};

public:
    void bytes(const void* src, std::size_t n) {
        if (n) g_checksum_update(hash_.get(), static_cast<const guchar*>(src), n);
    }
    void text(std::string_view s) {
        bytes(s.data(), s.size());
        bytes("", 1);
    }
    void number(double x) {
        static_assert(sizeof(double) == sizeof(guint64));
        guint64 as_int;
        std::memcpy(&as_int, &x, sizeof(x));
        as_int = GUINT64_TO_LE(as_int);
        bytes(&as_int, sizeof(x));
    }
    void state(const chops::corner::Frame& f) {
        const auto& p = f.room;
        const auto ball = p.ball.value_or(chops::corner::Point{-1., -1.});
        for (double d : {f.x, f.phase, p.bowl, p.lamp, p.plant, ball.x, ball.y,
                         f.splash.value_or(-1.), f.fall_progress, f.squash}) number(d);
        const unsigned char flags[] = {static_cast<unsigned char>(f.facing + 1),
            p.lamp_on, f.mouth_ball, p.radio_on, p.curtain_open};
        bytes(flags, sizeof(flags));
        text(f.pose);
        text(f.detail);
    }
    std::string hex() { return g_checksum_get_string(hash_.get()); }
};

struct Case {
    std::string name, control;
    std::uint32_t seed;
    int samples;
    std::string states, pixels;
    std::vector<std::int64_t> probes;
};

template<class Test> void records(const char* file, int expected, Test test) {
    std::ifstream stream(file);
    check(stream.good(), "cannot read release fixture");
    std::string line;
    std::set<std::string> names;
    int count = 0, failures = 0;
    while (std::getline(stream, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream row(line);
        Case c;
        check(bool(row >> c.name >> c.control >> c.seed >> c.samples >> c.states >> c.pixels)
              && c.samples > 0 && c.states.size() == 64 && c.pixels.size() == 64, "invalid release row");
        std::int64_t us;
        while (row >> us) c.probes.push_back(us);
        check(row.eof() && (c.probes.empty() || int(c.probes.size()) == c.samples), "invalid timestamps");
        check(names.insert(c.name).second, "duplicate fixture ID");
        ++count;
        try {
            test(c);
        } catch (const std::exception& e) {
            if (++failures <= 12) std::cerr << c.name << ": " << e.what() << '\n';
        }
    }
    check(count == expected, "expected " + std::to_string(expected) + " rows, got " + std::to_string(count));
    check(!failures, std::to_string(failures) + " failed cases of " + std::to_string(count));
}

template<class Test> void each(const char* file, Test test) {
    std::array<bool, chops::corner::route_count> routes{};
    records(file, 928, [&](const Case& c) {
        if (c.name.size() == 4 && c.name[0] == 'r' && c.name[1] >= '0' && c.name[1] <= '9')
            routes.at(std::stoi(c.control)) = true;
        test(c);
    });
    for (auto seen : routes) check(seen, "missing route");
}

} // namespace release
