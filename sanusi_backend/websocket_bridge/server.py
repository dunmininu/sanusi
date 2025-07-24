import sys
import os
import django

# Add the project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sanusi_backend.settings')
django.setup()

import asyncio
import json
import websockets
from loguru import logger as loggeru
from urllib.parse import parse_qs

from sanusi_backend.decorators.telemetry import with_telemetry
from sanusi_backend.utils.error_handler import ErrorHandler, LogicException


# user_id: set of websockets
user_clients = dict()


@with_telemetry(span_name="websocket_connection_handler")
async def handler(websocket, path):
    user_id = None
    try:
        # Parse user_id from query params (?user_id=123)
        query = parse_qs(websocket.path.split("?")[-1])
        user_id = query.get("user_id", [None])[0]

        if not user_id:
            await websocket.close(code=4000, reason="Missing user_id")
            return

        loggeru.info(f"WebSocket connected: user_id={user_id}")

        # Add websocket to user's connection set
        user_clients.setdefault(user_id, set()).add(websocket)

        async for message in websocket:
            loggeru.debug(f"Ignored incoming message from user {user_id}: {message}")

    except websockets.exceptions.ConnectionClosed as e:
        loggeru.warning(f"WebSocket closed for user {user_id}: {e}")
    except Exception as e:
        loggeru.error(f"Unexpected error for user {user_id}: {e}")
        ErrorHandler.log_and_raise(
                message=f"Unexpected error for user {user_id}: {e}",
                exception_class=LogicException,
                error_code=500,
                status_code="WEB_SOCKET_ERROR",
                log_level="error",
            )
    finally:
        if user_id and user_id in user_clients:
            user_clients[user_id].discard(websocket)
            if not user_clients[user_id]:
                user_clients.pop(user_id)
        loggeru.info(f"WebSocket disconnected: user_id={user_id}")


@with_telemetry(span_name="websocket_user_broadcast")
async def broadcast_to_user(user_id: str, message: dict):
    connections = user_clients.get(str(user_id), set())

    if not connections:
        loggeru.debug(f"No active WebSocket connections for user {user_id}")
        return

    try:
        msg_str = json.dumps(message)
        await asyncio.gather(
            *[ws.send(msg_str) for ws in connections if not ws.closed],
            return_exceptions=True
        )
        loggeru.info(f"Broadcasted to user {user_id}")
    except Exception as e:
        loggeru.error(f"Broadcast error for user {user_id}: {e}")
        ErrorHandler.log_and_raise(
                message=f"Broadcast error for user {user_id}: {e}",
                exception_class=LogicException,
                error_code=500,
                status_code="WEB_SOCKET_BROADCAST_ERROR",
                log_level="error",
            )


async def start_server():
    """Start the WebSocket server"""
    loggeru.info("Starting WebSocket server on ws://0.0.0.0:8765")
    # Create and start the server
    server = await websockets.serve(handler, "0.0.0.0", 8765)
    loggeru.info("WebSocket server started successfully")
    # Keep the server running
    await server.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(start_server())
    except KeyboardInterrupt:
        loggeru.info("WebSocket server stopped by user")
    except Exception as e:
        loggeru.critical(f"Fatal WebSocket server error: {e}")
        ErrorHandler.log_and_raise(
                message=f"Fatal WebSocket server error: {e}",
                exception_class=LogicException,
                error_code=500,
                status_code="WEB_SOCKET_SERVER_ERROR",
                log_level="error",
            )