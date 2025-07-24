
import json
import requests
import asyncio
import websockets

def send_facebook_message(page_access_token, recipient_id, message_text):
    url = f"https://graph.facebook.com/v23.0/me/messages"
    payload = {
        "recipient": {"id": recipient_id},
        "message": {"text": message_text}
    }
    headers = {
        "Authorization": f"Bearer {page_access_token}"
    }
    return requests.post(url, json=payload, headers=headers)


def notify_websocket(msg_obj):
    async def send():
        uri = "ws://localhost:8765"
        async with websockets.connect(uri) as websocket:
            await websocket.send(json.dumps({
                "type": "message_received",
                "message": {
                    "sender_id": msg_obj.sender_id,
                    "text": msg_obj.text,
                }
            }))
    asyncio.run(send())