#include "preview.hpp"
#include "presentation.hpp"
#include <time.h>

#include <gtk4-layer-shell.h>
#include <glib-unix.h>
#include <gtk/gtk.h>

#include <array>
#include <cerrno>
#include <cstdio>
#include <exception>
#include <memory>
#include <string_view>
#include <unistd.h>

namespace {
using namespace chops::corner;
using chops::Sky;

constexpr auto usage =
    "Usage: chops-shop-corner [WORLD] [--dev-case CASE] [--dev-corner-seed N]\n"
    "       [--dev-control | --dev-time-us T [--dev-png FILE [--dev-size WxH]]]\n"
    "WORLD is --world sky1-SEED-DENSITY-VARIATION or --world sky1-classic-SEED.\n"
    "Sky's --seed N|random, --density D, --variation V and --print-world also work.\n"
    "CASE can be ambient, scheduled, arrival, splash, patrol, furniture, nap, play,\n"
    "room or up to 64 comma-separated decimal test IDs in 0..899.\n"
    "T is elapsed microseconds from 0 to 604800000000. N is a uint32 Corner seed.\n"
    "Control replies acknowledge presentation. Wait for ready, then send one line\n"
    "at a time: reset [CASE N], frame T [bands B1 ... B48 | pulse US], quit.\n"
    "Bands are synthetic levels in [0,1]. Rewind only by resetting.\n";

std::uint64_t monotonic_ns() {
    timespec ts{};
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000000000ULL + ts.tv_nsec;
}

int capture(Preview& preview, const Options& o) {
    std::unique_ptr<cairo_surface_t, decltype(&cairo_surface_destroy)> image(
        cairo_image_surface_create(CAIRO_FORMAT_RGB24, o.width, o.height), cairo_surface_destroy);
    std::unique_ptr<cairo_t, decltype(&cairo_destroy)> cr(cairo_create(image.get()), cairo_destroy);
    preview.paint(cr.get(), o.width, o.height, *o.time_us, *o.time_us);
    g_autoptr(GFile) file = g_file_new_for_path(o.png);
    g_autoptr(GError) error = nullptr;
    g_autoptr(GFileOutputStream) out = g_file_create(file, G_FILE_CREATE_PRIVATE, nullptr, &error);
    if (!out) {
        g_printerr("Cannot create PNG: %s\n", error->message);
        return 1;
    }
    auto write_png = [](void* stream, const unsigned char* data, unsigned len) {
        return g_output_stream_write_all(G_OUTPUT_STREAM(stream), data, len, nullptr, nullptr, nullptr)
             ? CAIRO_STATUS_SUCCESS : CAIRO_STATUS_WRITE_ERROR;
    };
    auto status = cairo_surface_write_to_png_stream(image.get(), write_png, out);
    if (!g_output_stream_close(G_OUTPUT_STREAM(out), nullptr, &error) || status != CAIRO_STATUS_SUCCESS) {
        g_printerr("PNG write failed: %s\n", error ? error->message : cairo_status_to_string(status));
        g_file_delete(file, nullptr, nullptr);
        return 1;
    }
    g_print("png case=%s seed=%u time_us=%" G_GINT64_FORMAT " size=%dx%d world=%s\n",
            o.label.c_str(), o.corner_seed.value(), *o.time_us, o.width, o.height, chops::world_code(o.config).c_str());
    return 0;
}

// Only this Wayland host owns GTK, the timer and the opt-in stdin protocol.
struct Host {
    Preview& preview;
    Options& options;
    GtkApplication* app;
    GtkWidget* area = nullptr;
    guint timer = 0, input = 0, timeout = 0;
    int result = 0;

    std::int64_t started_us = 0, last_sky_step = -1, sky_us = 0;
    std::uint64_t input_ns = 0, paint_ns = 0;
    const char* request = "ready";
    std::uint64_t sequence = 0;
    std::string reset_id = "none";
    chops::Presentation presentation{};
    std::array<char, 4096> line{};
    std::size_t used = 0;

    void fail(const char* message) {
        result = 1;
        g_printerr("Corner: %s\n", message);
        g_application_quit(G_APPLICATION(app));
    }

    static gboolean refresh(gpointer data) {
        auto& h = *static_cast<Host*>(data);
        if (gtk_widget_get_mapped(h.area)) gtk_widget_queue_draw(h.area);
        return G_SOURCE_CONTINUE;
    }

    static void draw(GtkDrawingArea* widget, cairo_t* cr, int w, int h, gpointer data) {
        auto& host = *static_cast<Host*>(data);
        try {
            const auto now = g_get_monotonic_time();
            if (!host.started_us) host.started_us = now;
            const auto age = host.options.time_us.value_or(now - host.started_us);
            if (host.options.time_us) host.sky_us = age;
            else if (host.last_sky_step < 0 || age - host.last_sky_step >= Sky::refresh_ms * 1000LL) {
                host.last_sky_step = age;
                host.sky_us = g_get_real_time() - Sky::epoch_us;
            }
            host.preview.paint(cr, w, h, age, host.sky_us);
            if (host.options.control && host.request && !host.presentation.pending()) {
                host.paint_ns = monotonic_ns();
                auto* native = gtk_widget_get_native(GTK_WIDGET(widget));
                if (!host.presentation.watch(gtk_native_get_surface(native), presented, &host))
                    host.fail("cannot request presentation feedback");
            }
        } catch (const std::exception& e) {
            host.fail(e.what());
        }
    }

    static void presented(void* data, const chops::Presentation::Sample* sample) {
        auto& h = *static_cast<Host*>(data);
        if (!sample || !sample->nanoseconds) return h.fail("frame discarded or missing timestamp");
        const auto t = *h.options.time_us;
        g_print("%s seq=%" G_GUINT64_FORMAT " case=%s seed=%u time_us=%" G_GINT64_FORMAT
                " sky_us=%" G_GINT64_FORMAT " input_ns=%" G_GUINT64_FORMAT " paint_ns=%" G_GUINT64_FORMAT
                " presented_ns=%" G_GUINT64_FORMAT " frame=%" G_GUINT64_FORMAT
                " flags=%u size=%dx%d scale=%d world=%s reset_id=%s\n",
                h.request, ++h.sequence, h.options.label.c_str(), h.options.corner_seed.value(), t,
                h.sky_us, h.input_ns, h.paint_ns, sample->nanoseconds, sample->sequence, sample->flags,
                gtk_widget_get_width(h.area), gtk_widget_get_height(h.area),
                gtk_widget_get_scale_factor(h.area), chops::world_code(h.options.config).c_str(),
                h.reset_id.c_str());
        std::fflush(stdout);
        h.request = nullptr;
        g_source_remove(h.timeout);
        h.timeout = 0;
    }

    void schedule(const char* event) {
        request = event;
        // Headless VMs can pause for seconds during a long capture. This limit
        // applies only to a pending test receipt, never to the scene clock.
        timeout = g_timeout_add(30000, [](gpointer data) -> gboolean {
            auto& h = *static_cast<Host*>(data);
            h.timeout = 0;
            h.fail("timed out waiting for presentation");
            return G_SOURCE_REMOVE;
        }, this);
        gtk_widget_queue_draw(area);
    }

    void command(std::string_view text) {
        if (text == "quit") return g_application_quit(G_APPLICATION(app));
        if (request) return fail("wait for the previous receipt");
        input_ns = monotonic_ns();
        auto next = chops::corner::request(text, options);
        if (!next) {
            g_print("rejected time_us=%" G_GINT64_FORMAT "\n", *options.time_us);
            std::fflush(stdout);
            return;
        }
        preview.apply(*next);
        options.label = next->label;
        options.corner_seed = next->seed;
        options.time_us = next->us;
        if (next->action == Request::Action::reset) {
            g_autofree char* id = g_uuid_string_random();
            reset_id = id;
            schedule("reset");
        } else {
            schedule("frame");
        }
    }

    static gboolean receive(gint fd, GIOCondition, gpointer data) {
        auto& h = *static_cast<Host*>(data);
        auto count = read(fd, h.line.data() + h.used, h.line.size() - h.used);
        if (count < 0 && (errno == EINTR || errno == EAGAIN)) return G_SOURCE_CONTINUE;
        if (count <= 0) {
            if (count < 0 || h.used) h.fail("incomplete control input");
            else g_application_quit(G_APPLICATION(h.app));
            h.input = 0;
            return G_SOURCE_REMOVE;
        }
        h.used += static_cast<std::size_t>(count);
        std::string_view text(h.line.data(), h.used);
        const auto end = text.find('\n');
        if (end != text.npos) {
            try {
                if (end + 1 != h.used) h.fail("send one command at a time");
                else h.command(text.substr(0, end));
            } catch (const std::exception& e) {
                h.fail(e.what());
            }
            h.used = 0;
        } else if (h.used == h.line.size()) {
            h.fail("control line too long");
        }
        return G_SOURCE_CONTINUE;
    }

    static void activate(GtkApplication* app, gpointer data) {
        auto& h = *static_cast<Host*>(data);
        if (h.area) return;
        auto* window = GTK_WINDOW(gtk_application_window_new(app));
        gtk_layer_init_for_window(window);
        gtk_layer_set_namespace(window, "chops-shop-corner");
        gtk_layer_set_layer(window, GTK_LAYER_SHELL_LAYER_BACKGROUND);
        gtk_layer_set_keyboard_mode(window, GTK_LAYER_SHELL_KEYBOARD_MODE_NONE);
        gtk_layer_set_exclusive_zone(window, -1);
        for (auto edge : {GTK_LAYER_SHELL_EDGE_LEFT, GTK_LAYER_SHELL_EDGE_RIGHT,
                          GTK_LAYER_SHELL_EDGE_TOP, GTK_LAYER_SHELL_EDGE_BOTTOM})
            gtk_layer_set_anchor(window, edge, TRUE);
        gtk_window_set_decorated(window, FALSE);
        gtk_widget_set_focusable(GTK_WIDGET(window), FALSE);
        h.area = gtk_drawing_area_new();
        gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(h.area), draw, &h, nullptr);
        gtk_window_set_child(window, h.area);
        gtk_widget_realize(GTK_WIDGET(window));
        auto* input_region = cairo_region_create();
        gdk_surface_set_input_region(gtk_native_get_surface(GTK_NATIVE(window)), input_region);
        cairo_region_destroy(input_region);
        if (h.options.control) {
            h.input_ns = monotonic_ns();
            const auto watch = static_cast<GIOCondition>(G_IO_IN | G_IO_HUP | G_IO_ERR);
            h.input = g_unix_fd_add(STDIN_FILENO, watch, receive, &h);
            h.schedule("ready");
        } else if (!h.options.time_us) {
            h.timer = g_timeout_add(refresh_ms, refresh, &h);
        }
        gtk_window_present(window);
    }

    ~Host() {
        for (auto id : {timer, input, timeout}) if (id) g_source_remove(id);
    }
};

int run(Preview& preview, Options& opts, char** argv) {
    // A stock Layer Shell client also loses its DMA-BUF connection with
    // automatic GL in the reference VM. Keep explicit renderer overrides.
    g_setenv("GSK_RENDERER", "cairo", FALSE);
    gdk_set_allowed_backends("wayland");
    if (!gtk_init_check() || !gtk_layer_is_supported()) {
        g_printerr("Corner requires a Wayland compositor with Layer Shell. Check WAYLAND_DISPLAY.\n");
        return 1;
    }
    g_autoptr(GtkApplication) app = gtk_application_new("local.chopshop.Corner", G_APPLICATION_NON_UNIQUE);
    Host host{preview, opts, app};
    if (opts.control && !host.presentation.connect(gdk_display_get_default())) {
        g_printerr("Corner control requires Wayland presentation feedback on CLOCK_MONOTONIC.\n");
        return 1;
    }
    g_signal_connect(app, "activate", G_CALLBACK(Host::activate), &host);
    auto quit = [](gpointer data) -> gboolean {
        g_application_quit(G_APPLICATION(data));
        return G_SOURCE_CONTINUE;
    };
    auto term = g_unix_signal_add(SIGTERM, quit, app);
    auto interrupt = g_unix_signal_add(SIGINT, quit, app);
    char* gtk_args[] = {argv[0], nullptr};
    int status = g_application_run(G_APPLICATION(app), 1, gtk_args);
    g_source_remove(term);
    g_source_remove(interrupt);
    return host.result ? host.result : status;
}
} // namespace

int main(int argc, char** argv) {
    Options options;
    if (argc == 2 && std::string_view(argv[1]) == "--help") {
        std::fputs(usage, stdout);
        return 0;
    }
    if (!parse(argc, argv, options)) {
        if (options.unsupported_revision)
            std::fputs("Unsupported Sky revision. This build reads sky1 codes only.\n", stderr);
        std::fputs(usage, stderr);
        return 2;
    }
    try {
        if (options.random_seed) {
            const std::uint64_t upper = g_random_int();
            options.config.seed = (upper << 32) | g_random_int();
        }
        if (options.print_world) {
            g_print("%s\n", chops::world_code(options.config).c_str());
            return 0;
        }
        if (!options.png && !options.control &&
            options.config.version == chops::SkyConfig::Version::sky1) {
            g_print("Sky world %s\n", chops::world_code(options.config).c_str());
            std::fflush(stdout);
        }
        if (!options.corner_seed) options.corner_seed = g_random_int();
        Preview preview(options);
        return options.png ? capture(preview, options) : run(preview, options, argv);
    } catch (const std::exception& e) {
        g_printerr("Corner: %s\n", e.what());
        return 1;
    }
}
