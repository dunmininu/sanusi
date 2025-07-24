
from celery import shared_task
from chat.models import FacebookPage, FacebookMessage
from ..utils.facebook import notify_websocket
from datetime import datetime
import pytz
from loguru import logger as loggeru
from ..decorators.telemetry import with_telemetry
from ..utils.error_handler import ErrorHandler,LogicException


def determine_source(page: FacebookPage, sender_id: str) -> str:
    """
    Decide if the message is from Facebook Messenger or Instagram DM.
    """
    if page.instagram_id and sender_id != page.page_id:
        return "instagram"
    return "facebook"


def find_facebook_page_by_recipient_id(recipient_id: str) -> FacebookPage:
    """
    Attempts to find a FacebookPage either by page_id (FB) or instagram_id (IG).
    """
    try:
        return FacebookPage.objects.get(page_id=recipient_id)
    except FacebookPage.DoesNotExist:
        try:
            return FacebookPage.objects.get(instagram_id=recipient_id)
        except FacebookPage.DoesNotExist:
            raise LogicException(
                message="No FacebookPage found for recipient_id.",
                error_code="PAGE_NOT_FOUND",
                status_code=404,
                extra_data={"recipient_id": recipient_id}
            )


@shared_task
@with_telemetry(span_name="handle_facebook_message")
def handle_facebook_message(event, current_span=None):
    try:
        sender_id = event["sender"]["id"]
        recipient_id = event["recipient"]["id"]
        message_id = event["message"]["mid"]
        message_text = event["message"].get("text", "")
        timestamp_ms = event.get("timestamp")

        loggeru.info("[Webhook] Processing Facebook/IG message", sender_id=sender_id, recipient_id=recipient_id)

        try:
            page = find_facebook_page_by_recipient_id(recipient_id)
        except LogicException as e:
            ErrorHandler.log_and_raise(
                message=str(e),
                exception_class=LogicException,
                error_code=500,
                status_code="PAGE_NOT_FOUND",
                log_level="error"
            )

        if current_span:
            current_span.set_attributes({
                "page.id": str(page.id),
                "operation.success": True,
                "source": "facebook" if not page.instagram_id else "hybrid",
            })

        source = determine_source(page, sender_id)
        direction = "incoming" if sender_id != page.page_id else "outgoing"

        timestamp = datetime.fromtimestamp(timestamp_ms / 1000.0, tz=pytz.UTC)

        msg_obj, created = FacebookMessage.objects.get_or_create(
            message_id=message_id,
            defaults={
                "page": page,
                "sender_id": sender_id,
                "recipient_id": recipient_id,
                "text": message_text,
                "direction": direction,
                "source": source,
                "timestamp": timestamp,
            },
        )

        loggeru.info("📨 Message saved", message_id=message_id, source=source)

        notify_websocket({
            "id": msg_obj.id,
            "text": msg_obj.text,
            "sender_id": msg_obj.sender_id,
            "direction": msg_obj.direction,
            "source": msg_obj.source,
            "timestamp": msg_obj.timestamp.isoformat(),
        })

    except Exception as e:
        ErrorHandler.log_and_raise(
            message="Failed to handle Facebook/Instagram webhook message",
            exception_class=LogicException,
            error_code="WEBHOOK_PROCESSING_ERROR",
            status_code=500,
            log_level="critical",
            extra_data={
                "event_keys": list(event.keys()),
                "exception": str(e),
            }
        )
