"""Integration test over an isolated D-Bus; this never requests system power."""
import os
import select
import time
from gi.repository import Gio, GLib
import shop_power as sp

if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") or (
    os.environ.get("DBUS_SESSION_BUS_ADDRESS") != os.environ.get("DBUS_SYSTEM_BUS_ADDRESS")
):
    raise SystemExit("Run this test on a private bus with dbus-run-session; see the test command.")
sp.RELEASE_DEADLINE = .26
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
interface = Gio.DBusNodeInfo.new_for_xml(f"""
<node><interface name='{sp.MANAGER}'><method name='Inhibit'>
  <arg type='s' direction='in'/><arg type='s' direction='in'/>
  <arg type='s' direction='in'/><arg type='s' direction='in'/>
  <arg type='h' direction='out'/>
</method><signal name='PrepareForShutdown'><arg type='b'/></signal>
</interface></node>""").interfaces[0]

pipes = []
events = []
allowed = False

def inhibit(_bus, _sender, _path, _interface, method, args, invocation):
    assert method == "Inhibit"
    assert args.unpack()[::3] == ("shutdown", "delay")
    reader, writer = os.pipe()
    pipes.append(reader)
    fds = Gio.UnixFDList.new()
    idx = fds.append(writer)
    os.close(writer)
    invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (idx,)), fds)

reg = bus.register_object(sp.PATH, interface, inhibit, None, None)
owner = Gio.bus_own_name_on_connection(bus, sp.LOGIN, Gio.BusNameOwnerFlags.NONE, None, None)

def until(cond):
    end = time.monotonic() + 2.5
    loop = GLib.MainContext.default()
    while not cond():
        assert time.monotonic() < end, (events, power.fd)
        while loop.pending():
            loop.iteration(False)
        time.sleep(.003)

def signal(preparing):
    bus.emit_signal(None, sp.PATH, sp.MANAGER, "PrepareForShutdown",
                    GLib.Variant("(b)", (preparing,)))

def mark(msg):
    events.append(msg)

def eof(fd):
    return bool(select.select([fd], [], [], 0)[0]) and os.read(fd, 1) == b""

power = sp.PowerLifecycle(lambda: mark("dim"), lambda: mark("iris"),
                          lambda: allowed, lambda: mark("cancel"))
until(lambda: power.fd is not None)
assert len(pipes) == 1 and not eof(pipes[0])
signal(True)
until(lambda: "dim" in events)
assert events == ["dim"]
assert not eof(pipes[0])
allowed = True
until(lambda: "iris" in events)
assert not eof(pipes[0]), "Inhibitor must survive until violet has been painted"
power.final_frame()
until(lambda: eof(pipes[0]))
signal(False)
until(lambda: power.fd is not None and len(pipes) == 2)
assert events == ["dim", "iris", "cancel"]
allowed = False
signal(True)
until(lambda: events.count("dim") == 2)
until(lambda: events.count("iris") == 2)
assert time.monotonic() - power.started >= sp.RELEASE_DEADLINE
assert not eof(pipes[1])
power.final_frame()
until(lambda: eof(pipes[1]))
signal(False)
until(lambda: power.fd is not None and len(pipes) == 3)
signal(True)
until(lambda: events.count("dim") == 3)
signal(False)
until(lambda: events.count("cancel") == 3 and len(pipes) == 4 and power.fd is not None)
assert not power.preparing and not power.wait_id
assert events.count("iris") == 2 and not eof(pipes[3])
print("POWER_LIFECYCLE_OK")
