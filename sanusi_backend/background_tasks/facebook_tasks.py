from celery import shared_task
from chat.models import FacebookMessage, InstagramMessage, WhatsAppMessage
from sanusi_backend.websocket_bridge.redis_client import redis_client
import requests
import json
from celery.exceptions import MaxRetriesExceededError
import time
# from loguru import logger as loggeru
# from sanusi_backend.decorators.telemetry import with_telemetry
# from sanusi_backend.utils.error_handler import ErrorHandler, LogicException

@shared_task(bind=True, max_retries=5, default_retry_delay=5)
def send_wa_message(self, number_id, recipient_id, message):
    try:
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient_id,
            "type": "text",
            "text": {"body": message}
        }
        response = requests.post(f"https://graph.facebook.com/v23.0/{number_id}/messages", json=payload)

        if response.status_code >= 400:
            raise Exception(f"WhatsApp API error: {response.text}")

        redis_client.publish("events:delivery", json.dumps({
            "to": recipient_id,
            "status": "delivered"
        }))

        WhatsAppMessage.objects.filter(
            recipient_id=recipient_id,
            text=message
        ).update(status="sent")

    except Exception as exc:
        try:
            self.retry(exc=exc, countdown=2 ** self.request.retries)
        except MaxRetriesExceededError:
            WhatsAppMessage.objects.filter(
                recipient_id=recipient_id,
                text=message
            ).update(status="failed")
            raise

@shared_task(bind=True, max_retries=5, default_retry_delay=5)
def send_fb_message(self, page_id, recipient_id, message):
    try:
        payload = {"recipient": {"id": recipient_id}, "message": {"text": message}}
        response = requests.post(f"https://graph.facebook.com/v23.0/{page_id}/messages", json=payload)
        
        if response.status_code >= 400:
            raise Exception(f"Meta API error: {response.text}")

        redis_client.publish("events:delivery", json.dumps({
            "to": recipient_id,
            "status": "delivered"
        }))
        
        # Update DB status
        FacebookMessage.objects.filter(
            recipient_id=recipient_id,
            text=message
        ).update(status="sent")

    except Exception as exc:
        try:
            self.retry(exc=exc, countdown=2 ** self.request.retries)
        except MaxRetriesExceededError:
            # Update status to failed
            FacebookMessage.objects.filter(
                recipient_id=recipient_id,
                text=message
            ).update(status="failed")
            raise


@shared_task(bind=True, max_retries=5, default_retry_delay=5)
def send_ig_message(self, ig_user_id, recipient_id, message):
    try:
        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": message}
        }
        response = requests.post(f"https://graph.facebook.com/v23.0/{ig_user_id}/messages", json=payload)

        if response.status_code >= 400:
            raise Exception(f"Instagram API error: {response.text}")

        redis_client.publish("events:delivery", json.dumps({
            "to": recipient_id,
            "status": "delivered"
        }))

        InstagramMessage.objects.filter(
            recipient_id=recipient_id,
            text=message
        ).update(status="sent")

    except Exception as exc:
        try:
            self.retry(exc=exc, countdown=2 ** self.request.retries)
        except MaxRetriesExceededError:
            InstagramMessage.objects.filter(
                recipient_id=recipient_id,
                text=message
            ).update(status="failed")
            raise
