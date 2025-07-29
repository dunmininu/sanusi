from rest_framework.decorators import api_view
from django.http import JsonResponse, HttpResponseRedirect

from business.models import Business
from chat.models import FacebookPage
from sanusi_backend.utils.facebook_api import FacebookAPI, FacebookAPIError
from sanusi_backend.utils.error_handler import ErrorHandler
import uuid


def generate_unique_facebook_verify_token():
    while True:
        token = str(uuid.uuid4())
        if not FacebookPage.objects.filter(facebook_verify_token=token).exists():
            return token



@api_view(["GET"])
def facebook_oauth_callback(request):
    code = request.GET.get("code")
    state = request.GET.get("state")  # Can be a Business ID or session user info
    verify_token = request.GET.get("verify_token")

    fb = FacebookAPI()

    try:
        access_token = fb.get_access_token(code)
        pages = fb.get_user_pages(access_token)

        business = Business.objects.get(id=state)

        for page in pages:
            FacebookPage.objects.update_or_create(
                page_id=page["id"],
                defaults={
                    "access_token": page["access_token"],
                    "name": page["name"],
                    "business": business,
                    "facebook_verify_token": verify_token
                }
            )
        
        return HttpResponseRedirect("http://0.0.0.0:8080/facebook/connected-success")

    except (Business.DoesNotExist, FacebookAPIError) as e:
        ErrorHandler.validation_error(
                message=f"error: {str(e)}",
                field="facebook_oauth",
                error_code="INVALID_FACEBOOK_OAUTH",
            ) 
        return JsonResponse({"error": str(e)}, status=400)
