#pragma once

#include <array>
#include <cstdint>
#include <memory>
#include <optional>
#include <string_view>
#include <vector>

namespace chops::corner {

constexpr int width = 408, height = 53, floor_y = 46;
constexpr int refresh_ms = 40;
constexpr int approach_count = 6, activity_count = 25, exit_count = 6;
constexpr int route_count = approach_count * activity_count * exit_count;
constexpr int nap = route_count;
constexpr double drop_at = 2.13, touch_at = 3.15, arrival_end = 3.77;

enum class Entry { scheduled, ambient, arrival };
enum class Arrival { none, offstage, drop, land };

struct Point {
    double x, y;
};

struct Room {
    double bowl = 235, lamp = 303, plant = 382;
    bool lamp_on = true, radio_on = false, curtain_open = true;
    std::optional<Point> ball = Point{89, 44};
};

struct Frame {
    double x = 43;
    int facing = 1;
    Room room;
    std::string_view pose = "stand", detail;
    double phase = 0;
    std::optional<double> splash;
    bool mouth_ball = false;
    Arrival arrival = Arrival::none;
    double fall_progress = 1, squash = 0;
};

// Empty script selects normal scheduling. A forced opening consumes whole
// routes, then hands the room back to the same scheduler without resetting.
struct Start {
    std::uint32_t seed = 0;
    Entry entry = Entry::ambient;
    std::vector<int> script;
};

std::optional<Start> scenario(std::string_view name, std::uint32_t seed);

class Scene {
public:
    explicit Scene(const Start& config);
    ~Scene();
    Scene(Scene&&) noexcept;
    Scene& operator=(Scene&&) noexcept;
    Scene(const Scene&) = delete;
    Scene& operator=(const Scene&) = delete;
    Frame at(double seconds);
    int route() const;
    std::uint64_t routes_started() const;
    // Advance to the retained ambient animation if the entrance is interrupted.
    void skip_arrival();

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

} // namespace chops::corner
