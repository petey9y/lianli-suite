import time, threading
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, Gst
from PIL import Image

Gst.init(None)

class WaylandDesktopMirror:
    def __init__(self):
        self._lock = threading.Lock()
        self._latest_im = None
        self._pipeline = None
        self._session_handle = None
        self._bus = None
        self._running = False
        self._starting = False

    def is_running(self) -> bool:
        return self._running or self._starting

    def get_frame(self):
        with self._lock:
            return self._latest_im.copy() if self._latest_im is not None else None

    def start(self):
        if self._running or self._starting:
            return
        self._starting = True
        threading.Thread(target=self._portal_handshake, daemon=True).start()

    def stop(self):
        self._running = False
        self._starting = False
        if self._pipeline is not None:
            try:
                self._pipeline.set_state(Gst.State.NULL)
            except Exception:
                pass
            self._pipeline = None
        if self._bus is not None and self._session_handle:
            try:
                self._bus.call_sync(
                    "org.freedesktop.portal.Desktop",
                    self._session_handle,
                    "org.freedesktop.portal.Session",
                    "Close",
                    None, None, Gio.DBusCallFlags.NONE, 1000, None
                )
            except Exception:
                pass
        self._session_handle = None
        with self._lock:
            self._latest_im = None

    def _portal_handshake(self):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self._bus = bus
            sender = bus.get_unique_name().replace(":", "").replace(".", "_")
            tok = f"ll_sc_{int(time.monotonic()*1000)}"
            req_path = f"/org/freedesktop/portal/desktop/request/{sender}/{tok}"
            loop = GLib.MainLoop()
            res_box = {"code": 2, "results": None}

            def _on_resp(_conn, _sender, _path, _iface, _sig, params):
                code, results = params.unpack()
                res_box["code"] = code
                res_box["results"] = results
                loop.quit()

            sub_id = bus.signal_subscribe(
                "org.freedesktop.portal.Desktop",
                "org.freedesktop.portal.Request",
                "Response",
                req_path,
                None,
                Gio.DBusSignalFlags.NO_MATCH_RULE,
                _on_resp
            )

            # 1. CreateSession
            opts = GLib.Variant("a{sv}", {
                "handle_token": GLib.Variant("s", tok),
                "session_handle_token": GLib.Variant("s", f"sess_{tok}")
            })
            bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.ScreenCast", "CreateSession", GLib.Variant.new_tuple(opts), None, Gio.DBusCallFlags.NONE, 5000, None)
            loop.run()
            bus.signal_unsubscribe(sub_id)
            if res_box["code"] != 0 or not res_box["results"]:
                self._starting = False
                return
            sess_path = res_box["results"]["session_handle"]
            self._session_handle = sess_path

            # 2. SelectSources (Monitor or Window, cursor embedded)
            tok2 = f"ll_sel_{int(time.monotonic()*1000)}"
            req2 = f"/org/freedesktop/portal/desktop/request/{sender}/{tok2}"
            res_box["code"] = 2
            sub2 = bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response", req2, None, Gio.DBusSignalFlags.NO_MATCH_RULE, _on_resp)
            sel_opts = {
                "handle_token": GLib.Variant("s", tok2),
                "types": GLib.Variant("u", 3),
                "multiple": GLib.Variant("b", False),
                "cursor_mode": GLib.Variant("u", 2)
            }
            bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.ScreenCast", "SelectSources", GLib.Variant("(oa{sv})", (sess_path, sel_opts)), None, Gio.DBusCallFlags.NONE, 5000, None)
            loop.run()
            bus.signal_unsubscribe(sub2)
            if res_box["code"] != 0:
                self.stop()
                return

            # 3. Start (opens GNOME native Screen/Window Share dialog)
            tok3 = f"ll_go_{int(time.monotonic()*1000)}"
            req3 = f"/org/freedesktop/portal/desktop/request/{sender}/{tok3}"
            res_box["code"] = 2
            sub3 = bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response", req3, None, Gio.DBusSignalFlags.NO_MATCH_RULE, _on_resp)
            st_opts = {"handle_token": GLib.Variant("s", tok3)}
            bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.ScreenCast", "Start", GLib.Variant("(osa{sv})", (sess_path, "", st_opts)), None, Gio.DBusCallFlags.NONE, 60000, None)
            loop.run()
            bus.signal_unsubscribe(sub3)
            if res_box["code"] != 0 or not res_box["results"].get("streams"):
                self.stop()
                return

            first_stream = next(iter(res_box["results"]["streams"]))
            node_id = next(iter(first_stream))

            # 4. OpenPipeWireRemote -> launch GStreamer pipewiresrc appsink
            ret, fd_list = bus.call_with_unix_fd_list_sync(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.ScreenCast",
                "OpenPipeWireRemote",
                GLib.Variant("(oa{sv})", (sess_path, {})),
                None, Gio.DBusCallFlags.NONE, 5000, None, None
            )
            fd_idx = ret.unpack()[0]
            pw_fd = fd_list.get(fd_idx)

            pipe_str = f"pipewiresrc fd={pw_fd} path={node_id} do-timestamp=true keepalive-time=1000 ! videoconvert ! video/x-raw,format=RGB ! appsink name=sink emit-signals=true max-buffers=1 drop=true"
            pipeline = Gst.parse_launch(pipe_str)
            sink = pipeline.get_by_name("sink")

            def _on_sample(appsink):
                sample = appsink.emit("pull-sample")
                if sample:
                    buf = sample.get_buffer()
                    caps = sample.get_caps().get_structure(0)
                    w, h = caps.get_value("width"), caps.get_value("height")
                    ok, mapinfo = buf.map(Gst.MapFlags.READ)
                    if ok:
                        try:
                            im = Image.frombytes("RGB", (w, h), bytes(mapinfo.data))
                            with self._lock:
                                self._latest_im = im
                        finally:
                            buf.unmap(mapinfo)
                return Gst.FlowReturn.OK

            sink.connect("new-sample", _on_sample)
            self._pipeline = pipeline
            self._running = True
            self._starting = False
            pipeline.set_state(Gst.State.PLAYING)
        except Exception as _ex:
            import traceback; traceback.print_exc()
            self.stop()
