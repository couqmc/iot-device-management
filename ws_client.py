import json
import threading
from typing import Callable, Optional

from websocket import WebSocketApp
from utilities import validate_handshake_payload, HANDSHAKE_CONFIG


class WebSocketManager:
    def __init__(
        self,
        logger,
        on_message: Optional[Callable[[str], None]] = None,
        on_status_change: Optional[Callable[[bool], None]] = None,
    ) -> None:
        self.logger = logger
        self.on_message = on_message
        self.on_status_change = on_status_change
        self.ws_app = None
        self.ws_thread = None
        self.connected = False
        self.handshake_sent = False

    def connect(self, ws_url: str) -> None:
        if self.connected:
            self.logger.log("WebSocket is already connected.")
            return

        if not ws_url:
            self.logger.log("WebSocket URL is empty.")
            return

        self.logger.log(f"Connecting to WebSocket: {ws_url}")

        def run_ws() -> None:
            self.ws_app = WebSocketApp(
                ws_url,
                on_open=self._on_open,
                on_message=self._on_message,
                on_error=self._on_error,
                on_close=self._on_close,
            )
            try:
                self.ws_app.run_forever()
            except Exception as exc:
                self.logger.log(f"WebSocket run_forever exception: {exc}")

        self.ws_thread = threading.Thread(target=run_ws, daemon=True)
        self.ws_thread.start()

    def disconnect(self) -> None:
        if self.ws_app is None:
            self.logger.log("No active WebSocket connection.")
            return

        self.logger.log("Disconnecting WebSocket...")
        try:
            self.ws_app.close()
        except Exception as exc:
            self.logger.log(f"Disconnect error: {exc}")

    def send_json(self, payload: dict) -> None:
        if not self.connected or self.ws_app is None:
            self.logger.log("Cannot send via WebSocket: not connected.")
            return

        try:
            raw_payload = json.dumps(payload)
            self.ws_app.send(raw_payload)
            self.logger.log(f"Sent WebSocket message: {raw_payload}")
        except Exception as exc:
            self.logger.log(f"WebSocket send error: {exc}")

    def _set_connected(self, value: bool) -> None:
        self.connected = value
        if self.on_status_change:
            self.on_status_change(value)

    def _send_handshake(self) -> None:
        """Send handshake message after successful connection."""
        if not HANDSHAKE_CONFIG.get("enabled", True):
            self.logger.log("Handshake is disabled in configuration.")
            return

        try:
            handshake_payload = {
                "action": "handshake",
                "clientId": HANDSHAKE_CONFIG.get("clientId", "device-unknown"),
                "version": HANDSHAKE_CONFIG.get("version", "1.0.0"),
                "capabilities": HANDSHAKE_CONFIG.get("capabilities", []),
            }

            # Validate handshake before sending
            validate_handshake_payload(handshake_payload)

            self.send_json(handshake_payload)
            self.handshake_sent = True
            self.logger.log("Handshake message sent successfully.")

        except ValueError as exc:
            self.logger.log(f"Handshake validation error: {exc}")
        except Exception as exc:
            self.logger.log(f"Handshake send error: {exc}")

    def _on_open(self, _ws) -> None:
        self._set_connected(True)
        self.logger.log("WebSocket connected.")
        self.handshake_sent = False
        # Send handshake automatically after connection
        self._send_handshake()

    def _on_message(self, _ws, message: str) -> None:
        if self.on_message:
            self.on_message(message)
        else:
            self.logger.log(f"WebSocket received: {message}")

    def _on_error(self, _ws, error) -> None:
        self.logger.log(f"WebSocket error: {error}")

    def _on_close(self, _ws, close_status_code, close_msg) -> None:
        self._set_connected(False)
        self.logger.log(f"WebSocket closed. code={close_status_code}, message={close_msg}")
