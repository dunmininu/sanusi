import requests
from django.conf import settings
from sanusi_backend.utils.error_handler import ErrorHandler
import logging

logger = logging.getLogger(__name__)
class FacebookAPIError(Exception):
    pass


class FacebookAPI:
    BASE_URL = settings.FACEBOOK_BASE_URL

    def __init__(self, api_version="v23.0"):
        self.api_version = api_version
        self.base_url = f"{self.BASE_URL}/{self.api_version}"

    def get_access_token(self, code: str) -> str:
        url = f"{self.BASE_URL}/v23.0/oauth/access_token"
        params = {
            "client_id": settings.FACEBOOK_APP_ID,
            "redirect_uri": settings.FACEBOOK_REDIRECT_URI,
            "client_secret": settings.FACEBOOK_APP_SECRET,
            "code": code,
        }
        response = requests.get(url, params=params)
        data = response.json()

        if "access_token" not in data:
            logger.warning(f"Facebook token exchange failed: {data}")
            ErrorHandler.validation_error(
                message=f"Failed to retrieve access token",
                field="access_token",
                error_code="INVALID_ACCESS_TOKEN",
            ) 
            raise FacebookAPIError(f"Failed to retrieve access token")
        
        return data["access_token"]

    def get_user_pages(self, access_token: str) -> list[dict]:
        url = f"{self.base_url}/me/accounts"
        params = {"access_token": access_token}
        response = requests.get(url, params=params)
        data = response.json()

        if "data" not in data:
            ErrorHandler.validation_error(
                message=f"Failed to retrieve data",
                field="data",
                error_code="INVALID_PAGES",
            ) 
            raise FacebookAPIError(f"Failed to retrieve pages")
        
        return data["data"]


    def exchange_for_long_lived_token(self, short_lived_token: str) -> str:
        url = f"{self.BASE_URL}/v23.0/oauth/access_token"
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": settings.FACEBOOK_APP_ID,
            "client_secret": settings.FACEBOOK_APP_SECRET,
            "fb_exchange_token": short_lived_token,
        }
        response = requests.get(url, params=params)
        data = response.json()

        if "access_token" not in data:
            logger.warning(f"Failed to exchange for long-lived token: {data}")
            ErrorHandler.validation_error(
                message="Failed to exchange for long-lived token",
                field="access_token",
                error_code="INVALID_ACCESS_TOKEN",
            ) 
            raise FacebookAPIError("Failed to exchange for long-lived token")

        return data["access_token"]




class InstagramAPI:
    BASE_URL = settings.INSTAGRAM_BASE_URL
    BASE_URL_GRAPH = settings.INSTAGRAM_BASE_URL_GRAPH 

    def __init__(self, api_version="v23.0"):
        self.api_version = api_version
        self.base_url = f"{self.BASE_URL}/{self.api_version}"

    def get_access_token(self, code: str) -> str:
        url = f"{self.BASE_URL}/oauth/access_token"
        params = {
            "client_id": settings.INSTAGRAM_APP_ID,
            "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
            "client_secret": settings.INSTAGRAM_APP_SECRET,
            "code": code,
            "grant_type":"authorization_code"
        }
        response = requests.post(url, data=params)
        data = response.json()

        if "access_token" not in data:
            ErrorHandler.validation_error(
                message=f"Failed to retrieve access token",
                field="access_token",
                error_code="INVALID_ACCESS_TOKEN",
            ) 
            raise FacebookAPIError(f"Failed to retrieve access token")
        
        
        return data["access_token"]


    def get_user_pages(self, access_token: str) -> list[dict]:
        url = f"{self.BASE_URL_GRAPH}/v23.0/me?fields=user_id,username"
        params = {"access_token": access_token}
        response = requests.get(url, params=params)
        data = response.json()

        if not data:
            logger.warning(f"data IG: {response.status_code} - {response.text} -{data}")
            ErrorHandler.validation_error(
                message=f"Failed to retrieve ig data",
                field="data",
                error_code="INVALID_PAGE",
            ) 
            raise FacebookAPIError(f"Failed to retrieve ig page")
        
        return data


    def exchange_for_long_lived_token(self, short_lived_token: str) -> str:
        url = f"{self.BASE_URL_GRAPH}/access_token"
        params = {
            "grant_type": "ig_exchange_token",
            "client_id": settings.INSTAGRAM_APP_ID,
            "client_secret": settings.INSTAGRAM_APP_SECRET,
            "access_token": short_lived_token,
        }
        response = requests.get(url, params=params)
        data = response.json()

        if "access_token" not in data:
            logger.warning(f"Failed to exchange for long-lived token: {data}")
            ErrorHandler.validation_error(
                message="Failed to exchange for long-lived token",
                field="access_token",
                error_code="INVALID_ACCESS_TOKEN",
            ) 
            raise FacebookAPIError("Failed to exchange for long-lived token")

        return data["access_token"]
    

    def exchange_for_long_lived_token_refresh_access_token(self, long_lived_tokenn: str) -> str:
        url = f"{self.BASE_URL_GRAPH}/access_token"
        params = {
            "grant_type": "ig_refresh_token",
            "access_token": long_lived_tokenn,
        }
        response = requests.get(url, params=params)
        data = response.json()

        if "access_token" not in data:
            logger.warning(f"Failed to ig refresh token  for long-lived token: {data}")
            ErrorHandler.validation_error(
                message="Failed to ig refresh token for long-lived token",
                field="access_token",
                error_code="INVALID_ACCESS_TOKEN",
            ) 
            raise FacebookAPIError("Failed to ig refresh token for long-lived token")

        return data["access_token"]

