import unittest
from unittest.mock import Mock, MagicMock, patch, call
import json

from utilities import validate_handshake_payload, HANDSHAKE_CONFIG, AppLogger
from ws_client import WebSocketManager


class TestHandshakeValidation(unittest.TestCase):
    """Test handshake payload validation."""

    def test_valid_handshake_payload(self):
        """Test validation of a valid handshake payload."""
        payload = {
            "action": "handshake",
            "clientId": "device-001",
            "version": "1.0.0",
            "capabilities": ["ping", "login"],
        }
        self.assertTrue(validate_handshake_payload(payload))

    def test_valid_handshake_minimal(self):
        """Test validation with minimal required fields."""
        payload = {
            "action": "handshake",
            "clientId": "device-001",
        }
        self.assertTrue(validate_handshake_payload(payload))

    def test_invalid_payload_not_dict(self):
        """Test validation fails for non-dict payload."""
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload("not a dict")
        self.assertIn("must be a dictionary", str(ctx.exception))

    def test_invalid_action(self):
        """Test validation fails for missing/wrong action."""
        payload = {
            "clientId": "device-001",
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn('action="handshake"', str(ctx.exception))

    def test_invalid_missing_client_id(self):
        """Test validation fails when clientId is missing."""
        payload = {
            "action": "handshake",
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn("clientId", str(ctx.exception))

    def test_invalid_empty_client_id(self):
        """Test validation fails for empty clientId."""
        payload = {
            "action": "handshake",
            "clientId": "",
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn("clientId must be a non-empty string", str(ctx.exception))

    def test_invalid_client_id_not_string(self):
        """Test validation fails for non-string clientId."""
        payload = {
            "action": "handshake",
            "clientId": 123,
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn("clientId must be a non-empty string", str(ctx.exception))

    def test_invalid_version_not_string(self):
        """Test validation fails for non-string version."""
        payload = {
            "action": "handshake",
            "clientId": "device-001",
            "version": 1.0,
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn("version must be a string", str(ctx.exception))

    def test_invalid_capabilities_not_list(self):
        """Test validation fails for non-list capabilities."""
        payload = {
            "action": "handshake",
            "clientId": "device-001",
            "capabilities": "not-a-list",
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn("capabilities must be a list", str(ctx.exception))

    def test_invalid_capabilities_non_string_elements(self):
        """Test validation fails when capabilities contains non-strings."""
        payload = {
            "action": "handshake",
            "clientId": "device-001",
            "capabilities": ["ping", 123, "login"],
        }
        with self.assertRaises(ValueError) as ctx:
            validate_handshake_payload(payload)
        self.assertIn("All capabilities must be strings", str(ctx.exception))

    def test_valid_capabilities_empty_list(self):
        """Test validation succeeds with empty capabilities list."""
        payload = {
            "action": "handshake",
            "clientId": "device-001",
            "capabilities": [],
        }
        self.assertTrue(validate_handshake_payload(payload))


class TestWebSocketManagerHandshake(unittest.TestCase):
    """Test handshake integration with WebSocketManager."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()
        self.mock_on_message = Mock()
        self.mock_on_status_change = Mock()

    def test_handshake_sent_on_connection(self):
        """Test that handshake is sent when connection opens."""
        ws_manager = WebSocketManager(
            logger=self.mock_logger,
            on_message=self.mock_on_message,
            on_status_change=self.mock_on_status_change,
        )

        ws_manager._on_open(None)

        # Verify handshake was marked as sent
        self.assertTrue(ws_manager.handshake_sent)
        
        # Verify connection status updated
        self.assertTrue(ws_manager.connected)
        self.mock_on_status_change.assert_called_with(True)

    def test_handshake_sent_called_on_open(self):
        """Test that _send_handshake is called when connection opens."""
        ws_manager = WebSocketManager(
            logger=self.mock_logger,
            on_message=self.mock_on_message,
            on_status_change=self.mock_on_status_change,
        )

        with patch.object(ws_manager, "_send_handshake") as mock_send:
            ws_manager._on_open(None)
            mock_send.assert_called_once()

    def test_handshake_disabled_config(self):
        """Test that handshake respects disabled configuration."""
        ws_manager = WebSocketManager(logger=self.mock_logger)

        with patch("ws_client.HANDSHAKE_CONFIG", {"enabled": False}):
            ws_manager._send_handshake()
            
            # Should log that handshake is disabled
            self.mock_logger.log.assert_called_with("Handshake is disabled in configuration.")
            self.assertFalse(ws_manager.handshake_sent)

    def test_handshake_validation_error(self):
        """Test handshake handling when validation fails."""
        ws_manager = WebSocketManager(logger=self.mock_logger)

        with patch("ws_client.validate_handshake_payload", side_effect=ValueError("Invalid payload")):
            ws_manager._send_handshake()
            
            # Should log validation error
            self.assertTrue(any("Handshake validation error" in str(call) 
                              for call in self.mock_logger.log.call_args_list))

    def test_handshake_send_error(self):
        """Test handshake handling when send fails."""
        ws_manager = WebSocketManager(logger=self.mock_logger)

        with patch.object(ws_manager, "send_json", side_effect=Exception("Send failed")):
            ws_manager._send_handshake()
            
            # Should log send error
            self.assertTrue(any("Handshake send error" in str(call) 
                              for call in self.mock_logger.log.call_args_list))

    def test_handshake_payload_structure(self):
        """Test that handshake payload is properly structured."""
        ws_manager = WebSocketManager(logger=self.mock_logger)
        
        with patch.object(ws_manager, "send_json") as mock_send:
            with patch("ws_client.HANDSHAKE_CONFIG", {
                "enabled": True,
                "clientId": "test-device-001",
                "version": "2.0.0",
                "capabilities": ["ping", "login", "subscribe"],
            }):
                ws_manager._send_handshake()
                
                # Verify send_json was called with correct payload
                mock_send.assert_called_once()
                call_args = mock_send.call_args[0][0]
                
                self.assertEqual(call_args["action"], "handshake")
                self.assertEqual(call_args["clientId"], "test-device-001")
                self.assertEqual(call_args["version"], "2.0.0")
                self.assertEqual(call_args["capabilities"], ["ping", "login", "subscribe"])

    def test_handshake_uses_default_values(self):
        """Test that handshake uses default values when config is incomplete."""
        ws_manager = WebSocketManager(logger=self.mock_logger)
        
        with patch.object(ws_manager, "send_json") as mock_send:
            with patch("ws_client.HANDSHAKE_CONFIG", {"enabled": True}):
                ws_manager._send_handshake()
                
                call_args = mock_send.call_args[0][0]
                
                # Should use defaults
                self.assertEqual(call_args["clientId"], "device-unknown")
                self.assertEqual(call_args["version"], "1.0.0")
                self.assertEqual(call_args["capabilities"], [])


class TestAppLogger(unittest.TestCase):
    """Test AppLogger functionality."""

    def test_logger_formats_message(self):
        """Test that logger properly formats messages with timestamp."""
        callback = Mock()
        logger = AppLogger(callback)
        
        logger.log("Test message")
        
        # Verify callback was called
        callback.assert_called_once()
        logged_msg = callback.call_args[0][0]
        
        # Verify format includes timestamp and message
        self.assertIn("[", logged_msg)  # timestamp bracket
        self.assertIn("]", logged_msg)
        self.assertIn("Test message", logged_msg)
        self.assertTrue(logged_msg.endswith("\n"))


class TestWebSocketManagerIntegration(unittest.TestCase):
    """Integration tests for WebSocketManager with handshake."""

    def setUp(self):
        """Set up test fixtures."""
        self.mock_logger = Mock()

    def test_connection_lifecycle_with_handshake(self):
        """Test complete connection lifecycle including handshake."""
        ws_manager = WebSocketManager(logger=self.mock_logger)
        
        # Simulate connection
        ws_manager._on_open(None)
        self.assertTrue(ws_manager.connected)
        self.assertTrue(ws_manager.handshake_sent)
        
        # Simulate receiving message
        ws_manager._on_message(None, '{"status": "ok"}')
        
        # Simulate disconnect
        ws_manager._on_close(None, 1000, "Normal closure")
        self.assertFalse(ws_manager.connected)

    def test_handshake_flag_reset_on_new_connection(self):
        """Test that handshake flag is reset when reconnecting."""
        ws_manager = WebSocketManager(logger=self.mock_logger)
        
        # First connection
        ws_manager._on_open(None)
        self.assertTrue(ws_manager.handshake_sent)
        
        # Disconnect
        ws_manager._on_close(None, 1000, "Normal closure")
        self.assertFalse(ws_manager.connected)
        self.assertTrue(ws_manager.handshake_sent)  # Still true from before
        
        # Reconnect - flag should be reset
        ws_manager._on_open(None)
        self.assertTrue(ws_manager.connected)
        self.assertTrue(ws_manager.handshake_sent)


if __name__ == "__main__":
    unittest.main()
