"""Bridge logind's bounded shutdown delay to the live kiosk's draw loop.

No power operation is issued here. Closing the delay FD lets logind continue;
the kernel's final shutdown and filesystem teardown happen after this window.
"""
import os
import time

from gi.repository import Gio, GLib

LOGIN = "org.freedesktop.login1"
PATH = "/org/freedesktop/login1"
MANAGER = LOGIN + ".Manager"
RELEASE_DEADLINE = 24.8


class PowerLifecycle:
    def __init__(self, begin, release, ready, cancel):
        self.begin = begin
        self.release = release
        self.ready = ready
        self.cancel = cancel
        self.fd = None
        self.generation = 0
        self.preparing = False
        self.started = None
        self.wait_id = 0
        self.owner = None
        Gio.bus_get(Gio.BusType.SYSTEM, None, self._connected, None)

    @staticmethod
    def _note(message):
        print("chop-shop-power: " + message, flush=True)

    def _connected(self, _source, result, _data):
        try:
            self.bus = Gio.bus_get_finish(result)
        except GLib.Error as exc:
            self._note(f"unavailable ({exc.message}); normal shutdown unaffected")
            return
        self.bus.signal_subscribe(
            LOGIN, MANAGER, "PrepareForShutdown", PATH, None,
            Gio.DBusSignalFlags.NONE, self._signal, None,
        )
        Gio.bus_watch_name_on_connection(
            self.bus, LOGIN, Gio.BusNameWatcherFlags.NONE, self._appeared, self._vanished,
        )

    def _appeared(self, _connection, _name, owner):
        self.owner = owner
        self._inhibit()

    def _inhibit(self):
        if self.owner is None or self.fd is not None or self.preparing:
            return
        self.bus.call_with_unix_fd_list(
            self.owner, PATH, MANAGER, "Inhibit",
            GLib.Variant("(ssss)", (
                "shutdown", "Chop's Shop", "Finish the closing iris", "delay",
            )),
            GLib.VariantType.new("(h)"), Gio.DBusCallFlags.NONE,
            2000, None, None, self._inhibited, self.generation,
        )

    def _inhibited(self, connection, result, generation):
        try:
            reply, fds = connection.call_with_unix_fd_list_finish(result)
            fd = fds.get(reply.unpack()[0])
            os.set_inheritable(fd, False)
        except (GLib.Error, OSError) as exc:
            if generation == self.generation:
                self._note(f"delay not acquired ({exc}); normal shutdown unaffected")
            return
        if generation != self.generation or self.fd is not None:
            os.close(fd)
            return
        self.fd = fd
        self._note("shutdown delay armed")

    def _drop(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)

    def _vanished(self, _connection, _name):
        self.owner = None
        self._reset()

    def _reset(self):
        self.generation += 1
        if self.wait_id:
            GLib.source_remove(self.wait_id)
            self.wait_id = 0
        self._drop()
        if self.preparing:
            self.preparing = False
            self.started = None
            self.cancel()

    def _signal(self, _connection, _sender, _path, _interface, _signal, args, _data):
        if not args.unpack()[0]:
            self._reset()
            self._inhibit()
            return
        if self.preparing:
            return
        self.preparing = True
        self.started = time.monotonic()
        self._note("logind preparing; closing the Shop")
        try:
            self.begin()
            self.wait_id = GLib.timeout_add(25, self._wait_for_app)
        except Exception as exc:
            self._note(f"animation unavailable ({type(exc).__name__})")
            self._drop()

    def _wait_for_app(self):
        try:
            ready = self.ready()
        except Exception:
            ready = False
        if not ready and time.monotonic() - self.started < RELEASE_DEADLINE:
            return GLib.SOURCE_CONTINUE
        self.wait_id = 0
        self._note("Shop feeds idle" if ready else "handoff deadline reached; not holding up shutdown")
        try:
            self.release()
        except Exception as exc:
            self._note(f"iris unavailable ({type(exc).__name__})")
            self._drop()
        return GLib.SOURCE_REMOVE

    def final_frame(self):
        """Called after GTK has painted the final violet frames."""
        if not self.preparing:
            return
        self._drop()
        self._note("violet frame painted; handed back to logind")
