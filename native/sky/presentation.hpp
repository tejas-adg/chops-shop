#pragma once

#include <gdk/gdk.h>
#include <cstdint>

struct wp_presentation;
struct wp_presentation_feedback;

namespace chops {

// Developer control mode only. Observe the next commit on the GTK surface.
// A missing timestamp, discarded buffer or absent protocol is not a receipt.
class Presentation {
public:
    struct Sample {
        std::uint64_t nanoseconds;
        std::uint64_t sequence;
        std::uint32_t flags;
    };
    using Callback = void (*)(void*, const Sample*);

    Presentation() = default;
    ~Presentation();
    Presentation(const Presentation&) = delete;
    Presentation& operator=(const Presentation&) = delete;

    bool connect(GdkDisplay* display);
    bool watch(GdkSurface* surface, Callback callback, void* data);
    bool pending() const { return feedback_ != nullptr; }

private:
    wp_presentation* protocol_ = nullptr;
    struct wp_presentation_feedback* feedback_ = nullptr;
    bool monotonic_ = false;
    Callback callback_ = nullptr;
    void* data_ = nullptr;
    void finish(const Sample* sample);
};

} // namespace chops
