import asyncio
import hashlib
import time
from decimal import Decimal
from typing import Any, AsyncIterable, Dict, List, Optional, Tuple

from bidict import bidict

from hummingbot.connector.constants import s_decimal_NaN
from hummingbot.connector.derivative.lighter_perpetual import (
    lighter_perpetual_constants as CONSTANTS,
    lighter_perpetual_web_utils as web_utils,
)
from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_api_order_book_data_source import (
    LighterPerpetualAPIOrderBookDataSource,
)
from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_auth import LighterPerpetualAuth
from hummingbot.connector.derivative.lighter_perpetual.lighter_perpetual_user_stream_data_source import (
    LighterPerpetualUserStreamDataSource,
)
from hummingbot.connector.derivative.position import Position
from hummingbot.connector.perpetual_derivative_py_base import PerpetualDerivativePyBase
from hummingbot.connector.trading_rule import TradingRule
from hummingbot.connector.utils import combine_to_hb_trading_pair, get_new_client_order_id
from hummingbot.core.api_throttler.data_types import RateLimit
from hummingbot.core.data_type.common import OrderType, PositionAction, PositionMode, PositionSide, TradeType
from hummingbot.core.data_type.in_flight_order import InFlightOrder, OrderUpdate, TradeUpdate
from hummingbot.core.data_type.order_book_tracker_data_source import OrderBookTrackerDataSource
from hummingbot.core.data_type.trade_fee import TokenAmount, TradeFeeBase
from hummingbot.core.data_type.user_stream_tracker_data_source import UserStreamTrackerDataSource
from hummingbot.core.utils.async_utils import safe_ensure_future, safe_gather
from hummingbot.core.utils.estimate_fee import build_trade_fee
from hummingbot.core.web_assistant.web_assistants_factory import WebAssistantsFactory

bpm_logger = None


class LighterPerpetualDerivative(PerpetualDerivativePyBase):
    """
    Main connector class for Lighter perpetual exchange.

    Lighter uses an EVM-compatible blockchain for order execution,
    requiring transaction signing via lighter-signer library.
    """
    web_utils = web_utils

    SHORT_POLL_INTERVAL = 5.0
    LONG_POLL_INTERVAL = 12.0

    def __init__(
        self,
        balance_asset_limit: Optional[Dict[str, Dict[str, Decimal]]] = None,
        rate_limits_share_pct: Decimal = Decimal("100"),
        lighter_perpetual_api_key: str = None,
        lighter_perpetual_account_index: int = 0,
        lighter_perpetual_api_key_index: int = 0,
        trading_pairs: Optional[List[str]] = None,
        trading_required: bool = True,
        domain: str = CONSTANTS.DOMAIN,
    ):
        """
        Initialize Lighter connector.

        Args:
            lighter_perpetual_api_key: Private key for signing transactions
            lighter_perpetual_account_index: Account index (0-255)
            lighter_perpetual_api_key_index: API key index (0-255)
            trading_pairs: List of trading pairs to trade
            trading_required: Whether trading is required (False for data-only mode)
            domain: Exchange domain (lighter_perpetual or lighter_perpetual_testnet)
        """
        self.lighter_perpetual_api_key = lighter_perpetual_api_key
        self.lighter_perpetual_account_index = lighter_perpetual_account_index
        self.lighter_perpetual_api_key_index = lighter_perpetual_api_key_index
        self._trading_required = trading_required
        self._trading_pairs = trading_pairs
        self._domain = domain
        self._position_mode = None
        self._last_trade_history_timestamp = None

        # Market ID mapping (symbol <-> market_id)
        self.symbol_to_market_id: Dict[str, int] = {}
        self.market_id_to_symbol: Dict[int, str] = {}

        # Nonce management
        self._nonce_lock = asyncio.Lock()
        self._current_nonce = None

        super().__init__(balance_asset_limit, rate_limits_share_pct)

    @property
    def name(self) -> str:
        """Exchange name (e.g., lighter_perpetual)."""
        return self._domain

    @property
    def authenticator(self) -> Optional[LighterPerpetualAuth]:
        """Create authenticator for signing requests."""
        if self._trading_required:
            return LighterPerpetualAuth(
                api_key=self.lighter_perpetual_api_key,
                account_index=self.lighter_perpetual_account_index,
                api_key_index=self.lighter_perpetual_api_key_index
            )
        return None

    @property
    def rate_limits_rules(self) -> List[RateLimit]:
        """Rate limiting rules."""
        return CONSTANTS.RATE_LIMITS

    @property
    def domain(self) -> str:
        """Exchange domain."""
        return self._domain

    @property
    def client_order_id_max_length(self) -> int:
        """Maximum length for client order IDs."""
        return CONSTANTS.MAX_ORDER_ID_LEN

    @property
    def client_order_id_prefix(self) -> str:
        """Prefix for client order IDs."""
        return CONSTANTS.BROKER_ID

    @property
    def trading_rules_request_path(self) -> str:
        """API path for trading rules."""
        return CONSTANTS.ORDER_BOOK_DETAILS_PATH

    @property
    def trading_pairs_request_path(self) -> str:
        """API path for trading pairs."""
        return CONSTANTS.ORDER_BOOK_DETAILS_PATH

    @property
    def check_network_request_path(self) -> str:
        """API path for network connectivity check."""
        return CONSTANTS.ORDER_BOOK_DETAILS_PATH

    @property
    def trading_pairs(self):
        """List of trading pairs."""
        return self._trading_pairs

    @property
    def is_cancel_request_in_exchange_synchronous(self) -> bool:
        """Whether cancel requests are synchronous."""
        return True

    @property
    def is_trading_required(self) -> bool:
        """Whether trading is required."""
        return self._trading_required

    @property
    def funding_fee_poll_interval(self) -> int:
        """Interval for polling funding fees (seconds)."""
        return 120

    # ============================================
    # Network and Exchange Info Methods
    # ============================================

    async def _make_network_check_request(self):
        """Test network connectivity to Lighter API."""
        await self._api_get(path_url=self.check_network_request_path)

    def supported_order_types(self) -> List[OrderType]:
        """Supported order types."""
        return [OrderType.LIMIT, OrderType.MARKET]

    def supported_position_modes(self):
        """Supported position modes (Lighter uses ONEWAY mode)."""
        return [PositionMode.ONEWAY]

    def get_buy_collateral_token(self, trading_pair: str) -> str:
        """Get collateral token for buy orders."""
        trading_rule: TradingRule = self._trading_rules[trading_pair]
        return trading_rule.buy_order_collateral_token

    def get_sell_collateral_token(self, trading_pair: str) -> str:
        """Get collateral token for sell orders."""
        trading_rule: TradingRule = self._trading_rules[trading_pair]
        return trading_rule.sell_order_collateral_token

    def _is_request_exception_related_to_time_synchronizer(self, request_exception: Exception):
        """Check if exception is related to time synchronization."""
        return False

    def _create_web_assistants_factory(self) -> WebAssistantsFactory:
        """Create web assistants factory with auth."""
        return web_utils.build_api_factory(
            throttler=self._throttler,
            auth=self._auth
        )

    # ============================================
    # Trading Rules and Pair Mapping
    # ============================================

    async def _make_trading_rules_request(self) -> Any:
        """Fetch trading rules from exchange."""
        exchange_info = await self._api_get(path_url=self.trading_rules_request_path)
        return exchange_info

    async def _make_trading_pairs_request(self) -> Any:
        """Fetch trading pairs from exchange."""
        exchange_info = await self._api_get(path_url=self.trading_pairs_request_path)
        return exchange_info

    async def _update_trading_rules(self):
        """
        Update trading rules from Lighter API.

        Fetches market details including:
        - Market IDs
        - Size/price decimals
        - Min order sizes
        - Collateral tokens
        """
        exchange_info = await self._api_get(path_url=self.trading_rules_request_path)
        trading_rules_list = await self._format_trading_rules(exchange_info)
        self._trading_rules.clear()
        for trading_rule in trading_rules_list:
            self._trading_rules[trading_rule.trading_pair] = trading_rule
        self._initialize_trading_pair_symbols_from_exchange_info(exchange_info=exchange_info)

    async def _initialize_trading_pair_symbol_map(self):
        """Initialize trading pair symbol mapping."""
        try:
            exchange_info = await self._api_get(path_url=self.trading_pairs_request_path)
            self._initialize_trading_pair_symbols_from_exchange_info(exchange_info=exchange_info)
        except Exception:
            self.logger().exception("Error requesting exchange info.")

    async def _format_trading_rules(self, exchange_info_dict: Dict) -> List[TradingRule]:
        """
        Format trading rules from Lighter API response.

        Args:
            exchange_info_dict: Response from /api/v1/orderBookDetails

        Returns:
            List of TradingRule objects
        """
        return_val: list = []

        # Extract market details from envelope (Lighter wraps response in {"code": 200, "order_book_details": [...]})
        markets = exchange_info_dict.get('order_book_details', [])

        for market in markets:
            try:
                market_id = market.get("market_id")
                symbol = market.get("symbol")  # e.g., "BTC_USDC"

                # Convert to Hummingbot format (BTC-USDC -> BTC-USD)
                base, quote = symbol.split("_")
                ex_symbol = f"{base}-{CONSTANTS.QUOTE_ASSET}"
                trading_pair = await self.trading_pair_associated_to_exchange_symbol(symbol=ex_symbol)

                # Store market ID mapping
                self.symbol_to_market_id[trading_pair] = market_id
                self.market_id_to_symbol[market_id] = trading_pair

                # Get precision from szDecimals
                sz_decimals = market.get("szDecimals", 3)
                step_size = Decimal(str(10 ** -sz_decimals))

                # Infer price decimals from markPx
                mark_px = market.get("markPx", "50000.0")
                if "." in mark_px:
                    price_decimals = len(mark_px.split('.')[1])
                else:
                    price_decimals = 0
                price_size = Decimal(str(10 ** -price_decimals))

                # Min order size (use step_size as default)
                min_order_size = step_size

                collateral_token = CONSTANTS.QUOTE_ASSET

                return_val.append(
                    TradingRule(
                        trading_pair,
                        min_base_amount_increment=step_size,
                        min_price_increment=price_size,
                        min_order_size=min_order_size,
                        buy_order_collateral_token=collateral_token,
                        sell_order_collateral_token=collateral_token,
                    )
                )
            except Exception:
                self.logger().error(f"Error parsing trading pair rule {market}. Skipping.", exc_info=True)

        return return_val

    def _initialize_trading_pair_symbols_from_exchange_info(self, exchange_info: Dict):
        """Build bidirectional mapping of exchange symbols to trading pairs."""
        mapping = bidict()

        for market in exchange_info:
            try:
                symbol = market.get("symbol")  # e.g., "BTC_USDC"
                base, quote = symbol.split("_")

                # Lighter uses USDC but we map to USD for Hummingbot
                exchange_symbol = f"{base}-{CONSTANTS.QUOTE_ASSET}"
                trading_pair = combine_to_hb_trading_pair(base, CONSTANTS.QUOTE_ASSET)

                if trading_pair in mapping.inverse:
                    # Handle duplicates
                    self._resolve_trading_pair_symbols_duplicate(mapping, exchange_symbol, base, CONSTANTS.QUOTE_ASSET)
                else:
                    mapping[exchange_symbol] = trading_pair
            except Exception:
                self.logger().error(f"Error processing symbol {market}. Skipping.", exc_info=True)

        self._set_trading_pair_symbol_map(mapping)

    def _resolve_trading_pair_symbols_duplicate(self, mapping: bidict, new_exchange_symbol: str, base: str, quote: str):
        """Resolve name conflicts in trading pair symbols."""
        expected_exchange_symbol = f"{base}{quote}"
        trading_pair = combine_to_hb_trading_pair(base, quote)
        current_exchange_symbol = mapping.inverse[trading_pair]

        if current_exchange_symbol == expected_exchange_symbol:
            pass
        elif new_exchange_symbol == expected_exchange_symbol:
            mapping.pop(current_exchange_symbol)
            mapping[new_exchange_symbol] = trading_pair
        else:
            self.logger().error(
                f"Could not resolve exchange symbols {new_exchange_symbol} and {current_exchange_symbol}")
            mapping.pop(current_exchange_symbol)

    # ============================================
    # Order Placement
    # ============================================

    def buy(self,
            trading_pair: str,
            amount: Decimal,
            order_type=OrderType.LIMIT,
            price: Decimal = s_decimal_NaN,
            **kwargs) -> str:
        """
        Create buy order.

        Args:
            trading_pair: Trading pair (e.g., BTC-USD)
            amount: Order amount in base asset
            order_type: LIMIT or MARKET
            price: Limit price (or reference for market orders)

        Returns:
            Client order ID
        """
        order_id = get_new_client_order_id(
            is_buy=True,
            trading_pair=trading_pair,
            hbot_order_id_prefix=self.client_order_id_prefix,
            max_id_len=self.client_order_id_max_length
        )

        # Generate hex order ID for Lighter
        md5 = hashlib.md5()
        md5.update(order_id.encode('utf-8'))
        hex_order_id = f"0x{md5.hexdigest()}"

        # For market orders, add slippage to price
        if order_type is OrderType.MARKET:
            reference_price = self.get_mid_price(trading_pair) if price.is_nan() else price
            price = self.quantize_order_price(trading_pair, reference_price * Decimal(1 + CONSTANTS.MARKET_ORDER_SLIPPAGE))

        safe_ensure_future(self._create_order(
            trade_type=TradeType.BUY,
            order_id=hex_order_id,
            trading_pair=trading_pair,
            amount=amount,
            order_type=order_type,
            price=price,
            **kwargs))

        return hex_order_id

    def sell(self,
             trading_pair: str,
             amount: Decimal,
             order_type: OrderType = OrderType.LIMIT,
             price: Decimal = s_decimal_NaN,
             **kwargs) -> str:
        """
        Create sell order.

        Args:
            trading_pair: Trading pair (e.g., BTC-USD)
            amount: Order amount in base asset
            order_type: LIMIT or MARKET
            price: Limit price (or reference for market orders)

        Returns:
            Client order ID
        """
        order_id = get_new_client_order_id(
            is_buy=False,
            trading_pair=trading_pair,
            hbot_order_id_prefix=self.client_order_id_prefix,
            max_id_len=self.client_order_id_max_length
        )

        # Generate hex order ID for Lighter
        md5 = hashlib.md5()
        md5.update(order_id.encode('utf-8'))
        hex_order_id = f"0x{md5.hexdigest()}"

        # For market orders, subtract slippage from price
        if order_type is OrderType.MARKET:
            reference_price = self.get_mid_price(trading_pair) if price.is_nan() else price
            price = self.quantize_order_price(trading_pair, reference_price * Decimal(1 - CONSTANTS.MARKET_ORDER_SLIPPAGE))

        safe_ensure_future(self._create_order(
            trade_type=TradeType.SELL,
            order_id=hex_order_id,
            trading_pair=trading_pair,
            amount=amount,
            order_type=order_type,
            price=price,
            **kwargs))

        return hex_order_id

    async def _place_order(
        self,
        order_id: str,
        trading_pair: str,
        amount: Decimal,
        trade_type: TradeType,
        order_type: OrderType,
        price: Decimal,
        position_action: PositionAction = PositionAction.NIL,
        **kwargs,
    ) -> Tuple[str, float]:
        """
        Place order on Lighter exchange.

        Flow:
        1. Get market ID from trading pair
        2. Get nonce from API or local cache
        3. Build order transaction
        4. Sign transaction with auth
        5. Send to /api/v1/sendTx

        Args:
            order_id: Client order ID (hex string)
            trading_pair: Trading pair
            amount: Order amount
            trade_type: BUY or SELL
            order_type: LIMIT or MARKET
            price: Order price
            position_action: OPEN, CLOSE, or NIL

        Returns:
            Tuple of (tx_hash, timestamp)
        """
        # Get market ID
        market_id = self.symbol_to_market_id.get(trading_pair)
        if market_id is None:
            raise ValueError(f"Unknown trading pair: {trading_pair}")

        # Get nonce
        nonce = await self._get_next_nonce()

        # Build order parameters for Lighter SDK
        order_params = {
            "market_index": market_id,
            "client_order_index": int(order_id, 16) % (2**32),  # Convert hex to uint32
            "base_amount": int(amount * Decimal(10 ** 18)),  # Convert to wei (18 decimals)
            "price": int(price * Decimal(10 ** 6)),  # Convert to 6 decimals
            "is_ask": trade_type == TradeType.SELL,
            "type": 1 if order_type == OrderType.LIMIT else 0,  # 1=LIMIT, 0=MARKET
            "time_in_force": 0,  # 0=GTC
            "reduce_only": position_action == PositionAction.CLOSE,
            "trigger_price": 0,
            "order_expiry": 0
        }

        # Sign transaction using auth
        signed_tx = await self._auth.sign_create_order(order_params, nonce)

        # Send transaction
        response = await self._api_post(
            path_url=CONSTANTS.SEND_TX_PATH,
            data={"tx": signed_tx},
            is_auth_required=False  # Already signed
        )

        if response.get("status") == "error":
            raise IOError(f"Error submitting order {order_id}: {response.get('message')}")

        tx_hash = response.get("tx_hash")
        return (tx_hash, time.time())

    async def _place_cancel(self, order_id: str, tracked_order: InFlightOrder):
        """
        Cancel order on Lighter.

        Args:
            order_id: Client order ID
            tracked_order: Tracked order object

        Returns:
            True if canceled successfully
        """
        # Get market ID
        market_id = self.symbol_to_market_id.get(tracked_order.trading_pair)
        if market_id is None:
            self.logger().error(f"Unknown trading pair: {tracked_order.trading_pair}")
            return False

        # Get nonce
        nonce = await self._get_next_nonce()

        # Build cancel parameters
        cancel_params = {
            "market_index": market_id,
            "client_order_index": int(order_id, 16) % (2**32),
        }

        # Sign cancel transaction
        signed_tx = await self._auth.sign_cancel_order(cancel_params, nonce)

        # Send cancel
        response = await self._api_post(
            path_url=CONSTANTS.SEND_TX_PATH,
            data={"tx": signed_tx},
            is_auth_required=False
        )

        if response.get("status") == "error":
            error_msg = response.get("message", "")
            if "not found" in error_msg.lower() or "does not exist" in error_msg.lower():
                self.logger().debug(f"Order {order_id} does not exist. No cancelation needed.")
                await self._order_tracker.process_order_not_found(order_id)
                raise IOError(error_msg)
            else:
                raise IOError(f"Error canceling order {order_id}: {error_msg}")

        return True

    async def _get_next_nonce(self) -> int:
        """
        Get next nonce for transaction.

        Uses hybrid approach:
        - First call: fetch from API
        - Subsequent calls: increment local nonce
        - On error: refresh from API
        """
        async with self._nonce_lock:
            if self._current_nonce is None:
                # Fetch from API
                response = await self._api_get(
                    path_url=f"{CONSTANTS.NEXT_NONCE_PATH}?accountIndex={self.lighter_perpetual_account_index}"
                )
                self._current_nonce = response.get("nonce", 0)
            else:
                # Increment local nonce
                self._current_nonce += 1

            return self._current_nonce

    def quantize_order_price(self, trading_pair: str, price: Decimal) -> Decimal:
        """Quantize order price to exchange precision."""
        d_price = Decimal(round(float(f"{price:.5g}"), 6))
        return d_price

    # ============================================
    # Balance and Position Tracking
    # ============================================

    async def _update_balances(self):
        """Update account balances from Lighter API."""
        account_info = await self._api_get(
            path_url=f"{CONSTANTS.ACCOUNT_INFO_PATH}?by=index&value={self.lighter_perpetual_account_index}"
        )

        quote = CONSTANTS.QUOTE_ASSET

        # Lighter returns balance info in account response (envelope includes fields directly)
        # Use "collateral" for total balance (or "total_asset_value" for total value including unrealized PnL)
        total_balance = Decimal(account_info.get("collateral", "0"))
        available_balance = Decimal(account_info.get("available_balance", "0"))

        self._account_balances[quote] = total_balance
        self._account_available_balances[quote] = available_balance

    async def _update_positions(self):
        """Update positions from Lighter API."""
        account_info = await self._api_get(
            path_url=f"{CONSTANTS.ACCOUNT_INFO_PATH}?by=index&value={self.lighter_perpetual_account_index}"
        )

        positions = account_info.get("positions", [])

        for position in positions:
            market_id = position.get("market_id")
            trading_pair = self.market_id_to_symbol.get(market_id)

            if trading_pair is None:
                continue

            # Lighter uses sign for position side: positive = long, negative = short
            size_with_sign = Decimal(position.get("sign", "0"))

            if size_with_sign == 0:
                # No position, remove if exists
                for side in [PositionSide.LONG, PositionSide.SHORT]:
                    pos_key = self._perpetual_trading.position_key(trading_pair, side)
                    self._perpetual_trading.remove_position(pos_key)
                continue

            position_side = PositionSide.LONG if size_with_sign > 0 else PositionSide.SHORT
            amount = abs(size_with_sign)
            unrealized_pnl = Decimal(position.get("unrealizedPnl", "0"))
            entry_price = Decimal(position.get("entry_price", "0"))
            leverage = Decimal(position.get("leverage", "1"))

            pos_key = self._perpetual_trading.position_key(trading_pair, position_side)

            _position = Position(
                trading_pair=trading_pair,
                position_side=position_side,
                unrealized_pnl=unrealized_pnl,
                entry_price=entry_price,
                amount=amount,
                leverage=leverage
            )

            self._perpetual_trading.set_position(pos_key, _position)

        # Clear positions not in response
        if not positions:
            keys = list(self._perpetual_trading.account_positions.keys())
            for key in keys:
                self._perpetual_trading.remove_position(key)

    # ============================================
    # Order Status Updates
    # ============================================

    async def _status_polling_loop_fetch_updates(self):
        """Polling loop for order, balance, and position updates."""
        await safe_gather(
            self._update_trade_history(),
            self._update_order_status(),
            self._update_balances(),
            self._update_positions(),
        )

    async def _update_order_status(self):
        """Update order status from active orders endpoint."""
        await self._update_orders()

    async def _update_lost_orders_status(self):
        """Update status of lost orders."""
        await self._update_lost_orders()

    async def _update_orders(self):
        """Fetch active orders from Lighter."""
        if not self._trading_pairs:
            return

        for trading_pair in self._trading_pairs:
            market_id = self.symbol_to_market_id.get(trading_pair)
            if market_id is None:
                continue

            try:
                response = await self._api_get(
                    path_url=f"{CONSTANTS.ACCOUNT_ACTIVE_ORDERS_PATH}?account_index={self.lighter_perpetual_account_index}&market_id={market_id}"
                )

                active_orders = response.get("orders", [])

                for order in active_orders:
                    self._process_order_update_message(order)

            except Exception as e:
                self.logger().error(f"Error updating orders for {trading_pair}: {e}", exc_info=True)

    async def _update_lost_orders(self):
        """Check status of orders that may have been lost."""
        # Similar to _update_orders but checks inactive orders
        pass

    async def _update_trade_history(self):
        """Update trade history from Lighter."""
        # Poll recent trades
        pass

    # ============================================
    # Message Processing (from WebSocket)
    # ============================================

    def _process_order_message(self, order_msg: Dict[str, Any]):
        """
        Process order update from WebSocket user stream.

        Lighter WebSocket message format (from account_all channel):
        {
            "type": "update/account_all",
            "data": {
                "orders": [...],  # Active orders
                "fills": [...],   # Recent fills
                "positions": [...] # Positions
            }
        }
        """
        self._process_order_update_message(order_msg)

    def _process_order_update_message(self, order_data: Dict[str, Any]):
        """
        Process single order update.

        Args:
            order_data: Order data from API or WebSocket
        """
        client_order_id = str(order_data.get("client_order_index", ""))
        if not client_order_id:
            return

        # Convert to hex format
        client_order_id_hex = f"0x{int(client_order_id):032x}"

        tracked_order = self._order_tracker.all_updatable_orders.get(client_order_id_hex)
        if not tracked_order:
            return

        # Update exchange order ID (transaction hash)
        tx_hash = order_data.get("tx_hash", "")
        if tx_hash:
            tracked_order.update_exchange_order_id(tx_hash)

        # Map Lighter status to Hummingbot OrderState
        lighter_status = order_data.get("status", "")
        hb_state = CONSTANTS.ORDER_STATE.get(lighter_status)

        if hb_state is None:
            self.logger().warning(f"Unknown order status: {lighter_status}")
            return

        # Create order update
        order_update: OrderUpdate = OrderUpdate(
            trading_pair=tracked_order.trading_pair,
            update_timestamp=order_data.get("timestamp", time.time()),
            new_state=hb_state,
            client_order_id=client_order_id_hex,
            exchange_order_id=tx_hash,
        )

        self._order_tracker.process_order_update(order_update=order_update)

    def _process_trade_message(self, trade_msg: Dict[str, Any]):
        """
        Process trade fill from WebSocket.

        Args:
            trade_msg: Fill data from WebSocket
        """
        client_order_id = str(trade_msg.get("client_order_index", ""))
        if not client_order_id:
            return

        client_order_id_hex = f"0x{int(client_order_id):032x}"

        tracked_order = self._order_tracker.all_fillable_orders.get(client_order_id_hex)
        if not tracked_order:
            return

        # Extract fill data
        fill_price = Decimal(trade_msg.get("price", "0"))
        fill_size = Decimal(trade_msg.get("size", "0"))
        fee_amount = Decimal(trade_msg.get("fee", "0"))

        # Create trade update
        trade_update = TradeUpdate(
            trade_id=str(trade_msg.get("fill_id", "")),
            client_order_id=client_order_id_hex,
            exchange_order_id=trade_msg.get("tx_hash", ""),
            trading_pair=tracked_order.trading_pair,
            fill_timestamp=trade_msg.get("timestamp", time.time()),
            fill_price=fill_price,
            fill_base_amount=fill_size,
            fill_quote_amount=fill_price * fill_size,
            fee=TradeFeeBase(
                fee_amount=fee_amount,
                fee_asset=CONSTANTS.QUOTE_ASSET
            )
        )

        self._order_tracker.process_trade_update(trade_update)

    # ============================================
    # Data Sources
    # ============================================

    def _create_order_book_data_source(self) -> OrderBookTrackerDataSource:
        """Create order book data source."""
        return LighterPerpetualAPIOrderBookDataSource(
            trading_pairs=self._trading_pairs,
            connector=self,
            api_factory=self._web_assistants_factory,
            domain=self.domain,
        )

    def _create_user_stream_data_source(self) -> UserStreamTrackerDataSource:
        """Create user stream data source."""
        return LighterPerpetualUserStreamDataSource(
            auth=self._auth,
            trading_pairs=self._trading_pairs,
            connector=self,
            api_factory=self._web_assistants_factory,
            domain=self.domain,
            account_index=self.lighter_perpetual_account_index,
        )

    # ============================================
    # Fee Calculation
    # ============================================

    def _get_fee(self,
                 base_currency: str,
                 quote_currency: str,
                 order_type: OrderType,
                 order_side: TradeType,
                 position_action: PositionAction,
                 amount: Decimal,
                 price: Decimal = s_decimal_NaN,
                 is_maker: Optional[bool] = None) -> TradeFeeBase:
        """Calculate trading fee."""
        is_maker = is_maker or False
        fee = build_trade_fee(
            self.name,
            is_maker,
            base_currency=base_currency,
            quote_currency=quote_currency,
            order_type=order_type,
            order_side=order_side,
            amount=amount,
            price=price,
        )
        return fee

    async def _update_trading_fees(self):
        """Update fee information (if dynamic)."""
        pass

    # ============================================
    # Error Handling
    # ============================================

    def _is_order_not_found_during_status_update_error(self, status_update_exception: Exception) -> bool:
        """Check if error indicates order not found."""
        return "not found" in str(status_update_exception).lower()

    def _is_order_not_found_during_cancelation_error(self, cancelation_exception: Exception) -> bool:
        """Check if error indicates order not found during cancelation."""
        return "not found" in str(cancelation_exception).lower() or "does not exist" in str(cancelation_exception).lower()

    # ============================================
    # Price Info
    # ============================================

    async def _get_last_traded_price(self, trading_pair: str) -> float:
        """Get last traded price from order book details."""
        market_id = self.symbol_to_market_id.get(trading_pair)
        if market_id is None:
            return 0.0

        response = await self._api_get(path_url=self.trading_rules_request_path)

        for market in response:
            if market.get("market_id") == market_id:
                return float(market.get("markPx", "0"))

        return 0.0
