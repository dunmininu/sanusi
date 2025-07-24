
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.views.decorators.csrf import csrf_exempt
from sanusi_backend.background_tasks.facebook_tasks import handle_facebook_message
from decouple import config
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
import os

VERIFY_TOKEN = config("VERIFY_TOKEN")


# Query parameters for GET verification
get_params = [
    openapi.Parameter("hub.mode", openapi.IN_QUERY, type=openapi.TYPE_STRING, description="Should be 'subscribe'"),
    openapi.Parameter("hub.verify_token", openapi.IN_QUERY, type=openapi.TYPE_STRING, description="Your VERIFY_TOKEN"),
    openapi.Parameter("hub.challenge", openapi.IN_QUERY, type=openapi.TYPE_STRING, description="Challenge sent by Facebook"),
]

@swagger_auto_schema(
    method="get",
    manual_parameters=get_params,
    operation_summary="Verify Facebook Webhook",
    operation_description="Facebook GET webhook verification step. Responds with the challenge if tokens match.",
    responses={
        200: openapi.Response(description="Verification successful, returns hub.challenge"),
        403: openapi.Response(description="Verification failed"),
    },
)
@swagger_auto_schema(
    method="post",
    operation_summary="Handle Facebook Webhook Event",
    operation_description="Receives and processes incoming messages or events from Facebook Page Webhook.",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        description="Facebook webhook POST body",
        additional_properties=openapi.Schema(type=openapi.TYPE_OBJECT),
    ),
    responses={200: "Event received"},
)
@csrf_exempt
@api_view(["GET", "POST"])
def facebook_webhook(request):
    if request.method == "GET":
        # Verification challenge
        if request.query_params.get("hub.verify_token") == VERIFY_TOKEN:
            return Response(request.query_params.get("hub.challenge"))
        return Response("Invalid token", status=403)

    elif request.method == "POST":
        data = request.data
        entries = data.get("entry", [])
        for entry in entries:
            for msg_event in entry.get("messaging", []):
                handle_facebook_message.delay(msg_event)  # send to background
        return Response("EVENT_RECEIVED", status=200)
