"""
Authentication module for Lighter Perpetual connector.

This module wraps the Lighter SDK's SignerClient to provide authentication
functionality compatible with Hummingbot's AuthBase interface.

Lighter uses a C library (lighter-signer) for transaction signing, accessed via
the lighter-python SDK. Unlike typical crypto exchange APIs that use API key/secret
headers, Lighter requires:
1. Signing transactions with the C library
2. Submitting signed transactions to /api/v1/sendTx
3. Nonce management per API key

References:
- Lighter SDK: lighter.signer_client.SignerClient
- Lighter API: https://apidocs.lighter.xyz
"""

import sys
from typing import Any, Dict, Optional

from hummingbot.connector.derivative.lighter_perpetual import lighter_perpetual_constants as CONSTANTS
from hummingbot.core.web_assistant.auth import AuthBase
from hummingbot.core.web_assistant.connections.data_types import RESTRequest, WSRequest

# Import Lighter SDK
# Note: lighter-python must be installed in the environment
try:
    from lighter.signer_client import SignerClient
    from lighter import nonce_manager
except ImportError as e:
    raise ImportError(
        "Lighter SDK not found. Install with: pip install git+https://github.com/lighter-xyz/lighter-python.git"
    ) from e


class LighterPerpetualAuth(AuthBase):
    """
    Authentication class for Lighter Perpetual exchange.

    Wraps the Lighter SDK's SignerClient to provide transaction signing
    functionality required by the Lighter API.

    Unlike traditional exchange APIs, Lighter transactions are signed locally
    using a C library and submitted as signed payloads to /api/v1/sendTx.
    """

    def __init__(
        self,
        account_index: int,
        api_key_dict: Dict[int, str],
        base_url: str = CONSTANTS.REST_URL,
        nonce_management_type: str = "optimistic"
    ):
        """
        Initialize Lighter authentication.

        Args:
            account_index: Lighter account index
            api_key_dict: Dictionary mapping API key index -> private key
                          Example: {0: "0xabcd...", 1: "0xef12..."}
            base_url: Lighter API base URL (default: mainnet)
            nonce_management_type: "optimistic" or "safe" nonce management
        """
        self._account_index = account_index
        self._api_key_dict = api_key_dict
        self._base_url = base_url

        # Map nonce management type string to enum
        nonce_type = (
            nonce_manager.NonceManagerType.OPTIMISTIC
            if nonce_management_type == "optimistic"
            else nonce_manager.NonceManagerType.SAFE
        )

        # Initialize Lighter SDK SignerClient
        self._signer = SignerClient(
            url=base_url,
            account_index=account_index,
            api_private_keys=api_key_dict,
            nonce_management_type=nonce_type
        )

    @property
    def account_index(self) -> int:
        """Get account index."""
        return self._account_index

    @property
    def signer(self) -> SignerClient:
        """Get underlying SignerClient for direct access if needed."""
        return self._signer

    async def rest_authenticate(self, request: RESTRequest) -> RESTRequest:
        """
        Add authentication to REST request.

        Note: Most Lighter authenticated endpoints use signed transactions
        submitted via POST /api/v1/sendTx, not traditional auth headers.

        This method is a pass-through for most requests. The main connector
        will use the sign_* methods to create signed transactions.

        Args:
            request: REST request to authenticate

        Returns:
            Authenticated request (typically unchanged)
        """
        # Lighter doesn't use traditional auth headers for most endpoints.
        # Transactions are signed and submitted via /sendTx.
        # If auth token is needed for specific endpoints, add logic here.
        return request

    async def ws_authenticate(self, request: WSRequest) -> WSRequest:
        """
        Add authentication to WebSocket request.

        Note: Need to verify if Lighter WebSocket requires authentication.
        If it does, may need to use create_auth_token_with_expiry().

        Args:
            request: WebSocket request to authenticate

        Returns:
            Authenticated request
        """
        # TODO: Verify if Lighter WebSocket needs auth
        # If yes, use self._signer.create_auth_token_with_expiry()
        return request

    def create_auth_token(self, deadline: int = 600) -> tuple[Optional[str], Optional[str]]:
        """
        Create authentication token for WebSocket or authenticated endpoints.

        Args:
            deadline: Token validity in seconds (default: 10 minutes)

        Returns:
            Tuple of (auth_token, error)
        """
        return self._signer.create_auth_token_with_expiry(deadline=deadline)

    async def sign_create_order(
        self,
        market_index: int,
        client_order_index: int,
        base_amount: int,
        price: int,
        is_ask: bool,
        order_type: int,
        time_in_force: int,
        reduce_only: bool = False,
        trigger_price: int = 0,
        order_expiry: int = -1,
        nonce: int = -1,
        api_key_index: int = 255
    ) -> tuple[Any, Any, Optional[str]]:
        """
        Sign and submit create order transaction.

        Args:
            market_index: Market ID
            client_order_index: Client-assigned order ID
            base_amount: Order size (in base asset units, scaled)
            price: Order price (scaled by price decimals)
            is_ask: True for sell, False for buy
            order_type: Order type (0=limit, 1=market, etc.)
            time_in_force: TIF (0=IOC, 1=GTT, 2=post-only)
            reduce_only: Reduce-only flag
            trigger_price: Trigger price for stop orders
            order_expiry: Order expiry timestamp (-1 = 28 days)
            nonce: Transaction nonce (-1 = auto)
            api_key_index: API key index (255 = auto)

        Returns:
            Tuple of (CreateOrder object, RespSendTx, error)
        """
        return await self._signer.create_order(
            market_index=market_index,
            client_order_index=client_order_index,
            base_amount=base_amount,
            price=price,
            is_ask=is_ask,
            order_type=order_type,
            time_in_force=time_in_force,
            reduce_only=reduce_only,
            trigger_price=trigger_price,
            order_expiry=order_expiry,
            nonce=nonce,
            api_key_index=api_key_index
        )

    async def sign_create_market_order(
        self,
        market_index: int,
        client_order_index: int,
        base_amount: int,
        avg_execution_price: int,
        is_ask: bool,
        reduce_only: bool = False,
        nonce: int = -1,
        api_key_index: int = 255
    ) -> tuple[Any, Any, Optional[str]]:
        """
        Sign and submit market order transaction.

        Args:
            market_index: Market ID
            client_order_index: Client-assigned order ID
            base_amount: Order size (in base asset units, scaled)
            avg_execution_price: Expected execution price (for slippage limit)
            is_ask: True for sell, False for buy
            reduce_only: Reduce-only flag
            nonce: Transaction nonce (-1 = auto)
            api_key_index: API key index (255 = auto)

        Returns:
            Tuple of (CreateOrder object, RespSendTx, error)
        """
        return await self._signer.create_market_order(
            market_index=market_index,
            client_order_index=client_order_index,
            base_amount=base_amount,
            avg_execution_price=avg_execution_price,
            is_ask=is_ask,
            reduce_only=reduce_only,
            nonce=nonce,
            api_key_index=api_key_index
        )

    async def sign_cancel_order(
        self,
        market_index: int,
        order_index: int,
        nonce: int = -1,
        api_key_index: int = 255
    ) -> tuple[Any, Any, Optional[str]]:
        """
        Sign and submit cancel order transaction.

        Args:
            market_index: Market ID
            order_index: Order ID to cancel
            nonce: Transaction nonce (-1 = auto)
            api_key_index: API key index (255 = auto)

        Returns:
            Tuple of (CancelOrder object, RespSendTx, error)
        """
        return await self._signer.cancel_order(
            market_index=market_index,
            order_index=order_index,
            nonce=nonce,
            api_key_index=api_key_index
        )

    def get_next_nonce(self, api_key_index: int = 0) -> tuple[int, int]:
        """
        Get next nonce for transaction.

        Args:
            api_key_index: API key index

        Returns:
            Tuple of (api_key_index, nonce)
        """
        return self._signer.nonce_manager.next_nonce()

    async def close(self):
        """Close the signer client and cleanup resources."""
        if hasattr(self._signer, 'close'):
            await self._signer.close()
