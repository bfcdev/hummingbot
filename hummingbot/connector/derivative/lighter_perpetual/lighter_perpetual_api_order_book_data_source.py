import asyncio
import time
from collections import defaultdict
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Mapping, Optional

import hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_constants as CONSTANTS
import hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_web_utils as web_utils
from hummingbot.core.data_type.common import TradeType
from hummingbot.core.data_type.funding_info import FundingInfo, FundingInfoUpdate
from hummingbot.core.data_type.order_book_message import OrderBookMessage, OrderBookMessageType
from hummingbot.core.data_type.perpetual_api_order_book_data_source import PerpetualAPIOrderBookDataSource
from hummingbot.core.web_assistant.connections.data_types import WSJSONRequest
from hummingbot.core.web_assistant.web_assistants_factory import WebAssistantsFactory
from hummingbot.core.web_assistant.ws_assistant import WSAssistant
from hummingbot.logger import HummingbotLogger

if TYPE_CHECKING:
    from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_derivative import (
        LighterPerpetualDerivative,
    )


class LighterPerpetualAPIOrderBookDataSource(PerpetualAPIOrderBookDataSource):
    _lpobds_logger: Optional[HummingbotLogger] = None
    _trading_pair_symbol_map: Dict[str, Mapping[str, str]] = {}
    _mapping_initialization_lock = asyncio.Lock()

    def __init__(
            self,
            trading_pairs: List[str],
            connector: 'LighterPerpetualDerivative',
            api_factory: WebAssistantsFactory,
            domain: str = CONSTANTS.DOMAIN
    ):
        super().__init__(trading_pairs)
        self._connector = connector
        self._api_factory = api_factory
        self._domain = domain
        self._trading_pairs: List[str] = trading_pairs
        self._message_queue: Dict[str, asyncio.Queue] = defaultdict(asyncio.Queue)
        self._snapshot_messages_queue_key = "order_book_snapshot"

    async def get_last_traded_prices(self,
                                     trading_pairs: List[str],
                                     domain: Optional[str] = None) -> Dict[str, float]:
        return await self._connector.get_last_traded_prices(trading_pairs=trading_pairs)

    async def get_funding_info(self, trading_pair: str) -> FundingInfo:
        """
        Fetch current funding rate, mark price, and index price for a trading pair.

        Uses:
        - /api/v1/fundings?market_id=X&resolution=1h&count_back=1 for funding rate
        - /api/v1/orderBookDetails?market_id=X for mark and index prices

        Args:
            trading_pair: Trading pair in Hummingbot format (e.g., "BTC-USD")

        Returns:
            FundingInfo with rate, mark_price, index_price, and next_funding_timestamp
        """
        # Get market ID for this trading pair
        market_id = await self._get_market_id(trading_pair)

        # Fetch funding rate from /api/v1/fundings
        funding_response = await self._request_funding_rate(market_id)

        # Fetch mark and index prices from /api/v1/orderBookDetails
        prices_response = await self._request_order_book_details(market_id)

        # Parse the responses
        funding_info = FundingInfo(
            trading_pair=trading_pair,
            index_price=Decimal(str(prices_response.get('index_price', 0))),
            mark_price=Decimal(str(prices_response.get('mark_price', 0))),
            next_funding_utc_timestamp=self._next_funding_time(),
            rate=self._parse_funding_rate(funding_response),
        )
        return funding_info

    async def listen_for_funding_info(self, output: asyncio.Queue):
        """
        Periodically fetch funding info and emit updates.

        Polls funding rates every FUNDING_RATE_UPDATE_INTERNAL_SECOND (60s).
        """
        while True:
            try:
                for trading_pair in self._trading_pairs:
                    funding_info = await self.get_funding_info(trading_pair)
                    funding_info_update = FundingInfoUpdate(
                        trading_pair=trading_pair,
                        index_price=funding_info.index_price,
                        mark_price=funding_info.mark_price,
                        next_funding_utc_timestamp=funding_info.next_funding_utc_timestamp,
                        rate=funding_info.rate,
                    )
                    output.put_nowait(funding_info_update)
                await self._sleep(CONSTANTS.FUNDING_RATE_UPDATE_INTERNAL_SECOND)
            except asyncio.CancelledError:
                raise
            except Exception:
                self.logger().exception("Unexpected error when processing public funding info updates from exchange")
                await self._sleep(CONSTANTS.FUNDING_RATE_UPDATE_INTERNAL_SECOND)

    async def _request_order_book_snapshot(self, trading_pair: str) -> Dict[str, Any]:
        """
        Fetch order book snapshot from REST API.

        Uses: GET /api/v1/orderBookOrders?market_id=X&limit=100

        Returns:
            Response with bids/asks arrays
        """
        market_id = await self._get_market_id(trading_pair)
        params = {
            "market_id": market_id,
            "limit": 100  # Max depth to fetch (1-250)
        }

        data = await self._connector._api_get(
            path_url=CONSTANTS.SNAPSHOT_REST_URL,
            params=params
        )
        return data

    async def _order_book_snapshot(self, trading_pair: str) -> OrderBookMessage:
        """
        Transform order book snapshot response to OrderBookMessage.

        Lighter response format:
        {
            "bids": [{"price": "50000.5", "size": "1.5"}, ...],
            "asks": [{"price": "50010.0", "size": "2.0"}, ...],
            "timestamp": 1234567890
        }
        """
        snapshot_response: Dict[str, Any] = await self._request_order_book_snapshot(trading_pair)
        snapshot_response.update({"trading_pair": trading_pair})

        # Use timestamp from response or current time
        timestamp = snapshot_response.get('timestamp', int(time.time() * 1000))

        snapshot_msg: OrderBookMessage = OrderBookMessage(
            OrderBookMessageType.SNAPSHOT,
            {
                "trading_pair": trading_pair,
                "update_id": timestamp,
                "bids": [[float(bid['price']), float(bid['size'])] for bid in snapshot_response.get('bids', [])],
                "asks": [[float(ask['price']), float(ask['size'])] for ask in snapshot_response.get('asks', [])],
            },
            timestamp=timestamp
        )
        return snapshot_msg

    async def _connected_websocket_assistant(self) -> WSAssistant:
        """
        Create and connect WebSocket assistant.

        Connects to: wss://mainnet.zklighter.elliot.ai/ws
        """
        url = f"{web_utils.wss_url(self._domain)}"
        ws: WSAssistant = await self._api_factory.get_ws_assistant()
        await ws.connect(ws_url=url, ping_timeout=30)
        return ws

    async def _subscribe_channels(self, ws: WSAssistant):
        """
        Subscribe to WebSocket channels for order books and trades.

        TODO: Verify actual Lighter WebSocket subscription format.
        May need to be adjusted based on actual API behavior.
        """
        try:
            for trading_pair in self._trading_pairs:
                market_id = await self._get_market_id(trading_pair)

                # Subscribe to trades
                trades_payload = {
                    "method": "subscribe",
                    "subscription": {
                        "type": CONSTANTS.TRADES_ENDPOINT_NAME,
                        "market_id": market_id,
                    }
                }
                subscribe_trade_request: WSJSONRequest = WSJSONRequest(payload=trades_payload)

                # Subscribe to order book updates
                order_book_payload = {
                    "method": "subscribe",
                    "subscription": {
                        "type": CONSTANTS.DEPTH_ENDPOINT_NAME,
                        "market_id": market_id,
                    }
                }
                subscribe_orderbook_request: WSJSONRequest = WSJSONRequest(payload=order_book_payload)

                await ws.send(subscribe_trade_request)
                await ws.send(subscribe_orderbook_request)

                self.logger().info(f"Subscribed to public order book and trade channels for {trading_pair}...")
        except asyncio.CancelledError:
            raise
        except Exception:
            self.logger().error("Unexpected error occurred subscribing to order book data streams.")
            raise

    def _channel_originating_message(self, event_message: Dict[str, Any]) -> str:
        """
        Identify which channel a WebSocket message belongs to.

        TODO: Verify actual Lighter WebSocket message format.
        """
        channel = ""
        if "result" not in event_message:
            stream_name = event_message.get("channel", "")
            if "orderbook" in stream_name.lower() or "l2book" in stream_name.lower():
                channel = self._snapshot_messages_queue_key
            elif "trades" in stream_name.lower():
                channel = self._trade_messages_queue_key
        return channel

    async def _parse_order_book_diff_message(self, raw_message: Dict[str, Any], message_queue: asyncio.Queue):
        """
        Parse WebSocket order book update (diff) message.

        TODO: Adjust based on actual Lighter WebSocket message format.
        """
        data = raw_message.get("data", {})
        timestamp = data.get("timestamp", time.time() * 1000) / 1000.0

        # Extract market_id and convert to trading_pair
        market_id = data.get("market_id")
        trading_pair = await self._get_trading_pair_from_market_id(market_id)

        order_book_message: OrderBookMessage = OrderBookMessage(
            OrderBookMessageType.DIFF,
            {
                "trading_pair": trading_pair,
                "update_id": data.get("timestamp", int(time.time() * 1000)),
                "bids": [[float(bid['price']), float(bid['size'])] for bid in data.get('bids', [])],
                "asks": [[float(ask['price']), float(ask['size'])] for ask in data.get('asks', [])],
            },
            timestamp=timestamp
        )
        message_queue.put_nowait(order_book_message)

    async def _parse_order_book_snapshot_message(self, raw_message: Dict[str, Any], message_queue: asyncio.Queue):
        """
        Parse WebSocket order book snapshot message.

        TODO: Adjust based on actual Lighter WebSocket message format.
        """
        data = raw_message.get("data", {})
        timestamp = data.get("timestamp", time.time() * 1000) / 1000.0

        # Extract market_id and convert to trading_pair
        market_id = data.get("market_id")
        trading_pair = await self._get_trading_pair_from_market_id(market_id)

        order_book_message: OrderBookMessage = OrderBookMessage(
            OrderBookMessageType.SNAPSHOT,
            {
                "trading_pair": trading_pair,
                "update_id": data.get("timestamp", int(time.time() * 1000)),
                "bids": [[float(bid['price']), float(bid['size'])] for bid in data.get('bids', [])],
                "asks": [[float(ask['price']), float(ask['size'])] for ask in data.get('asks', [])],
            },
            timestamp=timestamp
        )
        message_queue.put_nowait(order_book_message)

    async def _parse_trade_message(self, raw_message: Dict[str, Any], message_queue: asyncio.Queue):
        """
        Parse WebSocket trade message.

        TODO: Adjust based on actual Lighter WebSocket trade message format.
        """
        data = raw_message.get("data", {})
        trades = data if isinstance(data, list) else [data]

        for trade_data in trades:
            market_id = trade_data.get("market_id")
            trading_pair = await self._get_trading_pair_from_market_id(market_id)

            # Determine trade type (buy/sell from taker's perspective)
            side = trade_data.get("side", "").lower()
            trade_type = TradeType.SELL if side == "sell" else TradeType.BUY

            trade_message: OrderBookMessage = OrderBookMessage(
                OrderBookMessageType.TRADE,
                {
                    "trading_pair": trading_pair,
                    "trade_type": float(trade_type.value),
                    "trade_id": trade_data.get("id", trade_data.get("trade_id", "")),
                    "price": float(trade_data.get("price", 0)),
                    "amount": float(trade_data.get("size", trade_data.get("amount", 0)))
                },
                timestamp=trade_data.get("timestamp", time.time() * 1000) / 1000.0
            )
            message_queue.put_nowait(trade_message)

    async def _parse_funding_info_message(self, raw_message: Dict[str, Any], message_queue: asyncio.Queue):
        """
        Parse WebSocket funding info message.

        Note: Lighter may not send funding info via WebSocket.
        Funding rates are polled via listen_for_funding_info() instead.
        """
        pass

    async def _request_funding_rate(self, market_id: int) -> Dict[str, Any]:
        """
        Fetch current funding rate from REST API.

        Uses: GET /api/v1/fundings

        Returns most recent funding rate data.
        """
        params = {
            "market_id": market_id,
            "resolution": "1h",
            "start_timestamp": 0,  # From beginning (required by Lighter API)
            "end_timestamp": 5000000000000,  # Far future timestamp (required by Lighter API)
            "count_back": 1  # Only need most recent
        }

        data = await self._connector._api_get(
            path_url=CONSTANTS.GET_LAST_FUNDING_RATE_PATH_URL,
            params=params
        )
        return data

    async def _request_order_book_details(self, market_id: int) -> Dict[str, Any]:
        """
        Fetch order book details including mark and index prices.

        Uses: GET /api/v1/orderBookDetails?market_id=X

        Returns mark_price and index_price.
        """
        params = {"market_id": market_id}

        data = await self._connector._api_get(
            path_url=CONSTANTS.ORDER_BOOK_DETAILS_PATH,
            params=params
        )

        # Extract from envelope: {"code": 200, "order_book_details": [{...}]}
        markets = data.get('order_book_details', [])
        if markets and len(markets) > 0:
            return markets[0]  # Return first market detail
        else:
            return {}

    def _parse_funding_rate(self, funding_response: Dict[str, Any]) -> Decimal:
        """
        Extract funding rate from API response.

        Lighter response format (example):
        {
            "fundings": [
                {
                    "timestamp": 1234567890,
                    "rate": "0.0005",
                    "value": "123.45"
                }
            ]
        }

        Returns the rate as a Decimal.
        """
        fundings = funding_response.get("fundings", [])
        if fundings and len(fundings) > 0:
            rate = fundings[0].get("rate", "0")
            return Decimal(str(rate))
        return Decimal("0")

    def _next_funding_time(self) -> int:
        """
        Calculate next funding timestamp.

        Lighter uses hourly funding (3600 seconds).
        Returns Unix timestamp of next funding settlement.
        """
        return int(((time.time() // 3600) + 1) * 3600)

    async def _get_market_id(self, trading_pair: str) -> int:
        """
        Convert Hummingbot trading pair to Lighter market ID.

        Uses the mapping built by the main connector in _format_trading_rules().
        """
        return self._connector.symbol_to_market_id.get(trading_pair, 0)

    async def _get_trading_pair_from_market_id(self, market_id: int) -> str:
        """
        Convert Lighter market ID to Hummingbot trading pair.

        Uses the reverse mapping built by the main connector in _format_trading_rules().
        """
        return self._connector.market_id_to_symbol.get(market_id, "")
