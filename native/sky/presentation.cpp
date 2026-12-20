#include "presentation.hpp"
#include "presentation-time-client.h"
#include <gdk/wayland/gdkwayland.h>

#include <cstring>
#include <ctime>

namespace chops {

bool Presentation::connect(GdkDisplay* display) {
    static const wp_presentation_listener clock_listener{
        [](void* p, wp_presentation*, std::uint32_t clock) {
            static_cast<Presentation*>(p)->monotonic_ = clock == CLOCK_MONOTONIC;
        }
    };
    static const wl_registry_listener globals{
        [](void* p, wl_registry* registry, std::uint32_t id, const char* name, std::uint32_t) {
            if (std::strcmp(name, wp_presentation_interface.name) != 0) return;
            auto& self = *static_cast<Presentation*>(p);
            self.protocol_ = static_cast<wp_presentation*>(
                wl_registry_bind(registry, id, &wp_presentation_interface, 1));
            if (self.protocol_) wp_presentation_add_listener(self.protocol_, &clock_listener, p);
        },
        [](void*, wl_registry*, std::uint32_t) {}
    };
    auto* connection = gdk_wayland_display_get_wl_display(display);
    auto* registry = wl_display_get_registry(connection);
    if (!registry) return false;
    wl_registry_add_listener(registry, &globals, this);
    // The first round trip advertises globals, the second returns clock_id.
    bool ok = wl_display_roundtrip(connection) >= 0 && protocol_
           && wl_display_roundtrip(connection) >= 0 && monotonic_;
    wl_registry_destroy(registry);
    return ok;
}

bool Presentation::watch(GdkSurface* surface, Callback callback, void* data) {
    using Feedback = struct wp_presentation_feedback;
    static const wp_presentation_feedback_listener events{
        [](void*, Feedback*, wl_output*) {},
        [](void* p, Feedback*, std::uint32_t hi, std::uint32_t lo, std::uint32_t ns,
           std::uint32_t, std::uint32_t seq_hi, std::uint32_t seq_lo, std::uint32_t flags) {
            auto seconds = (std::uint64_t{hi} << 32) | lo;
            Sample sample{seconds * 1000000000 + ns, (std::uint64_t{seq_hi} << 32) | seq_lo, flags};
            static_cast<Presentation*>(p)->finish(&sample);
        },
        [](void* p, Feedback*) { static_cast<Presentation*>(p)->finish(nullptr); }
    };
    auto* wl_surface = gdk_wayland_surface_get_wl_surface(surface);
    if (!wl_surface || !protocol_ || pending()) return false;
    callback_ = callback;
    data_ = data;
    feedback_ = wp_presentation_feedback(protocol_, wl_surface);
    return feedback_ && wp_presentation_feedback_add_listener(feedback_, &events, this) == 0;
}

void Presentation::finish(const Sample* sample) {
    wp_presentation_feedback_destroy(feedback_);
    feedback_ = nullptr;
    callback_(data_, sample);
}

Presentation::~Presentation() {
    if (feedback_) wp_presentation_feedback_destroy(feedback_);
    if (protocol_) wp_presentation_destroy(protocol_);
}

} // namespace chops
