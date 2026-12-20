#pragma once

#include <gtk/gtk.h>
#include <string>

namespace chops::panel {

// Keep the suffix uppercase even when the locale's %p is empty or lowercase.
inline char* format_clock(GDateTime* local) {
    return g_date_time_format(local, g_date_time_get_hour(local) < 12 ? "%I:%M AM" : "%I:%M PM");
}

struct Readout {
    std::string text;
    std::string description;
};

inline void set_reading(GtkLabel* target, const Readout& value) {
    gtk_label_set_text(target, value.text.c_str());
    gtk_accessible_update_property(GTK_ACCESSIBLE(target), GTK_ACCESSIBLE_PROPERTY_LABEL,
                                   value.description.c_str(), -1);
}

inline Readout preview_battery() {
    return {"80%", "Battery, 80 percent, fixed preview value"};
}

inline Readout resolution(int width, int height) {
    if (width <= 0 || height <= 0) return {"—", "Display dimensions unavailable"};
    return {std::to_string(height),
            "Display size, " + std::to_string(width) + " by " + std::to_string(height) + " logical pixels"};
}

// GDK reports the output mode in millihertz. Preserve fractions without
// suggesting any precision beyond that of the advertised mode.
inline Readout refresh(int millihertz) {
    if (millihertz <= 0) return {"— Hz", "Output refresh rate unavailable"};
    auto number = std::to_string(millihertz / 1000);
    if (millihertz % 1000) {
        number += "." + std::to_string(1000 + millihertz % 1000).substr(1);
        while (number.back() == '0') number.pop_back();
    }
    return {number + " Hz", "Output refresh rate, " + number + " hertz"};
}

enum class Route { unknown, absent, present };

inline Route route(GNetworkMonitor* monitor) {
    // GIO's base fallback assumes connectivity. It has no observed routes.
    if (!monitor) return Route::unknown;
    auto* point = g_io_extension_point_lookup(G_NETWORK_MONITOR_EXTENSION_POINT_NAME);
    auto* base = point ? g_io_extension_point_get_extension_by_name(point, "base") : nullptr;
    if (!base || G_OBJECT_TYPE(monitor) == g_io_extension_get_type(base)) return Route::unknown;
    return g_network_monitor_get_network_available(monitor) ? Route::present : Route::absent;
}

inline const char* route_description(Route state) {
    switch (state) {
    case Route::present: return "Local network, default route available";
    case Route::absent: return "Local network, no default route";
    default: return "Local network status unavailable";
    }
}
} // namespace chops::panel
