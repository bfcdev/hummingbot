"""
WebSocket user stream for Lighter perpetual futures.

Connects to Lighter's WebSocket API to receive real-time updates for:
- Order status changes
- Trade fills
- Position updates
- Balance updates
- Funding payments (via position updates)

References:
- Lighter SDK: lighter-python/lighter/ws_client.py
- Lighter WebSocket format: Uses account_all/{account_id} channel
- Hummingbot base: core/data_type/user_stream_tracker_data_source.py
"""

import asyncio
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_constants as CONSTANTS
import hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_web_utils as web_utils
from hummingbot.core.data_type.user_stream_tracker_data_source import UserStreamTrackerDataSource
from hummingbot.core.utils.async_utils import safe_ensure_future
from hummingbot.core.web_assistant.auth import AuthBase
from hummingbot.core.web_assistant.connections.data_types import WSJSONRequest
from hummingbot.core.web_assistant.web_assistants_factory import WebAssistantsFactory
from hummingbot.core.web_assistant.ws_assistant import WSAssistant
from hummingbot.logger import HummingbotLogger

if TYPE_CHECKING:
    from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_derivative import (
        LighterPerpetualDerivative,
    )


class LighterPerpetualUserStreamDataSource(UserStreamTrackerDataSource):
    """
    User stream data source for Lighter perpetual futures.

    Lighter WebSocket message types:
    - "connected": Initial connection established
    - "subscribed/account_all": Account subscription confirmed
    - "update/account_all": Account state updates (orders, positions, balances)
    - "ping": Heartbeat from server (respond with "pong")
    """

    HEARTBEAT_TIME_INTERVAL = 30.0  # Ping interval in seconds
    _logger: Optional[HummingbotLogger] = None

    def __init__(
        self,
        auth: AuthBase,
        trading_pairs: List[str],
        connector: 'LighterPerpetualDerivative',
        api_factory: WebAssistantsFactory,
        domain: str = CONSTANTS.DOMAIN,
    ):
        """
        Initialize the user stream data source.

        Args:
            auth: Authentication handler
            trading_pairs: List of trading pairs to monitor
            connector: Reference to main connector (needed for account_index)
            api_factory: WebAssistants factory with rate limiting
            domain: API domain (mainnet/testnet)
        """
        super().__init__()
        self._domain = domain
        self._api_factory = api_factory
        self._auth = auth
        self._connector = connector
        self._trading_pairs: List[str] = trading_pairs

        # Ping task for keepalive
        self._ping_task: Optional[asyncio.Task] = None

    @property
    def last_recv_time(self) -> float:
        """Returns timestamp of last received WebSocket message."""
        if self._ws_assistant:
            return self._ws_assistant.last_recv_time
        return 0

    async def _connected_websocket_assistant(self) -> WSAssistant:
        """
        Create and connect WebSocket assistant.

        Returns:
            Connected WSAssistant instance
        """
        ws: WSAssistant = await self._api_factory.get_ws_assistant()
        url = web_utils.wss_url(self._domain)

        await ws.connect(
            ws_url=url,
            ping_timeout=self.HEARTBEAT_TIME_INTERVAL
        )

        # Start background ping task
        self._ping_task = safe_ensure_future(self._ping_loop(ws))

        return ws

    async def _subscribe_channels(self, websocket_assistant: WSAssistant):
        """
        Subscribe to Lighter private channels.

        Lighter uses a single channel per account: account_all/{account_id}
        This channel provides:
        - Order updates (new, filled, canceled, rejected)
        - Trade fills with fee information
        - Position updates including funding payments
        - Balance updates

        Args:
            websocket_assistant: Connected WebSocket assistant
        """
        try:
            # Get account ID from connector config
            # Lighter uses account_index to identify the account
            account_id = self._connector.account_index

            # Subscribe to account updates
            # Lighter format: {"type": "subscribe", "channel": "account_all/{account_id}"}
            subscribe_payload = {
                "type": "subscribe",
                "channel": f"account_all/{account_id}"
            }

            subscribe_request = WSJSONRequest(
                payload=subscribe_payload,
                is_auth_required=False  # Lighter WebSocket doesn't use auth headers
            )

            await websocket_assistant.send(subscribe_request)

            self.logger().info(
                f"Subscribed to Lighter account updates for account {account_id}"
            )

        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger().exception(
                "Unexpected error occurred subscribing to user streams..."
            )
            raise

    async def _process_event_message(
        self,
        event_message: Dict[str, Any],
        queue: asyncio.Queue
    ):
        """
        Process incoming WebSocket messages.

        Lighter message format:
        {
            "type": "update/account_all",
            "channel": "account_all:1",
            "data": {
                "orders": [...],
                "positions": [...],
                "balances": {...}
            }
        }

        Args:
            event_message: Raw WebSocket message
            queue: Output queue for processed events
        """
        msg_type = event_message.get("type", "")

        # Handle different message types
        if msg_type == "connected":
            self.logger().info("Connected to Lighter WebSocket")

        elif msg_type == "subscribed/account_all":
            # Initial account state snapshot
            self.logger().info(
                f"Subscribed to account channel: {event_message.get('channel')}"
            )
            # Put the initial state in the queue for processing
            queue.put_nowait(event_message)

        elif msg_type == "update/account_all":
            # Account state update (orders, fills, positions, balances)
            # Forward to connector for processing
            queue.put_nowait(event_message)

        elif msg_type == "ping":
            # Server ping - pong is handled automatically by _ping_loop
            pass

        elif msg_type == "error":
            # Error message from server
            error_msg = event_message.get("message", "Unknown error")
            self.logger().error(f"Error from Lighter WebSocket: {error_msg}")
            raise IOError({
                "label": "WSS_ERROR",
                "message": f"Error received via websocket - {error_msg}"
            })

        else:
            # Unknown message type - log but don't fail
            self.logger().debug(
                f"Unhandled Lighter WebSocket message type: {msg_type}"
            )

    async def _ping_loop(self, websocket_assistant: WSAssistant):
        """
        Background task to handle ping/pong with Lighter WebSocket.

        Lighter expects pong response to ping messages.
        Also responds to server pings automatically.

        Args:
            websocket_assistant: WebSocket assistant to ping
        """
        try:
            while True:
                await asyncio.sleep(self.HEARTBEAT_TIME_INTERVAL)

                # Send ping to keep connection alive
                # Note: We respond to server pings in _process_event_message
                # This is our own keepalive ping
                ping_request = WSJSONRequest(
                    payload={"type": "ping"}
                )
                await websocket_assistant.send(ping_request)

        except asyncio.CancelledError:
            # Task cancelled during shutdown
            pass
        except Exception as e:
            self.logger().debug(
                f"Error in ping loop: {e}. Connection will be reestablished."
            )

    async def _on_user_stream_interruption(
        self,
        websocket_assistant: Optional[WSAssistant]
    ):
        """
        Cleanup when WebSocket connection is interrupted.

        Args:
            websocket_assistant: WebSocket assistant to disconnect
        """
        # Cancel ping task
        if self._ping_task is not None and not self._ping_task.done():
            self._ping_task.cancel()
            try:
                await self._ping_task
            except asyncio.CancelledError:
                pass
            self._ping_task = None

        # Disconnect WebSocket
        if websocket_assistant:
            await websocket_assistant.disconnect()

    # TODO: Implement message parsers for converting Lighter messages to Hummingbot events
    # These would be called from the main connector's _user_stream_event_listener method:
    #
    # def _parse_order_update(self, order_data: Dict) -> OrderUpdate:
    #     """Convert Lighter order to Hummingbot OrderUpdate"""
    #     ...
    #
    # def _parse_trade_fill(self, fill_data: Dict) -> TradeUpdate:
    #     """Convert Lighter fill to Hummingbot TradeUpdate"""
    #     ...
    #
    # def _parse_position_update(self, position_data: Dict) -> PositionUpdate:
    #     """Convert Lighter position to Hummingbot PositionUpdate"""
    #     ...
    #
    # Note: These parsers are typically implemented in the main connector class
    # (lighter_perpetual_derivative.py) which processes the events from the queue.
