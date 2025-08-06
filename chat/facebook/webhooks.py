from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from chat.models import FacebookMessage, FacebookPage, InstagramAccount, InstagramMessage, WhatsAppMessage, WhatsAppNumber
from sanusi_backend.utils.meta_signature import verify_signature
from sanusi_backend.websocket_bridge.redis_client import redis_client
import json
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
def facebook_webhook(request):
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if mode == "subscribe" and token == settings.FACEBOOK_VERIFY_TOKEN:
            return HttpResponse(challenge)
        return JsonResponse({"error": "Invalid verify token"}, status=403)
        # if mode == "subscribe" and token:
        #     try:
        #         facebook_page = FacebookPage.objects.get(facebook_verify_token=token)
        #         if facebook_page:
        #             return HttpResponse(challenge)
        #     except FacebookPage.DoesNotExist:
        #         return JsonResponse({"error": "Invalid verify token"}, status=403)
        # return JsonResponse({"error": "Invalid request"}, status=400)

    if request.method == "POST":
        print(f'request: {request}')
        if not verify_signature(request):
            return JsonResponse({"error": "Invalid signature"}, status=400)
        body = json.loads(request.body)

        for entry in body.get("entry", []):
            print(f'enty: {entry}')
            for messaging_event in entry.get("messaging", []):
                message_data = messaging_event.get("message")
                message_id = message_data.get("mid")

                if not message_id or FacebookMessage.objects.filter(message_id=message_id).exists():
                    continue

                FacebookMessage.objects.create(
                    message_id=message_id,
                    page=FacebookPage.objects.get(page_id=entry["id"]),
                    sender_id=messaging_event["sender"]["id"],
                    recipient_id=messaging_event["recipient"]["id"],
                    direction="incoming",
                    text=message_data.get("text", ""),
                    platform="facebook",
                    status="pending",
                    timestamp=messaging_event.get("timestamp")
                )

                redis_client.publish("events:inbound", json.dumps({
                    "platform": "facebook",
                    "sender": messaging_event["sender"]["id"],
                    "text": message_data.get("text", "")
                }))

        return JsonResponse({"status": "ok"})


@csrf_exempt
def whatsapp_webhook(request):
    if request.method != "POST" or request.method != "GET" or not verify_signature(request):
        return JsonResponse({"error": "Invalid signature"}, status=403)
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if mode == "subscribe" and token == settings.FACEBOOK_VERIFY_TOKEN:
            return HttpResponse(challenge)
        return JsonResponse({"error": "Unauthorized"}, status=403)
    
    if request.method == "POST" and verify_signature(request):

        body = json.loads(request.body)

        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                for msg in messages:
                    message_id = msg.get("id")
                    if not message_id or WhatsAppMessage.objects.filter(message_id=message_id).exists():
                        continue

                    WhatsAppMessage.objects.create(
                        message_id=message_id,
                        number=WhatsAppNumber.objects.get(number_id=value["metadata"]["phone_number_id"]),
                        sender_id=value["contacts"][0]["wa_id"],
                        recipient_id=value["metadata"]["display_phone_number"],
                        direction="incoming",
                        text=msg.get("text", {}).get("body", ""),
                        platform="whatsapp",
                        status="pending",
                        timestamp=msg["timestamp"]
                    )

                    redis_client.publish("events:inbound", json.dumps({
                        "platform": "whatsapp",
                        "sender": value["contacts"][0]["wa_id"],
                        "text": msg.get("text", {}).get("body", "")
                    }))

        return JsonResponse({"status": "ok"})


@csrf_exempt
def instagram_webhook(request):
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if mode == "subscribe" and token == settings.FACEBOOK_VERIFY_TOKEN:
            return HttpResponse(challenge)
        return JsonResponse({"error": "Unauthorized"}, status=403)
    
    if request.method == "POST":
        print(f'request: {request}')
        if not verify_signature(request):
            return JsonResponse({"error": "Invalid signature"}, status=400)
        body = json.loads(request.body)

        for entry in body.get("entry", []):
            print(f'enty: {entry}')
            for messaging in entry.get("messaging", []):
                msg = messaging.get("message")
                message_id = msg.get("mid")
                if not message_id or InstagramMessage.objects.filter(message_id=message_id).exists():
                    continue

                InstagramMessage.objects.create(
                    message_id=message_id,
                    account=InstagramAccount.objects.get(ig_id=entry["id"]),
                    sender_id=messaging["sender"]["id"],
                    recipient_id=messaging["recipient"]["id"],
                    direction="incoming",
                    text=msg.get("text", ""),
                    platform="instagram",
                    status="pending",
                    timestamp=messaging["timestamp"]
                )

                redis_client.publish("events:inbound", json.dumps({
                    "platform": "instagram",
                    "sender": messaging["sender"]["id"],
                    "text": msg.get("text", "")
                }))

        return JsonResponse({"status": "ok"})