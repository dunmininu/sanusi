import sys
import asyncio
import json
import websockets
import django
import os
from datetime import datetime, timedelta
from collections import defaultdict

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sanusi_backend.settings')
django.setup()

from django.contrib.sessions.models import Session
from django.contrib.auth import get_user_model
from urllib.parse import parse_qs
from asgiref.sync import sync_to_async
from loguru import logger as loggeru
from sanusi_backend.decorators.telemetry import with_telemetry
from sanusi_backend.utils.error_handler import ErrorHandler, LogicException
from sanusi_backend.background_tasks.facebook_tasks import send_wa_message, send_fb_message, send_ig_message
from sanusi_backend.websocket_bridge.redis_client import redis_client
from business.models import Business

from chat.models import FacebookMessage, FacebookPage, InstagramAccount, WhatsAppMessage, InstagramMessage, MetaMessageDirection, MetaMessageStatus, MetaMessagePlatform

User = get_user_model()

user_connections = {}
rate_limit_window = timedelta(seconds=10)
rate_limit_count = 5
user_message_timestamps = defaultdict(list)

# Handle resync cache
missed_messages_cache = defaultdict(list)


async def authenticate_user(websocket):
    # print(f"WebSocket path: {websocket.request.path}")
    try:
        # Fix query parameter parsing
        if "?" not in websocket.request.path:
            raise Exception("No query parameters provided")
        
        query_string = websocket.request.path.split("?")[1]
        query = parse_qs(query_string)
        
        # Match the parameter names from frontend code
        session_key = query.get("sessionid", [None])[0] 
        business_key = query.get("business", [None])[0]
        
        if not session_key or not business_key:
            raise Exception(f"Missing required parameters. Got sessionid={session_key}, business={business_key}")
        
        loggeru.info(f"Authenticating with session_key: {session_key}, business_key: {business_key}")
        
        # Use sync_to_async for database operations
        try:
            session = await sync_to_async(Session.objects.get)(session_key=session_key)
            session_data = session.get_decoded()
            user_id = session_data.get('_auth_user_id')
            
            if not user_id:
                raise Exception("No user ID found in session")
            
            user = await sync_to_async(User.objects.get)(id=user_id)
            business = await sync_to_async(Business.objects.get)(id=business_key)
            
            loggeru.info(f"websocket user authentication successful for user: {user.email}")
            return user, business
            
        except Session.DoesNotExist:
            loggeru.error(f"Session not found: {session_key}")
            raise Exception("Invalid session")
        except User.DoesNotExist:
            loggeru.error(f"User not found: {user_id}")
            raise Exception("User not found")
        except Business.DoesNotExist:
            loggeru.error(f"Business not found: {business_key}")
            raise Exception("Business not found")
    except Exception as e:
        loggeru.error(f"Authentication failed: {e}")
        ErrorHandler.log_and_raise(
            message=f"Authentication failed: {str(e)}",
            exception_class=LogicException,
            error_code=500,
            status_code="WEB_SOCKET_AUTH_ERROR",
            log_level="error",
        )
        return None


async def redis_listener():
    pubsub = redis_client.pubsub()
    pubsub.psubscribe("events:*")

    async for message in pubsub.listen():
        if message['type'] != 'pmessage':
            continue

        try:
            payload = json.loads(message['data'])
        except Exception:
            continue

        for user_id, ws in user_connections.items():
            try:
                await ws.send(json.dumps(payload))
            except Exception:
                missed_messages_cache[user_id].append(payload)
                ErrorHandler.log_and_raise(
                    message=f"User not online user_id: {user_id} payload: {payload}",
                    exception_class=LogicException,
                    error_code=500,
                    status_code="WEB_SOCKET_USER_OFFLINE",
                    log_level="error",
                )


RATE_LIMIT_KEY = "ratelimit:{platform}:{sender_id}"
RATE_LIMIT_EXPIRY = 60  # seconds

def is_rate_limited(platform, sender_id):
    key = RATE_LIMIT_KEY.format(platform=platform, sender_id=sender_id)
    if redis_client.get(key):
        return True
    redis_client.setex(key, RATE_LIMIT_EXPIRY, 1)
    return False


async def handle_client(websocket):
    # print(f"Client1 connected on path: {path}")
    user, business = await authenticate_user(websocket)
    if not user or not business:
        await websocket.close()
        return

    user_connections[user.id] = websocket
    loggeru.info(f"[+] Connected: {user.email}")

    # Resend missed messages
    for msg in sorted(missed_messages_cache.get(user.id, []), key=lambda x: x.get("timestamp", "")):
        try:
            await websocket.send(json.dumps(msg))
        except:
            pass
    missed_messages_cache[user.id] = []

    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                action = data.get("action")

                if action == "send_message":
                    platform = data["platform"]
                    recipient = data["recipient"]
                    content = data["message"]
                    reply_to = data["reply_to"] or None
                    attachment_type = data["attachment_type"] or None
                    media = data["attachment_type"] or []
                    message_id = data["message_id"] or None
                    reaction = data["reaction"] or None
                    timestamp = datetime.utcnow()
                    message_id = f"{platform}_{recipient}_{timestamp.timestamp()}"

                    # Save to DB first
                    if platform == "whatsapp":
                        number = user.whatsappnumber_set.first()
                        if is_rate_limited("whatsapp", number.number_id):
                            ErrorHandler.log_and_raise(
                                message=f"Rate limit exceeded. Please wait.",
                                exception_class=LogicException,
                                error_code=500,
                                status_code="REDIS_LIMIT_EXCEED_ERROR",
                                log_level="error",
                            )
                        msg = WhatsAppMessage.objects.create(
                            number=number,
                            message_id=message_id,
                            sender_id=number.number_id,
                            recipient_id=recipient,
                            direction=MetaMessageDirection.OUTGOING,
                            text=content,
                            status=MetaMessageStatus.PENDING,
                            timestamp=timestamp,
                            platform=MetaMessagePlatform.WHATSAPP
                        )
                        send_wa_message.delay(number.number_id, recipient, content)

                    elif platform == "facebook":
                        page = FacebookPage.objects.get(business=business).first()
                        if is_rate_limited("facebook", page.page_id):
                            ErrorHandler.log_and_raise(
                                message=f"Rate limit exceeded. Please wait.",
                                exception_class=LogicException,
                                error_code=500,
                                status_code="REDIS_LIMIT_EXCEED_ERROR",
                                log_level="error",
                            )
                        msg = FacebookMessage.objects.create(
                            page=page,
                            message_id=message_id,
                            sender_id=page.page_id,
                            recipient_id=recipient,
                            direction=MetaMessageDirection.OUTGOING,
                            text=content,
                            status=MetaMessageStatus.PENDING,
                            timestamp=timestamp,
                            platform=MetaMessagePlatform.FACEBOOK,
                            attachment_type=attachment_type,
                            media=media,
                            reply_to=reply_to
                        )
                        send_fb_message.delay(page.page_id, recipient, content, page.access_token, attachment_type, media, reply_to)

                    elif platform == "instagram":
                        account = InstagramAccount.objects.get(business=business).first()
                        if is_rate_limited("instagram", account.ig_id):
                            ErrorHandler.log_and_raise(
                                message=f"Rate limit exceeded. Please wait.",
                                exception_class=LogicException,
                                error_code=500,
                                status_code="REDIS_LIMIT_EXCEED_ERROR",
                                log_level="error",
                            )
                        msg = InstagramMessage.objects.create(
                            account=account,
                            message_id=message_id,
                            sender_id=account.ig_id,
                            recipient_id=recipient,
                            direction=MetaMessageDirection.OUTGOING,
                            text=content,
                            status=MetaMessageStatus.PENDING,
                            timestamp=timestamp,
                            platform=MetaMessagePlatform.INSTAGRAM
                        )
                        send_ig_message.delay(account.ig_id, recipient, content, account.access_token, attachment_type, media, message_id, reaction)

                    redis_client.publish("events:outbound", json.dumps({
                        "from": user.id,
                        "to": recipient,
                        "text": content,
                        "status": "queued",
                        "timestamp": timestamp.isoformat()
                    }))

            except Exception as e:
                loggeru.error(f"Error processing client message: {e}")
                ErrorHandler.log_and_raise(
                    message=f"Error processing client message: {e}",
                    exception_class=LogicException,
                    error_code=500,
                    status_code="REDIS_PROCESSING_CLIENT_MESSAGE_ERROR",
                    log_level="error",
                )
    finally:
        user_connections.pop(user.id, None)
        loggeru.info(f"[-] Disconnected: {user.email}")


async def main():
    """Main function to run both websocket server and redis listener"""
    loggeru.info("Starting WebSocket server on ws://0.0.0.0:8765")
    
    # Start websocket server
    server = await websockets.serve(handle_client, "0.0.0.0", 8765)
    loggeru.info("WebSocket Server started at ws://0.0.0.0:8765")
    
    # Start redis listener as a background task
    redis_task = asyncio.create_task(redis_listener())
    
    # Keep the server running
    try:
        await server.wait_closed()
    except KeyboardInterrupt:
        loggeru.info("Shutting down websocket server...")
    finally:
        redis_task.cancel()


if __name__ == "__main__":
    # Run the main async function
    asyncio.run(main())