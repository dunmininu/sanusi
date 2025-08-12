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
        # url = f"{self.base_url}/me?access_token={access_token}"
        # url = f"https://graph.facebook.com/me?access_token={access_token}"
        pages_url = f"{self.BASE_URL}/v23.0/me/accounts"
        pages_params = {
            "access_token": {access_token},
            "fields": "id,name,access_token,category"
        }
        
        pages_response = requests.get(pages_url, params=pages_params)
        pages_data = pages_response.json()

        if "data" not in pages_data or not pages_data["data"]:
            ErrorHandler.validation_error(
                message=f"Failed to retrieve data",
                field="data",
                error_code="INVALID_PAGES",
            ) 
            raise FacebookAPIError(f"Failed to retrieve pages")
        return pages_data["data"]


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

    
    def facebook_subscribed_apps(self, page_id: str,  access_token: str, subscribed_fields: list) -> str:
        url = f"{self.BASE_URL}/{page_id}/subscribed_apps"
        payload = {
            "subscribed_fields":",".join(subscribed_fields),
            "access_token": {access_token}
        }
        response = requests.post(url, data=payload)
        data = response.json()

        if "success" not in data:
            ErrorHandler.validation_error(
                message=f"Failed to subscribed apps",
                field="success",
                error_code="INVALID_APP_SUBSCRIPTION",
            ) 
            raise FacebookAPIError(f"Failed to subscribed apps")
        return data["success"]
    
    def facebook_page_user(self, sender_psid: str,  access_token: str) -> str:
        url = f"{self.BASE_URL}/{sender_psid}"
        params = {
            "fields": "id,name,first_name,last_name,profile_pic",
            "access_token": access_token
        }
        response = requests.get(url, params=params)
        data = response.json()
        print(f'data : {data}')

        if "data" not in data or not data["data"]:
            ErrorHandler.validation_error(
                message=f"Failed to retrieve user data",
                field="data",
                error_code="INVALID_USER",
            ) 
            raise FacebookAPIError(f"Failed to retrieve user data")
        return data["data"]








class InstagramAPI:
    BASE_URL = settings.INSTAGRAM_BASE_URL
    BASE_URL_GRAPH = settings.INSTAGRAM_BASE_URL_GRAPH 

    def __init__(self, api_version="v23.0"):
        self.api_version = api_version
        self.base_url = f"{self.BASE_URL}/{self.api_version}"

    def get_access_token(self, code: str) -> str:
        url = f"{self.BASE_URL}/oauth/access_token"
        payload = {
            "client_id": settings.INSTAGRAM_APP_ID,
            "redirect_uri": settings.INSTAGRAM_REDIRECT_URI,
            "client_secret": settings.INSTAGRAM_APP_SECRET,
            "code": code,
            "grant_type":"authorization_code"
        }
        response = requests.post(url, data=payload)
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


    def instgram_subscribed_apps(self, page_id: str,  access_token: str, subscribed_fields: list) -> str:
        url = f"{self.BASE_URL_GRAPH}/v23.0/{page_id}/subscribed_apps"
        payload = {
            "subscribed_fields": ",".join(subscribed_fields),
            "access_token": {access_token}
        }
        response = requests.post(url, data=payload)
        data = response.json()

        if "success" not in data:
            ErrorHandler.validation_error(
                message=f"Failed to subscribed apps",
                field="success",
                error_code="INVALID_APP_SUBSCRIPTION",
            ) 
            raise FacebookAPIError(f"Failed to subscribed apps")
        return data["success"]


    def instagram_page_user(self, sender_psid: str,  access_token: str) -> str:
        url = f"{self.BASE_URL_GRAPH}/{sender_psid}"
        params = {
            "fields": "id,name,username,profile_pic, follower_count, is_user_follow_business, is_business_follow_user",
            "access_token": access_token
        }
        response = requests.get(url, params=params)
        data = response.json()
        print(f'data : {data}')

        if "id" not in data:
            ErrorHandler.validation_error(
                message=f"Failed to retrieve user data",
                field="data",
                error_code="INVALID_USER",
            ) 
            raise FacebookAPIError(f"Failed to retrieve user data")
        return data


class FacebookMessageAPI:
    BASE_URL = settings.FACEBOOK_BASE_URL

    def __init__(self, api_version="v23.0"):
        self.api_version = api_version
        self.base_url = f"{self.BASE_URL}/{self.api_version}"

    def send_msg_response(self, **kwargs) -> dict:
        """
        Send a message response via Facebook Messenger API
        
        Required kwargs:
        - text: Message text
        - page_id: Facebook page ID
        - page_access_token: Page access token
        - recipient_id: Recipient's ID
        
        Optional kwargs:
        - attachment_type: Type of attachment (image, video, audio, file)
        - media: List of media dictionaries containing 'type' and 'payload_url'
        - reply_to: Message ID to reply to
        """
        try:
            # Extract required parameters
            text = kwargs.get('text', '')
            page_id = kwargs['page_id']
            page_access_token = kwargs['page_access_token']
            recipient_id = kwargs['recipient_id']
            
            # Extract optional parameters
            attachment_type = kwargs.get('attachment_type')
            media = kwargs.get('media', [])
            reply_to = kwargs.get('reply_to')
            
            url = f"{self.base_url}/{page_id}/messages?access_token={page_access_token}"
            
            payload = {
                "recipient": {
                    "id": recipient_id
                },
                    
            }
            if text and text != '':
                payload["message"] = {
                   "text": text 
                }
            
            # Add attachments if specified
            if attachment_type and media:
                if len(media) == 1:
                    # Single attachment
                    media_item = media[0]
                    media_type = media_item.get('type', "image")
                    payload_url = media_item.get('payload_url', '')

                    
                    payload["message"]["attachment"] = {
                        "type": media_type,
                        "payload": {
                            "url": payload_url,
                            "is_reusable": True
                        }
                    }
                else:
                    # Multiple attachments - use template with elements
                    for media_item in media:
                        media_type = media_item.get('type')
                        payload_url = media_item.get('payload_url')
                        
                    
                        payload["message"]["attachments"] = {
                            "type": media_type,
                            "payload": {
                                "url": payload_url,
                            "is_reusable": True
                            }
                        }
            
            # Add reply_to if specified
            if reply_to:
                payload["reply_to"] = {
                    "mid": reply_to
                }
            
            response = requests.post(url, json=payload)
            data = response.json()
            # Check for API errors
            if response.status_code != 200 or "error" in data:
                logger.warning(f"Failed to send message response: {data}")
                ErrorHandler.validation_error(
                    message="Failed to send message response",
                    field="message_send",
                    error_code="MESSAGE_SEND_FAILED",
                )
                raise FacebookAPIError("Failed to send message response")
            
            return response
        
        except KeyError as e:
            logger.warning(f"Missing required parameter: {e}")
            ErrorHandler.validation_error(
                message=f"Missing required parameter: {e}",
                field=str(e),
                error_code="MISSING_PARAMETER",
            )
            raise FacebookAPIError(f"Missing required parameter: {e}")
        
        except requests.RequestException as e:
            logger.warning(f"Request failed to send message: {str(e)}")
            ErrorHandler.validation_error(
                message="Request failed to send message",
                field="network_request",
                error_code="NETWORK_ERROR",
            )
            raise FacebookAPIError("Request failed to send message")
        
        except Exception as e:
            logger.warning(f"Unexpected error sending message: {str(e)}")
            ErrorHandler.validation_error(
                message="Unexpected error sending message",
                field="general",
                error_code="UNEXPECTED_ERROR",
            )
            raise FacebookAPIError("Unexpected error sending message")


class InstgramMessageAPI:
    BASE_URL = settings.INSTAGRAM_BASE_URL_GRAPH

    def __init__(self, api_version="v23.0"):
        self.api_version = api_version
        self.base_url = f"{self.BASE_URL}/{self.api_version}"

    def send_msg_response(self, **kwargs) -> dict:
        """
        Send a message response via Instgram Messenger API
        
        Required kwargs:
        - text: Message text
        - ig_id: Instagram account ID
        - page_access_token: Page access token
        - recipient_id: Recipient's ID
        
        Optional kwargs:
        - attachment_type: Type of attachment (image, video, audio, file)
        - media: List of media dictionaries containing 'type' and 'payload_url'
        - reply_to: Message ID to reply to
        """
        try:
            # Extract required parameters
            text = kwargs.get('text', '')
            ig_id = kwargs['ig_id']
            page_access_token = kwargs['page_access_token']
            recipient_id = kwargs['recipient_id']
            
            # Extract optional parameters
            attachment_type = kwargs.get('attachment_type')
            media = kwargs.get('media', [])
            sender_action = kwargs.get('sender_action')
            message_id = kwargs.get('message_id')
            reaction = kwargs.get('reaction')
            
            url = f"{self.base_url}/{ig_id}/messages"
            headers = {
                "Authorization": f"Bearer {page_access_token}",
                "Content-Type": "application/json"
            }
            
            # Base payload structure
            payload = {
                "recipient": {
                    "id": recipient_id
                },
                    
            }
            if text and text != '':
                payload["message"] = {
                   "text": text 
                }
                # payload = {
                #     "recipient": {
                #         "id": recipient_id
                #     },
                #     "message": {
                #         "text": text
                #     }
                # }
            
            # Add attachments if specified
            if message_id and sender_action and reaction:
                payload["sender_action"] = {sender_action},
                payload["payload"] = {
                    "message_id": message_id,
                    "reaction": reaction,
                }
            if attachment_type and media:
                if len(media) == 1:
                    # Single attachment
                    media_item = media[0]
                    media_type = media_item.get('type', "image")
                    payload_url = media_item.get('payload_url', '')

                    
                    payload["message"]["attachment"] = {
                        "type": media_type,
                        "payload": {
                            "url": payload_url,
                        }
                    }
                else:
                    # Multiple attachments - use template with elements
                    for media_item in media:
                        media_type = media_item.get('type')
                        payload_url = media_item.get('payload_url')
                        
                    
                        payload["message"]["attachments"] = {
                            "type": media_type,
                            "payload": {
                                "url": payload_url,
                            }
                        }
            
            
            response = requests.post(url, headers=headers, json=payload)
            data = response.json()
            # Check for API errors
            if response.status_code != 200 or "error" in data:
                logger.warning(f"Failed to send message response: {data}")
                ErrorHandler.validation_error(
                    message="Failed to send message response",
                    field="message_send",
                    error_code="MESSAGE_SEND_FAILED",
                )
                raise FacebookAPIError("Failed to send message response")
            
            return response
        
        except KeyError as e:
            logger.warning(f"Missing required parameter: {e}")
            ErrorHandler.validation_error(
                message=f"Missing required parameter: {e}",
                field=str(e),
                error_code="MISSING_PARAMETER",
            )
            raise FacebookAPIError(f"Missing required parameter: {e}")
        
        except requests.RequestException as e:
            logger.warning(f"Request failed to send message: {str(e)}")
            ErrorHandler.validation_error(
                message="Request failed to send message",
                field="network_request",
                error_code="NETWORK_ERROR",
            )
            raise FacebookAPIError("Request failed to send message")
        
        except Exception as e:
            logger.warning(f"Unexpected error sending message: {str(e)}")
            ErrorHandler.validation_error(
                message="Unexpected error sending message",
                field="general",
                error_code="UNEXPECTED_ERROR",
            )
            raise FacebookAPIError("Unexpected error sending message")