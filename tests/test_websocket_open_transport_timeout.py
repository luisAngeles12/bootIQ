import threading
import unittest
from unittest.mock import patch
import websocket
from iqoptionapi.api import IQOptionAPI
from iqoptionapi import global_value


class FakeSocket:
    def __init__(self):
        self.timeout = websocket.getdefaulttimeout()

    def settimeout(self, value):
        self.timeout = value


class FakeApp:
    def __init__(self, behavior):
        self.behavior = behavior
        self.sock = None
        self.keep_running = True
        self.observed = None
        self.stop = threading.Event()
        self.on_open = self.publish_open

    def publish_open(self):
        global_value.check_websocket_if_connect = 1

    def run_forever(self, **kwargs):
        self.sock = FakeSocket()
        self.observed = self.sock.timeout
        if self.behavior == "error":
            global_value.websocket_error_reason = "timed out"
            global_value.check_websocket_if_error = True
            return
        if self.behavior == "closed":
            global_value.check_websocket_if_connect = 0
            return
        if self.behavior == "late":
            self.stop.wait(2)
            self.on_open()
            return
        self.on_open()
        self.stop.wait(2)


class FakeClient:
    def __init__(self, app):
        self.wss = app


class TransportTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.original = websocket.getdefaulttimeout()
        self.addCleanup(websocket.setdefaulttimeout, self.original)
        websocket.setdefaulttimeout(None)
        self.api = IQOptionAPI("iqoption.com", "fake", "fake")

    def run_case(self, behavior, timeout=10):
        app = FakeApp(behavior)
        def close(timeout=2):
            app.stop.set()
            self.api.websocket_thread.join(timeout)
            return not self.api.websocket_thread.is_alive()
        with patch("iqoptionapi.api.WebsocketClient", return_value=FakeClient(app)), patch.object(self.api,"close",side_effect=close):
            result = self.api.start_websocket(timeout)
            close()
        self.assertFalse(self.api.websocket_thread.is_alive())
        return result, app

    def test_success_restores_socket_and_default(self):
        result, app = self.run_case("success")
        self.assertEqual(result, (True,None))
        self.assertEqual(app.observed,8.0)
        self.assertIsNone(app.sock.timeout)
        self.assertIsNone(websocket.getdefaulttimeout())

    def test_existing_shorter_timeout_preserved(self):
        websocket.setdefaulttimeout(3.0)
        result, app = self.run_case("success")
        self.assertTrue(result[0])
        self.assertEqual(app.observed,3.0)
        self.assertEqual(app.sock.timeout,3.0)
        self.assertEqual(websocket.getdefaulttimeout(),3.0)

    def test_transport_error_releases_thread(self):
        result, app = self.run_case("error")
        self.assertEqual(result,(False,"timed out"))
        self.assertEqual(app.observed,8.0)
        self.assertIsNone(websocket.getdefaulttimeout())

    def test_closed_before_open(self):
        result, app = self.run_case("closed")
        self.assertFalse(result[0])
        self.assertIsNone(websocket.getdefaulttimeout())

    def test_late_callback_cannot_publish_success(self):
        result, app = self.run_case("late",0.1)
        self.assertEqual(result,(False,"WEBSOCKET_OPEN_TIMEOUT"))
        self.assertIsNone(global_value.check_websocket_if_connect)
        self.assertFalse(app.keep_running)
        self.assertIsNone(websocket.getdefaulttimeout())

    def test_live_previous_thread_blocks_open(self):
        stop = threading.Event()
        thread = threading.Thread(target=stop.wait,daemon=True)
        thread.start()
        self.api.websocket_thread = thread
        try:
            with patch("iqoptionapi.api.WebsocketClient") as client:
                self.assertEqual(self.api.start_websocket(),(False,"WEBSOCKET_CLOSE_TIMEOUT"))
                client.assert_not_called()
        finally:
            stop.set()
            thread.join(1)

    def test_thread_start_failure_restores_default(self):
        app = FakeApp("success")
        with patch("iqoptionapi.api.WebsocketClient",return_value=FakeClient(app)), patch.object(threading.Thread,"start",side_effect=RuntimeError("start failed")):
            with self.assertRaisesRegex(RuntimeError,"start failed"):
                self.api.start_websocket()
        self.assertIsNone(websocket.getdefaulttimeout())


if __name__ == "__main__":
    unittest.main()
