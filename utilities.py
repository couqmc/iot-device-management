from datetime import datetime
import uuid


DEFAULT_COMMANDS = [
    {
        "name": "Ping",
        "payload": {
            "action": "ping",
            "timestamp": "2026-03-27T12:00:00Z",
        },
    },
    {
        "name": "Handshake",
        "payload": {
            "action": "handshake",
            "clientId": "device-001",
            "version": "1.0.0",
            "capabilities": ["ping", "login", "subscribe", "echo"],
        },
    },
    {
        "name": "Login",
        "payload": {
            "action": "login",
            "username": "demo_user",
            "token": "replace-me",
        },
    },
    {
        "name": "Subscribe",
        "payload": {
            "action": "subscribe",
            "channel": "events",
        },
    },
    {
        "name": "Echo",
        "payload": {
            "action": "echo",
            "message": "hello from tkinter client",
        },
    },
    {
        "name": "HTTP POST sample",
        "payload": {
            "method": "POST",
            "path": "/api/commands",
            "headers": {
                "Content-Type": "application/json",
            },
            "body": {
                "action": "status",
            },
            "timeout": 10,
        },
    },
]


# Handshake configuration - can be customized per session
HANDSHAKE_CONFIG = {
    "enabled": True,
    "clientId": "device-" + str(uuid.uuid4())[:8],
    "version": "1.0.0",
    "capabilities": ["ping", "login", "subscribe", "echo"],
}


def validate_handshake_payload(payload: dict) -> bool:
    """
    Validate handshake message payload.
    
    Args:
        payload: The handshake payload dictionary
        
    Returns:
        bool: True if valid, False otherwise
        
    Raises:
        ValueError: If payload is invalid with descriptive message
    """
    if not isinstance(payload, dict):
        raise ValueError("Handshake payload must be a dictionary")
    
    if payload.get("action") != "handshake":
        raise ValueError('Handshake payload must have action="handshake"')
    
    if "clientId" not in payload:
        raise ValueError("Handshake payload must include clientId")
    
    if not isinstance(payload.get("clientId"), str) or not payload["clientId"]:
        raise ValueError("clientId must be a non-empty string")
    
    if "version" in payload and not isinstance(payload.get("version"), str):
        raise ValueError("version must be a string if provided")
    
    if "capabilities" in payload:
        if not isinstance(payload.get("capabilities"), list):
            raise ValueError("capabilities must be a list if provided")
        if not all(isinstance(cap, str) for cap in payload["capabilities"]):
            raise ValueError("All capabilities must be strings")
    
    return True


class AppLogger:
    def __init__(self, callback) -> None:
        self.callback = callback

    def log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.callback(f"[{timestamp}] {message}\n")
