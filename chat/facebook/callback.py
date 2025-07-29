from requests import Response
from rest_framework.decorators import api_view
from django.http import JsonResponse, HttpResponseRedirect

from business.models import Business
from chat.models import FacebookPage
from sanusi_backend.utils.facebook_api import FacebookAPI, FacebookAPIError
from sanusi_backend.utils.error_handler import ErrorHandler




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
        
        return HttpResponseRedirect("http://0.0.0.0:8080/facebook/connected-success")

    except (Business.DoesNotExist, FacebookAPIError) as e:
        ErrorHandler.validation_error(
                message=f"error on facebook auth",
                field="facebook_oauth",
                error_code="INVALID_FACEBOOK_OAUTH",
            ) 
        return JsonResponse({"error": str(e)}, status=400)