from base64 import b64encode
import base64
from loguru import logger
from requests.adapters import HTTPAdapter
from requests.exceptions import HTTPError, RequestException, Timeout
from urllib3.util.retry import Retry
from django.conf import settings
import os
import time
import requests
from threading import Lock
from typing import Optional


class TokenManager:
    """
    A thread-safe singleton for obtaining and caching an OAuth access token.

    Use `TokenManager.get_instance(...)` to retrieve the shared instance. Calling
    `get_instance` with non-default parameters will replace the existing singleton
    with a newly initialized one.
    """

    _instance = None
    _lock = Lock()

    def __init__(
        self,
        encoded_credentials: Optional[str] = None,
        token_url: Optional[str] = None,
        use_form_auth: bool = False,
    ):
        """
        Initialize a new TokenManager.

        :param encoded_credentials: Base64-encoded "client_id:client_secret" string.
                                    If None, defaults to settings.VESSEL_OPENAI_TOKEN.
        :param token_url:           The endpoint to request a new token from.
                                    If None, defaults to settings.PINGFEDERATE_TOKEN_URL.
        :param use_form_auth:       Whether to send credentials in the POST body
                                    (True) or as a Basic Authorization header (False).
        """
        self._access_token: Optional[str] = None
        self._expiry_time: Optional[float] = None
        self._refresh_margin = 600  # 10 minutes buffer

        self.encoded_credentials = encoded_credentials or settings.VESSEL_OPENAI_TOKEN
        self.token_url = token_url
        self.use_form_auth = use_form_auth

    @staticmethod
    def get_instance(
        encoded_credentials: Optional[str] = None,
        token_url: Optional[str] = None,
        use_form_auth: bool = False,
    ):
        """
        Return the shared TokenManager instance, creating or replacing it if needed.

        If no instance exists, this will instantiate a new TokenManager using the
        provided parameters (or defaults, if all parameters are None/False). If an
        instance already exists but any of the three parameters are non-default,
        the existing instance will be discarded and a new one will be created
        with the given parameters.

        This method is thread-safe: concurrent calls will not produce more than
        one instance at a time.

        :param encoded_credentials: Base64-encoded credentials for the new instance,
                                    or None to keep existing credentials.
        :param token_url:           Token endpoint for the new instance, or None
                                    to keep the existing URL.
        :param use_form_auth:       Whether the new instance should use form-based
                                    authentication (True) or Basic auth (False).
        :return:                    The (possibly newly constructed) shared TokenManager.
        """
        if not TokenManager._instance or any(
            [encoded_credentials, token_url, use_form_auth]
        ):
            with TokenManager._lock:
                if not TokenManager._instance or any(
                    [encoded_credentials, token_url, use_form_auth]
                ):
                    TokenManager._instance = TokenManager(
                        encoded_credentials, token_url, use_form_auth
                    )
        return TokenManager._instance

    def _decode_credentials(self):
        decoded = base64.b64decode(self.encoded_credentials).decode("utf-8")
        client_id, client_secret = decoded.split(":", 1)
        return client_id, client_secret

    # def _refresh_token(self) -> str:
    #     client_id, client_secret = self._decode_credentials()
    #     response = requests.post(
    #         self.token_url,
    #         data={"grant_type": "client_credentials"},
    #         auth=(client_id, client_secret),
    #         headers={"Content-Type": "application/x-www-form-urlencoded"},
    #     )
    #     response.raise_for_status()
    #     return response.json()["access_token"]

    def _refresh_token(self) -> str:
        url = (
            (
                settings.PINGFEDERATE_TOKEN_URL.replace("dev", "stg")
                if settings.ENVIRONMENT.value == "staging"
                else settings.PINGFEDERATE_TOKEN_URL
            )
            if not self.token_url
            else self.token_url
        )
        if self.use_form_auth:
            client_id, client_secret = self._decode_credentials()
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
            data = {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            }
            response = requests.post(url, headers=headers, data=data)
        else:
            headers = {
                "Authorization": f"Basic {self.encoded_credentials}",
                "Content-Type": "application/x-www-form-urlencoded",
            }
            data = {"grant_type": "client_credentials"}
            response = requests.post(url, headers=headers, data=data)

        response.raise_for_status()
        return response.json()["access_token"]

    def get_valid_token(self, force_refresh=False) -> str:
        with self._lock:
            current_time = time.time()
            if (
                not self._access_token
                or not self._expiry_time
                or force_refresh
                or current_time + self._refresh_margin > self._expiry_time
            ):
                self._access_token = self._refresh_token()
                self._expiry_time = current_time + 1799  # ~30 min
            return self._access_token


class BaseService:
    BASE_URLS = {}
    AUTH_TYPE = "oauth"  # oauth | basic | none

    def __init__(
        self,
        encoded_credentials: Optional[str] = None,
        token_url: Optional[str] = None,
        use_form_auth: bool = False,
    ):
        self.environment = settings.APP_ENV
        self.base_url = self._get_base_url()
        self.session = self._create_session()
        self.token_manager = TokenManager.get_instance(
            encoded_credentials, token_url, use_form_auth
        )

    def _get_base_url(self):
        if not self.BASE_URLS:
            raise NotImplementedError("Child class must define BASE_URLS.")
        if self.environment in ["production", "prod"]:
            return self.BASE_URLS.get("prod") or self.BASE_URLS.get("production")

        return self.BASE_URLS.get(self.environment)

    def _create_session(self):
        session = requests.Session()
        retries = Retry(
            total=5,
            backoff_factor=1,
            status_forcelist=[502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retries)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _get_headers(self):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self.AUTH_TYPE == "oauth":
            token = self.token_manager.get_valid_token()
            headers["Authorization"] = f"Bearer {token}"

        return headers

    def _handle_response(self, response):
        try:
            response.raise_for_status()
        except HTTPError as http_err:
            return f"HTTP error: {http_err}"
        except Timeout as timeout_err:
            return f"Timeout: {timeout_err}"
        except RequestException as req_err:
            return f"Request error: {req_err}"
        return response.json()

    def _make_request(self, method, endpoint, **kwargs):
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()
        logger.info(f"headers to endpoint {headers}")
        logger.info(f"kwargs to endpoint {kwargs}")
        try:
            response = self.session.request(
                method, url, headers=headers, timeout=150, **kwargs
            )
            logger.info(f"response from endpoint::{response.content}")
            return self._handle_response(response)
        except Exception as e:
            return f"{method} request to {url} failed: {e}"

    def get(self, endpoint, **kwargs):
        return self._make_request("GET", endpoint, **kwargs)

    def post(self, endpoint, json=None, **kwargs):
        return self._make_request("POST", endpoint, json=json, **kwargs)

    def put(self, endpoint, json=None, **kwargs):
        return self._make_request("PUT", endpoint, json=json, **kwargs)

    def delete(self, endpoint, **kwargs):
        return self._make_request("DELETE", endpoint, **kwargs)

