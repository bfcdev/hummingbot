import time
from typing import Any, Dict, Optional

import hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_constants as CONSTANTS
from hummingbot.core.api_throttler.async_throttler import AsyncThrottler
from hummingbot.core.web_assistant.auth import AuthBase
from hummingbot.core.web_assistant.connections.data_types import RESTRequest
from hummingbot.core.web_assistant.rest_pre_processors import RESTPreProcessorBase
from hummingbot.core.web_assistant.web_assistants_factory import WebAssistantsFactory


class LighterPerpetualRESTPreProcessor(RESTPreProcessorBase):
    """
    REST request pre-processor for Lighter Perpetual API
    Adds required headers to all REST requests
    """

    async def pre_process(self, request: RESTRequest) -> RESTRequest:
        if request.headers is None:
            request.headers = {}
        request.headers["Content-Type"] = "application/json"
        request.headers["Accept"] = "application/json"
        return request


def private_rest_url(path_url: str, domain: str = CONSTANTS.DOMAIN) -> str:
    """
    Build full REST URL for private endpoints
    Private and public endpoints use the same base URL on Lighter
    """
    return rest_url(path_url, domain)


def public_rest_url(path_url: str, domain: str = CONSTANTS.DOMAIN) -> str:
    """
    Build full REST URL for public endpoints
    """
    return rest_url(path_url, domain)


def rest_url(path_url: str, domain: str = CONSTANTS.DOMAIN) -> str:
    """
    Build full REST URL for any endpoint

    :param path_url: The endpoint path (e.g., "/api/v1/orderBooks")
    :param domain: The domain to use (mainnet or testnet)
    :return: Full URL
    """
    if domain == CONSTANTS.TESTNET_DOMAIN:
        base_url = CONSTANTS.TESTNET_BASE_URL
    else:
        base_url = CONSTANTS.PERPETUAL_BASE_URL

    return base_url + path_url


def wss_url(domain: str = CONSTANTS.DOMAIN) -> str:
    """
    Build WebSocket URL

    :param domain: The domain to use (mainnet or testnet)
    :return: WebSocket URL
    """
    if domain == CONSTANTS.TESTNET_DOMAIN:
        return CONSTANTS.TESTNET_WS_URL
    else:
        return CONSTANTS.PERPETUAL_WS_URL


def build_api_factory(
        throttler: Optional[AsyncThrottler] = None,
        auth: Optional[AuthBase] = None) -> WebAssistantsFactory:
    """
    Create WebAssistantsFactory with rate limiting and authentication

    :param throttler: AsyncThrottler instance for rate limiting
    :param auth: AuthBase instance for request signing
    :return: Configured WebAssistantsFactory
    """
    throttler = throttler or create_throttler()
    api_factory = WebAssistantsFactory(
        throttler=throttler,
        rest_pre_processors=[LighterPerpetualRESTPreProcessor()],
        auth=auth
    )
    return api_factory


def build_api_factory_without_time_synchronizer_pre_processor(
        throttler: Optional[AsyncThrottler] = None) -> WebAssistantsFactory:
    """
    Create WebAssistantsFactory without time synchronization
    Lighter uses blockchain-style nonces, not timestamps
    """
    throttler = throttler or create_throttler()
    api_factory = WebAssistantsFactory(
        throttler=throttler,
        rest_pre_processors=[LighterPerpetualRESTPreProcessor()]
    )
    return api_factory


def create_throttler() -> AsyncThrottler:
    """
    Create AsyncThrottler with Lighter rate limits

    :return: AsyncThrottler instance
    """
    return AsyncThrottler(CONSTANTS.RATE_LIMITS)


async def get_current_server_time(
        throttler: Optional[AsyncThrottler] = None,
        domain: str = CONSTANTS.DOMAIN) -> float:
    """
    Get current server time
    Lighter doesn't require time synchronization (uses nonces)
    Returns local time for compatibility

    :param throttler: AsyncThrottler instance (not used)
    :param domain: The domain to use (not used)
    :return: Current timestamp
    """
    return time.time()


def is_exchange_information_valid(rule: Dict[str, Any]) -> bool:
    """
    Verifies if a trading pair is enabled to operate based on its exchange information

    :param rule: The exchange information for a trading pair
    :return: True if the trading pair is enabled, False otherwise
    """
    # TODO: Add validation logic if Lighter provides status flags in market info
    # For now, assume all markets returned by API are valid
    return True
