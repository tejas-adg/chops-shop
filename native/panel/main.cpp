#include "readings.hpp"

#include <gtk4-layer-shell.h>
#include <glib-unix.h>
#include <gtk/gtk.h>

#include <csignal>
#include <cstdio>
#include <initializer_list>
#include <string_view>

namespace {
using namespace chops::panel;
// The tray is empty. These small pictures label the sections, never buttons.
const char* tray[] = {
    "  oooooo  ",
    " o      o ",
    " o      o ",
    "o        o",
    "ooo    ooo",
    "o  ****  o",
    "o::::::::o",
    " oooooooo ",
    nullptr
};
const char* star[] = {
    "    o    ",
    "    *    ",
    "   o*o   ",
    "o*******o",
    "   o*o   ",
    "    *    ",
    "    o    ",
    nullptr
};
const char* screen[] = {
    " oooooooo ",
    "o        o",
    "o  :  *  o",
    "o     :  o",
    "o        o",
    " oooooooo ",
    "    ::    ",
    "  oooooo  ",
    nullptr
};

const char* rate[] = {
    "   oooo   ",
    "  o    o *",
    " o      **",
    " o     ***",
    " o        ",
    " o      o ",
    "  o    o  ",
    "   oooo   ",
    nullptr
};
// Four of five cells are filled for the fixed 80% preview.
const char* battery[] = {
    " ooooooo  ",
    "o       o ",
    "o ****: o:",
    "o ****: o:",
    "o ****: o:",
    "o       o ",
    " ooooooo  ",
    nullptr
};
const char* connected[] = {
    "   oooo   ",
    "   o**o   ",
    "   oooo   ",
    "    ::    ",
    " :::::::: ",
    " :      : ",
    "ooo    ooo",
    "o*o    o*o",
    "ooo    ooo",
    nullptr
};
const char* disconnected[] = {
    "   ::::   ",
    "   :  :   ",
    "   ::::   ",
    "   *  *   ",
    "    **    ",
    "   *  *   ",
    ":::    :::",
    ": :    : :",
    ":::    :::",
    nullptr
};
const char* unknown[] = {
    "   ****   ",
    "  *    *  ",
    "      *   ",
    "    **    ",
    "          ",
    "    *     ",
    ":::    :::",
    ": :    : :",
    ":::    :::",
    nullptr
};

constexpr auto style = R"css(
window.shop-panel {
    background: transparent;
    box-shadow: none;
    border: none;
}
.shop-panel .content {
    padding: 0 13px;
    color: #e8d5e9;
    font: 500 13px "Noto Sans", sans-serif;
    font-feature-settings: "tnum";
}
.shop-panel .empty {
    color: #bca3bf;
}
.shop-panel .time {
    font-size: 14px;
    font-weight: 700;
    color: #ffda9e;
}
)css";

void color(cairo_t* cr, unsigned rgb) {
    cairo_set_source_rgb(cr, (rgb >> 16) / 255., ((rgb >> 8) & 255) / 255., (rgb & 255) / 255.);
}

enum class Place { left, middle, right };

// Each surface runs to the screen edge. The same plum fades into the sky
// on exposed sides only. Keep the small pixel steps at the inner corners.
void frame(GtkDrawingArea*, cairo_t* cr, int w, int h, gpointer data) {
    auto place = static_cast<Place>(GPOINTER_TO_INT(data));
    auto layer = [&](int inset, double alpha) {
        cairo_set_source_rgba(cr, 40 / 255., 27 / 255., 48 / 255., alpha);
        auto band = [&](int y, int height, int cut) {
            int left  = place == Place::left  ? 0 : cut + inset;
            int right = place == Place::right ? w : w - cut - inset;
            cairo_rectangle(cr, left, y, right - left, height);
        };
        int bottom = h - inset;
        band(0, bottom - 5, 0);
        band(bottom - 5, 3, 3);
        band(bottom - 2, 2, 6);
        cairo_fill(cr);
    };
    layer(0, .24);
    layer(1, .52);
    layer(2, 1.);
}

void symbol(GtkDrawingArea*, cairo_t* cr, int w, int h, gpointer data) {
    auto rows = static_cast<const char* const*>(data);
    int height = 0;
    while (rows[height]) ++height;
    cairo_translate(cr, w / 2 - static_cast<int>(std::string_view(rows[0]).size()), h / 2 - height);
    for (int y = 0; y < height; ++y) {
        for (int x = 0; rows[y][x]; ++x) {
            const char c = rows[y][x];
            if (c == ' ') continue;
            color(cr, c == '*' ? 0xffcf8c : c == 'o' ? 0xc79fc8 : 0x816284);
            cairo_rectangle(cr, 2*x, 2*y, 2, 2);
            cairo_fill(cr);
        }
    }
}

GtkWidget* picture(GtkBox* box, const char** rows) {
    auto* icon = gtk_drawing_area_new();
    gtk_drawing_area_set_content_width(GTK_DRAWING_AREA(icon),
                                       2 * static_cast<int>(std::string_view(rows[0]).size()));
    gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(icon), symbol, rows, nullptr);
    gtk_box_append(box, icon);
    return icon;
}

GtkLabel* label(GtkBox* box, const char* text) {
    auto* item = gtk_label_new(text);
    gtk_box_append(box, item);
    return GTK_LABEL(item);
}

struct Panel {
    GtkApplication* app;
    GdkMonitor* monitor;
    GtkLabel* date = nullptr;
    GtkLabel* time = nullptr;
    GtkLabel* dimensions = nullptr;
    GtkLabel* frequency = nullptr;
    GtkWidget* network = nullptr;
    GNetworkMonitor* routes = nullptr; // GIO owns the default monitor.
    guint timer = 0;
    gulong geometry_signal = 0, refresh_signal = 0, route_signal = 0;

    GtkBox* section(Place place, const char* name) {
        auto* window = GTK_WINDOW(gtk_application_window_new(app));
        gtk_layer_init_for_window(window);
        gtk_layer_set_namespace(window, name);
        gtk_layer_set_monitor(window, monitor);
        gtk_layer_set_layer(window, GTK_LAYER_SHELL_LAYER_TOP);
        gtk_layer_set_keyboard_mode(window, GTK_LAYER_SHELL_KEYBOARD_MODE_NONE);
        gtk_layer_set_exclusive_zone(window, 0);
        gtk_layer_set_anchor(window, GTK_LAYER_SHELL_EDGE_TOP, TRUE);
        if (place != Place::middle) {
            auto edge = place == Place::left ? GTK_LAYER_SHELL_EDGE_LEFT : GTK_LAYER_SHELL_EDGE_RIGHT;
            gtk_layer_set_anchor(window, edge, TRUE);
        }
        gtk_window_set_decorated(window, FALSE);
        gtk_window_set_default_size(window, 1, 1);
        gtk_widget_add_css_class(GTK_WIDGET(window), "shop-panel");
        gtk_widget_set_focusable(GTK_WIDGET(window), FALSE);

        auto* overlay = gtk_overlay_new();
        auto* backdrop = gtk_drawing_area_new();
        gtk_drawing_area_set_content_height(GTK_DRAWING_AREA(backdrop), 36);
        gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(backdrop), frame,
                                       GINT_TO_POINTER(static_cast<int>(place)), nullptr);
        gtk_overlay_set_child(GTK_OVERLAY(overlay), backdrop);
        auto* box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 9);
        gtk_widget_add_css_class(box, "content");
        gtk_overlay_add_overlay(GTK_OVERLAY(overlay), box);
        gtk_overlay_set_measure_overlay(GTK_OVERLAY(overlay), box, TRUE);
        gtk_window_set_child(window, overlay);
        return GTK_BOX(box);
    }

    static void present(GtkBox* box) {
        auto* window = GTK_WINDOW(gtk_widget_get_root(GTK_WIDGET(box)));
        gtk_widget_realize(GTK_WIDGET(window));
        // Pointer events also pass through the painted parts of each read-only surface.
        auto* empty = cairo_region_create();
        gdk_surface_set_input_region(gtk_native_get_surface(GTK_NATIVE(window)), empty);
        cairo_region_destroy(empty);
        gtk_window_present(window);
    }

    static void output_changed(GdkMonitor* monitor, GParamSpec*, gpointer data) {
        auto& self = *static_cast<Panel*>(data);
        GdkRectangle r{};
        gdk_monitor_get_geometry(monitor, &r);
        set_reading(self.dimensions, resolution(r.width, r.height));
        set_reading(self.frequency, refresh(gdk_monitor_get_refresh_rate(monitor)));
    }

    static void route_changed(GNetworkMonitor* monitor, GParamSpec*, gpointer data) {
        auto& self = *static_cast<Panel*>(data);
        Route state = route(monitor);
        auto* rows = state == Route::present ? connected :
                     state == Route::absent ? disconnected : unknown;
        gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(self.network), symbol, rows, nullptr);
        gtk_accessible_update_property(GTK_ACCESSIBLE(self.network), GTK_ACCESSIBLE_PROPERTY_LABEL,
                                       route_description(state), -1);
        gtk_widget_queue_draw(self.network);
    }

    static gboolean tick(gpointer data) {
        auto& self = *static_cast<Panel*>(data);
        g_autoptr(GDateTime) now = g_date_time_new_now_local();
        g_autofree char* day = g_date_time_format(now, "%a, %b %-d");
        g_autofree char* clock = format_clock(now);
        gtk_label_set_text(self.date, day);
        gtk_label_set_text(self.time, clock);
        // Realign on every tick, including across midnight. No frame or second polling.
        int elapsed = g_date_time_get_second(now) * 1000 + g_date_time_get_microsecond(now) / 1000;
        self.timer = g_timeout_add(60001 - elapsed, tick, &self);
        return G_SOURCE_REMOVE;
    }

    static void activate(GtkApplication*, gpointer data) {
        auto& self = *static_cast<Panel*>(data);
        if (self.time) return;
        auto* left = self.section(Place::left, "chops-shop-tray");
        picture(left, tray);
        auto* empty = label(left, "No background apps");
        gtk_widget_add_css_class(GTK_WIDGET(empty), "empty");
        gtk_accessible_update_property(GTK_ACCESSIBLE(empty), GTK_ACCESSIBLE_PROPERTY_LABEL,
                                       "No apps in the background tray", -1);

        auto* middle = self.section(Place::middle, "chops-shop-clock");
        self.date = label(middle, "");
        picture(middle, star);
        self.time = label(middle, "");
        gtk_widget_add_css_class(GTK_WIDGET(self.time), "time");
        // Reserve the longest clock form even when the date is short.
        gtk_label_set_width_chars(self.time, 8);
        // Match the two label allocations without changing the star or padding.
        g_autoptr(GtkSizeGroup) sides = gtk_size_group_new(GTK_SIZE_GROUP_HORIZONTAL);
        gtk_size_group_add_widget(sides, GTK_WIDGET(self.date));
        gtk_size_group_add_widget(sides, GTK_WIDGET(self.time));
        tick(&self);

        auto* right = self.section(Place::right, "chops-shop-display");
        gtk_box_set_spacing(right, 15);
        auto pair = [right]() {
            auto* group = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
            gtk_box_append(right, group);
            return GTK_BOX(group);
        };
        auto* display = pair();
        picture(display, screen);
        self.dimensions = label(display, "");
        auto* mode = pair();
        picture(mode, rate);
        self.frequency = label(mode, "");
        auto* power = pair();
        picture(power, battery);
        set_reading(label(power, ""), preview_battery());
        self.network = picture(right, unknown);
        output_changed(self.monitor, nullptr, &self);
        self.geometry_signal = g_signal_connect(self.monitor, "notify::geometry",
                                                 G_CALLBACK(output_changed), &self);
        self.refresh_signal = g_signal_connect(self.monitor, "notify::refresh-rate",
                                                G_CALLBACK(output_changed), &self);
        self.routes = g_network_monitor_get_default();
        route_changed(self.routes, nullptr, &self);
        if (self.routes)
            self.route_signal = g_signal_connect(self.routes, "notify::network-available",
                                                  G_CALLBACK(route_changed), &self);

        for (auto* box : {left, middle, right}) present(box);
    }

    ~Panel() {
        if (timer) g_source_remove(timer);
        if (geometry_signal) g_signal_handler_disconnect(monitor, geometry_signal);
        if (refresh_signal) g_signal_handler_disconnect(monitor, refresh_signal);
        if (route_signal) g_signal_handler_disconnect(routes, route_signal);
    }
};
} // namespace

int main(int argc, char** argv) {
    if (argc != 1) {
        std::fputs("Usage: chops-shop-panel\n", stderr);
        return 2;
    }
    g_setenv("GSK_RENDERER", "cairo", FALSE);
    gdk_set_allowed_backends("wayland");
    if (!gtk_init_check() || !gtk_layer_is_supported()) {
        std::fputs("Panel requires Wayland with Layer Shell. Use the nested preview.\n", stderr);
        return 1;
    }
    auto* display = gdk_display_get_default();
    auto* outputs = gdk_display_get_monitors(display);
    g_autoptr(GdkMonitor) monitor = GDK_MONITOR(g_list_model_get_item(outputs, 0));
    if (!monitor) {
        std::fputs("Panel found no output.\n", stderr);
        return 1;
    }
    g_autoptr(GtkCssProvider) css = gtk_css_provider_new();
    gtk_css_provider_load_from_string(css, style);
    gtk_style_context_add_provider_for_display(display, GTK_STYLE_PROVIDER(css),
                                                GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    g_autoptr(GtkApplication) app = gtk_application_new("local.chopshop.Panel", G_APPLICATION_NON_UNIQUE);
    Panel panel{app, monitor};
    g_signal_connect(app, "activate", G_CALLBACK(Panel::activate), &panel);
    auto quit = [](gpointer instance) -> gboolean {
        g_application_quit(G_APPLICATION(instance));
        return G_SOURCE_CONTINUE;
    };
    auto term = g_unix_signal_add(SIGTERM, quit, app);
    auto interrupt = g_unix_signal_add(SIGINT, quit, app);
    int result = g_application_run(G_APPLICATION(app), argc, argv);
    g_source_remove(term);
    g_source_remove(interrupt);
    return result;
}
