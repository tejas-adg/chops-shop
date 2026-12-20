#include "../readings.hpp"

#include <cstdio>
#include <string_view>

using namespace chops::panel;

int main(int argc, char** argv) {
    if (argc == 2 && std::string_view(argv[1]) == "--labels") {
        // The compositor test supplies a private Wayland socket and GTK's test
        // accessibility backend. Exercise the actual labels after replacement.
        gtk_init();
        auto* label = GTK_LABEL(g_object_ref_sink(gtk_label_new("")));
        for (const auto& value : {resolution(1920, 1080), resolution(1280, 720),
                                  refresh(0), refresh(59940), refresh(60000), preview_battery()}) {
            set_reading(label, value);
            g_assert_cmpstr(gtk_label_get_text(label), ==, value.text.c_str());
            gtk_test_accessible_assert_property(label, GTK_ACCESSIBLE_PROPERTY_LABEL,
                                                value.description.c_str());
        }
        g_object_unref(label);
        std::puts("Verified GTK labels for both sizes, three refresh rates and the fixed battery");
        return 0;
    }

    auto check_time = [](int hour, int minute, const char* expected) {
        g_autoptr(GDateTime) local = g_date_time_new_local(2026, 12, 19, hour, minute, 0);
        g_autofree char* actual = format_clock(local);
        g_assert_cmpstr(actual, ==, expected);
    };
    check_time(0, 0, "12:00 AM");
    check_time(1, 3, "01:03 AM");
    check_time(9, 59, "09:59 AM");
    check_time(10, 0, "10:00 AM");
    check_time(11, 59, "11:59 AM");
    check_time(12, 0, "12:00 PM");
    check_time(13, 0, "01:00 PM");
    check_time(19, 3, "07:03 PM");
    check_time(23, 59, "11:59 PM");

    const auto battery = preview_battery();
    g_assert_true(battery.text == "80%" && battery.description == "Battery, 80 percent, fixed preview value");
    const auto full = resolution(1920, 1080);
    g_assert_true(full.text == "1080" && full.description == "Display size, 1920 by 1080 logical pixels");
    const auto small = resolution(1280, 720);
    g_assert_true(small.text == "720" && small.description == "Display size, 1280 by 720 logical pixels");
    g_assert_true(resolution(0, 1080).text == "—");
    g_assert_true(resolution(1920, 0).text == "—");
    g_assert_true(refresh(0).text == "— Hz");
    g_assert_true(refresh(-1).text == "— Hz");
    g_assert_true(refresh(60000).text == "60 Hz");
    g_assert_true(refresh(59940).text == "59.94 Hz");
    g_assert_true(refresh(75001).text == "75.001 Hz");
    g_assert_true(route(nullptr) == Route::unknown);
    // The base backend defaults to available even with no measured connection.
    g_assert_true(route(g_network_monitor_get_default()) == Route::unknown);
    g_assert_cmpstr(route_description(Route::absent), !=, route_description(Route::present));
    g_assert_cmpstr(route_description(Route::unknown), !=, route_description(Route::present));
}
