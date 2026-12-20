#include "options.hpp"
#include "presentation.hpp"
#include "sky.hpp"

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
using chops::Options;
using chops::Sky;

constexpr auto usage =
    "Usage: chops-shop-sky [WORLD] [--dev-control | --dev-time-us T]\n"
    "       chops-shop-sky [WORLD] --print-world\n"
    "       chops-shop-sky [WORLD] --dev-time-us T --dev-png FILE [--dev-size WxH]\n"
    "Use --world sky1-SEED-DENSITY-VARIATION or --world sky1-classic-SEED.\n"
    "Or choose custom settings individually:\n"
    "  --seed N|random   unsigned 64-bit decimal seed, default 514929\n"
    "  --density D       0..200 percent (default 100, zero is clear violet)\n"
    "  --variation V     0..200 percent (default 100, zero is uniform)\n"
    "With no world, keep the original Sky. --dev-seed N selects its uint32 layout.\n"
    "T is nonnegative microseconds since 2000-01-01 12:00:00 UTC.\n"
    "In control mode wait for ready. Send reset [N|WORLD_CODE|classic], frame T,\n"
    "share or quit on stdin. Wait for each reply before continuing.\n"
    "share and rejected replies preserve the current frame and do not present.\n";

std::string world_fields(const chops::SkyConfig& cfg) {
    if (cfg.version == chops::SkyConfig::Version::classic) return {};
    return " density=" + std::to_string(cfg.density) + " variation=" +
        std::to_string(cfg.variation) + " world=" + chops::world_code(cfg);
}

int capture(Sky& sky, const Options& o) {
    std::unique_ptr<cairo_surface_t, decltype(&cairo_surface_destroy)> image(
        cairo_image_surface_create(CAIRO_FORMAT_RGB24, o.width, o.height), cairo_surface_destroy);
    std::unique_ptr<cairo_t, decltype(&cairo_destroy)> cr(cairo_create(image.get()), cairo_destroy);
    sky.paint(cr.get(), o.width, o.height, *o.time_us);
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
    g_print("png seed=%" G_GUINT64_FORMAT " time_us=%" G_GINT64_FORMAT " tick=%" G_GINT64_FORMAT
            " size=%dx%d%s\n", o.config.seed, *o.time_us, Sky::tick_at(*o.time_us),
            o.width, o.height, world_fields(o.config).c_str());
    return 0;
}

// Only this Wayland host owns GTK, the timer and the opt-in stdin protocol.
struct Host {
    Sky& sky;
    Options& options;
    GtkApplication* app;
    GtkWidget* area = nullptr;
    guint timer = 0, input = 0, timeout = 0;
    int result = 0;

    const char* request = "ready";
    std::uint64_t sequence = 0;
    chops::Presentation presentation{};
    std::array<char, 80> line{};
    std::size_t used = 0;

    void fail(const char* message) {
        result = 1;
        g_printerr("Sky: %s\n", message);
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
            const auto time = host.options.time_us ? *host.options.time_us
                                                   : g_get_real_time() - Sky::epoch_us;
            host.sky.paint(cr, w, h, time);
            if (host.options.control && host.request && !host.presentation.pending()) {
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
        g_print("%s seq=%" G_GUINT64_FORMAT " seed=%" G_GUINT64_FORMAT " time_us=%" G_GINT64_FORMAT
                " tick=%" G_GINT64_FORMAT " frame=%" G_GUINT64_FORMAT
                " presented_ns=%" G_GUINT64_FORMAT " flags=%u size=%dx%d scale=%d%s\n",
                h.request, ++h.sequence, h.options.config.seed, t, Sky::tick_at(t),
                sample->sequence, sample->nanoseconds, sample->flags,
                gtk_widget_get_width(h.area), gtk_widget_get_height(h.area),
                gtk_widget_get_scale_factor(h.area), world_fields(h.options.config).c_str());
        std::fflush(stdout);
        h.request = nullptr;
        g_source_remove(h.timeout);
        h.timeout = 0;
    }

    void schedule(const char* event) {
        request = event;
        timeout = g_timeout_add(5000, [](gpointer data) -> gboolean {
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
        if (text == "share") {
            g_print("share world=%s time_us=%" G_GINT64_FORMAT "\n",
                    chops::world_code(options.config).c_str(), *options.time_us);
            std::fflush(stdout);
            return;
        }
        auto next = options.config;
        if (chops::parse_reset(text, next)) {
            sky.reset(next);
            options.config = next;
            options.time_us = 0;
            schedule("reset");
        } else if (text.substr(0, 9) == "reset sky") {
            // Reject the pasted token without resetting the active field or clock.
            const bool unknown = chops::unsupported_revision(text.substr(6));
            g_print("rejected reason=%s supported=sky1 world=%s time_us=%" G_GINT64_FORMAT "\n",
                    unknown ? "unsupported-revision" : "invalid-code",
                    chops::world_code(options.config).c_str(), *options.time_us);
            std::fflush(stdout);
        } else if (text.substr(0, 6) == "frame " && chops::number(text.substr(6), *options.time_us)) {
            schedule("frame");
        } else {
            fail("expected reset [N|WORLD_CODE|classic], frame T, share or quit");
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
        gtk_layer_set_namespace(window, "chops-shop-sky");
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
            h.options.time_us = 0;
            const auto watch = static_cast<GIOCondition>(G_IO_IN | G_IO_HUP | G_IO_ERR);
            h.input = g_unix_fd_add(STDIN_FILENO, watch, receive, &h);
            h.schedule("ready");
        } else if (!h.options.time_us) {
            h.timer = g_timeout_add(Sky::refresh_ms, refresh, &h);
        }
        gtk_window_present(window);
    }

    ~Host() {
        for (auto id : {timer, input, timeout}) if (id) g_source_remove(id);
    }
};

int run(Sky& sky, Options& opts, char** argv) {
    // A stock Layer Shell client also loses its DMA-BUF connection with
    // automatic GL in the reference VM. Keep explicit renderer overrides.
    g_setenv("GSK_RENDERER", "cairo", FALSE);
    gdk_set_allowed_backends("wayland");
    if (!gtk_init_check() || !gtk_layer_is_supported()) {
        g_printerr("Sky requires a Wayland compositor with Layer Shell. Check WAYLAND_DISPLAY.\n");
        return 1;
    }
    g_autoptr(GtkApplication) app = gtk_application_new("local.chopshop.Sky", G_APPLICATION_NON_UNIQUE);
    Host host{sky, opts, app};
    if (opts.control && !host.presentation.connect(gdk_display_get_default())) {
        g_printerr("Sky control requires Wayland presentation feedback on CLOCK_MONOTONIC.\n");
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
    if (!chops::parse_options(argc, argv, options)) {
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
        Sky sky(options.config);
        return options.png ? capture(sky, options) : run(sky, options, argv);
    } catch (const std::exception& e) {
        g_printerr("Sky: %s\n", e.what());
        return 1;
    }
}
