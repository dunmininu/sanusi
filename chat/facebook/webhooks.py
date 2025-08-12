from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from chat.models import FacebookMessage, FacebookPage, InstagramAccount, InstagramMessage, WhatsAppMessage, WhatsAppNumber,\
InstagramAccountUser, FacebookPageUser
from sanusi_backend.utils.meta_signature import verify_signature, verify_signature_ig
from sanusi_backend.websocket_bridge.redis_client import redis_client
import json
import logging
from datetime import datetime
from django.utils import timezone
from sanusi_backend.utils.facebook_api import FacebookAPI, InstagramAPI


logger = logging.getLogger(__name__)

@csrf_exempt
def facebook_webhook(request):
    fb = FacebookAPI()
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
            page=FacebookPage.objects.get(page_id=entry["id"])
            for messaging_event in entry.get("messaging", []):
                # read reciept 
                if "read" in messaging_event:
                    read_mid = messaging_event["read"].get('mid')
                    if read_mid:
                        FacebookMessage.objects.filter(message_id=read_mid).update(status="read")
                    continue

                # delivery
                if "delivery" in messaging_event:
                    delivery_mid = messaging_event["delivery"].get('mid')
                    if delivery_mid:
                        FacebookMessage.objects.filter(message_id=delivery_mid).update(status="delivered")
                    continue

                # handle either message or payloads
                msg = messaging_event.get("message")
                if not msg:
                    continue

                message_id = msg.get("mid")
                if not message_id or FacebookMessage.objects.filter(message_id=message_id).exists():
                    continue


                timestamp_ms = messaging_event["timestamp"]
                timestamp_dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)

                # default
                media_data =[]
                reply_to_mid = None

                # attachments
                if "attachments" in msg:
                    for att in msg["attachments"]:
                        media_data.append({
                            "type": att.get('type'),
                            "payload": att.get('payload')
                        })

                # reply to
                if "reply_to" in msg:
                    reply_to_mid = msg['reply_to'].get('mid')

                # message_data = messaging_event.get("message")
                # message_id = message_data.get("mid")
                # timestamp_ms = messaging_event.get("timestamp")
                # timestamp_dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)

                # if not message_id or FacebookMessage.objects.filter(message_id=message_id).exists():
                #     continue

                FacebookMessage.objects.create(
                    message_id=message_id,
                    page=page,
                    sender_id=messaging_event["sender"]["id"],
                    recipient_id=messaging_event["recipient"]["id"],
                    direction="incoming" if not msg.get('is_echo') else "outgoing",
                    text=msg.get("text", ""),
                    platform="facebook",
                    status="pending",
                    timestamp=timestamp_dt,
                    media=media_data,
                    reply_to=reply_to_mid
                )
                # user_fb_data = fb.facebook_page_user(messaging_event["recipient"]["id"], page.access_token)
                # handle_facebook_user(page, user_fb_data)

                redis_client.publish("events:inbound", json.dumps({
                    "platform": "facebook",
                    "sender": messaging_event["sender"]["id"],
                    "recipient": messaging_event["recipient"]["id"],
                    "text": msg.get("text", "")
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
    ig = InstagramAPI()
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")

        if mode == "subscribe" and token == settings.FACEBOOK_VERIFY_TOKEN:
            return HttpResponse(challenge)
        return JsonResponse({"error": "Unauthorized"}, status=403)
    
    if request.method == "POST":
        print(f'request: {request}')
        if not verify_signature_ig(request):
            return JsonResponse({"error": "Invalid signature"}, status=400)
        body = json.loads(request.body)

        for entry in body.get("entry", []):
            print(f'enty: {entry}')
            account=InstagramAccount.objects.get(ig_id=entry["id"])
            for messaging in entry.get("messaging", []):
                # read reciept 
                if "read" in messaging:
                    read_mid = messaging["read"].get('mid')
                    if read_mid:
                        InstagramMessage.objects.filter(message_id=read_mid).update(status="read")
                    continue

                # handle either message or payloads
                msg = messaging.get("message")
                if not msg:
                    continue

                message_id = msg.get("mid")
                if not message_id or InstagramMessage.objects.filter(message_id=message_id).exists():
                    continue

                timestamp_ms = messaging["timestamp"]
                timestamp_dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)

                # default
                media_data =[]
                reply_to_mid = None

                # attachments
                if "attachments" in msg:
                    for att in msg["attachments"]:
                        media_data.append({
                            "type": att.get('type'),
                            "payload": att.get('payload')
                        })

                # reply to
                if "reply_to" in msg:
                    reply_to_mid = msg['reply_to'].get('mid')

                # msg = messaging.get("message")
                # message_id = msg.get("mid")
                # timestamp_ms = messaging["timestamp"]
                # timestamp_dt = datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc)
                # if not message_id or InstagramMessage.objects.filter(message_id=message_id).exists():
                #     continue

                InstagramMessage.objects.create(
                    message_id=message_id,
                    account=account,
                    sender_id=messaging["sender"]["id"],
                    recipient_id=messaging["recipient"]["id"],
                    direction="incoming" if not msg.get('is_echo') else "outgoing",
                    text=msg.get("text", ""),
                    platform="instagram",
                    status="pending",
                    timestamp=timestamp_dt,
                    media=media_data,
                    reply_to=reply_to_mid
                )

                user_ig = ig.instagram_page_user(messaging["recipient"]["id"], account.access_token)
                handle_instagram_user(account, user_ig)

                redis_client.publish("events:inbound", json.dumps({
                    "platform": "instagram",
                    "sender": messaging["sender"]["id"],
                    "recipient": messaging["recipient"]["id"],
                    "text": msg.get("text", "")
                }))

        return JsonResponse({"status": "ok"})


def handle_instagram_user(account, user_ig_data):
    """
    Create or update Instagram user from API data
    """
    instagram_user, created = InstagramAccountUser.objects.update_or_create(
        account=account,
        user_id=user_ig_data['id'],
        defaults={
            'name': user_ig_data.get('name', ''),
            'username': user_ig_data.get('username', ''),
            'profile_pic': user_ig_data.get('profile_pic', ''),
            'follower_count': str(user_ig_data.get('follower_count', 0)),
            'is_user_follow_business': user_ig_data.get('is_user_follow_business', False),
            'is_business_follow_user': user_ig_data.get('is_business_follow_user', False),
        }
    )
    
    action = "Created" if created else "Updated"
    print(f"{action} InstagramAccountUser: {instagram_user.username} (ID: {instagram_user.user_id})")
    return instagram_user


def handle_facebook_user(page, user_fb_data):
    """
    Create or update Facebook user from API data
    """
    facebook_user, created = FacebookPageUser.objects.update_or_create(
        page=page,
        user_id=user_fb_data['id'],
        defaults={
            'name': user_fb_data.get('name', ''),
            'profile_pic': user_fb_data.get('profile_pic', ''),
            'first_name': user_fb_data.get('first_name', ''),
            'last_name' : user_fb_data.get('first_name', ''),
        }
    )
    
    action = "Created" if created else "Updated"
    print(f"{action} FacebookPageUser: {facebook_user.name} (ID: {facebook_user.user_id})")
    return facebook_user