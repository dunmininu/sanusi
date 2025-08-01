from django.conf import settings
from requests import Response
from rest_framework.decorators import api_view
from django.http import JsonResponse, HttpResponseRedirect

from business.models import Business
from chat.models import FacebookPage, InstagramAccount
from sanusi_backend.utils.facebook_api import FacebookAPI, FacebookAPIError, InstagramAPI
from sanusi_backend.utils.error_handler import ErrorHandler

FRONTEND_SOCAL_URL  = settings.FRONTEND_SOCAL_URL 

# https://developers.facebook.com/docs/
# https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login
# https://developers.facebook.com/docs/messenger-platform
@api_view(["GET"])
def facebook_oauth_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")  # Can be a Business ID or session user info

    if not code or not state:
        return Response({"error": "Missing code or state"}, status=400)

    fb = FacebookAPI()

    try:
        short_lived_token = fb.get_access_token(code)
        pages = fb.get_user_pages(short_lived_token)
        long_lived_token = fb.exchange_for_long_lived_token(short_lived_token)

        business = Business.objects.get(id=state)

        for page in pages:
            FacebookPage.objects.update_or_create(
                page_id=page["id"],
                defaults={
                    "access_token": long_lived_token,
                    "name": page["name"],
                    "business": business,
                }
            )
        
        return HttpResponseRedirect(FRONTEND_SOCAL_URL)

    except (Business.DoesNotExist, FacebookAPIError) as e:
        ErrorHandler.validation_error(
                message=f"error on facebook auth",
                field="facebook_oauth",
                error_code="INVALID_FACEBOOK_OAUTH",
            ) 
        return JsonResponse({"error": str(e)}, status=400)


@api_view(["GET"])
def instagram_oauth_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")  # Can be a Business ID or session user info

    if not code or not state:
        return Response({"error": "Missing code or state"}, status=400)

    ig = InstagramAPI()

    try:
        short_lived_token = ig.get_access_token(code)
        page = ig.get_user_pages(short_lived_token)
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
        
        return HttpResponseRedirect(FRONTEND_SOCAL_URL)

    except (Business.DoesNotExist, FacebookAPIError) as e:
        ErrorHandler.validation_error(
                message=f"error on instagram auth",
                field="instagram_oauth",
                error_code="INVALID_INSTAGRAM_OAUTH",
            ) 
        return JsonResponse({"error": str(e)}, status=400)