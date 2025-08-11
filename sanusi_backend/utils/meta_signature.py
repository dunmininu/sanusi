import hashlib
import hmac
from django.conf import settings


def verify_signature(request):
    signature = request.headers.get('X-Hub-Signature')
    if not signature:
        return False

    expected_signature = hmac.new(
        key=settings.FACEBOOK_APP_SECRET.encode(),
        msg=request.body,
        digestmod=hashlib.sha1
    ).hexdigest()

    return hmac.compare_digest(signature.split('=')[1], expected_signature)

def verify_signature_ig(request):
    signature = request.headers.get('X-Hub-Signature')
    if not signature:
        return False

    expected_signature = hmac.new(
        key=settings.INSTAGRAM_APP_SECRET.encode(),
        msg=request.body,
        digestmod=hashlib.sha1
    ).hexdigest()

    return hmac.compare_digest(signature.split('=')[1], expected_signature)

