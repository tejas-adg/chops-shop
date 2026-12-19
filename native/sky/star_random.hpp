#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <random>

namespace chops::detail {

// random.Random(int) and std::mt19937 use the same generator but different
// seed expansion and sampling. This adapter covers the unsigned single-word
// seeds used by Sky. Supply the expanded state to the standard engine.
class StarRandom {
    struct Seed {
        using result_type = std::uint32_t;
        std::uint32_t value;

        template<class Iterator>
        void generate(Iterator first, Iterator last) const {
            std::array<std::uint32_t, std::mt19937::state_size> words{};
            words[0] = 19650218;
            for (std::uint32_t i = 1; i < words.size(); ++i) {
                auto prev = words[i-1];
                words[i] = 1812433253u * (prev ^ (prev >> 30)) + i;
            }
            // MT19937 init_by_array for a key of length one.
            std::uint32_t i = 1;
            auto mix = [&](std::uint32_t factor, std::uint32_t add) {
                auto prev = words[i-1];
                words[i] = (words[i] ^ ((prev ^ (prev >> 30)) * factor)) + add;
                if (++i == words.size()) {
                    words[0] = words.back();
                    i = 1;
                }
            };
            for (std::size_t n = 0; n < words.size(); ++n) mix(1664525u, value);
            for (std::size_t n = 1; n < words.size(); ++n) mix(1566083941u, 0u-i);
            words[0] = 1u << 31;
            std::copy_n(words.begin(), last-first, first);
        }
    };

    std::mt19937 engine_;

public:
    explicit StarRandom(std::uint32_t value) {
        Seed seed{value};
        engine_.seed(seed);
    }

    double unit() {
        auto high = engine_() >> 5;
        auto low = engine_() >> 6;
        return (high * 67108864.0 + low) / 9007199254740992.0;
    }

    double uniform(double lo, double hi) { return lo + (hi-lo) * unit(); }

    // getrandbits(n.bit_length()) with rejection, including powers of two.
    unsigned below(unsigned n) {
        unsigned shift = 32;
        for (auto k = n; k > 0; k >>= 1) --shift;
        unsigned pick;
        do { pick = static_cast<unsigned>(engine_() >> shift); } while (pick >= n);
        return pick;
    }
};

} // namespace chops::detail
