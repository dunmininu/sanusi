from django.conf import settings
from requests import Response
from rest_framework.decorators import api_view
from django.http import JsonResponse, HttpResponseRedirect
from django.db import transaction
from business.models import Business
from chat.models import FacebookPage, InstagramAccount
from sanusi_backend.utils.facebook_api import FacebookAPI, FacebookAPIError, InstagramAPI
from sanusi_backend.utils.error_handler import ErrorHandler

FRONTEND_SOCAL_URL  = settings.FRONTEND_SOCAL_URL 

# https://developers.facebook.com/docs/
# https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login
# https://developers.facebook.com/docs/messenger-platform
@api_view(["GET"])
@transaction.atomic
def facebook_oauth_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")  # Can be a Business ID or session user info

    if not code or not state:
        return Response({"error": "Missing code or state"}, status=400)

    fb = FacebookAPI()

    try:
        subscribed_fields = [
            'message_deliveries',
            'message_echoes',
            'message_edits',
            'message_reactions',
            'message_reads',
            'messages',
            'messaging_handovers',
            'messaging_optins',
            'messaging_referrals',
            'message_edits',
            'message_deliveries',
            'response_feedback',
            'send_cart',
            ]
        short_lived_token = fb.get_access_token(code)
        pages = fb.get_user_pages(short_lived_token)
        long_lived_token = fb.exchange_for_long_lived_token(short_lived_token)

        business = Business.objects.get(id=state)
        for page in pages:
            sub = fb.facebook_subscribed_apps(page["id"], page["access_token"], subscribed_fields)
            FacebookPage.objects.update_or_create(
                page_id=page["id"],
                defaults={
                    "access_token": page["access_token"],
                    "name": page["name"],
                    "business": business,
                }
            )
        
        return HttpResponseRedirect(f"{FRONTEND_SOCAL_URL}?platform=facebook")

    except (Business.DoesNotExist, FacebookAPIError) as e:
        ErrorHandler.validation_error(
                message=f"error on facebook auth",
                field="facebook_oauth",
                error_code="INVALID_FACEBOOK_OAUTH",
            ) 
        return JsonResponse({"error": str(e)}, status=400)


@api_view(["GET"])
@transaction.atomic
def instagram_oauth_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")  # Can be a Business ID or session user info

    if not code or not state:
        return Response({"error": "Missing code or state"}, status=400)

    ig = InstagramAPI()

    try:
        subscribed_fields = [
            'comments',
            'mentions',
            'message_reactions',
            'messages',
            'messaging_handover',
            'messaging_optins',
            'messaging_referral',
            'messaging_seen',
            'messaging_postbacks',
            ]
        short_lived_token = ig.get_access_token(code)
        page = ig.get_user_pages(short_lived_token)
        sub = ig.instgram_subscribed_apps(page["user_id"], short_lived_token, subscribed_fields)
        long_lived_token = ig.exchange_for_long_lived_token(short_lived_token)

        business = Business.objects.get(id=state)

        InstagramAccount.objects.update_or_create(
            ig_id=page["user_id"],
            defaults={
                "access_token": long_lived_token,
                "username": page["username"],
                "business": business,
            }
        )
        
        return HttpResponseRedirect(f"{FRONTEND_SOCAL_URL}?platform=instagram")

    except (Business.DoesNotExist, FacebookAPIError) as e:
        ErrorHandler.validation_error(
                message=f"error on instagram auth",
                field="instagram_oauth",
                error_code="INVALID_INSTAGRAM_OAUTH",
            ) 
        return JsonResponse({"error": str(e)}, status=400)