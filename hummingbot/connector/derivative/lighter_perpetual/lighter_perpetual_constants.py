from hummingbot.core.api_throttler.data_types import LinkedLimitWeightPair, RateLimit
from hummingbot.core.data_type.in_flight_order import OrderState

EXCHANGE_NAME = "lighter_perpetual"
BROKER_ID = "HBOT"
MAX_ORDER_ID_LEN = None

# 5% slippage buffer for market orders
MARKET_ORDER_SLIPPAGE = 0.05

DOMAIN = EXCHANGE_NAME
TESTNET_DOMAIN = "lighter_perpetual_testnet"

# Base URLs
PERPETUAL_BASE_URL = "https://mainnet.zklighter.elliot.ai"
TESTNET_BASE_URL = "https://testnet.zklighter.elliot.ai"  # TBD - verify testnet URL

# WebSocket URLs
# TODO: Verify WebSocket URL format - may need /ws suffix or different port
PERPETUAL_WS_URL = "wss://mainnet.zklighter.elliot.ai/ws"
TESTNET_WS_URL = "wss://testnet.zklighter.elliot.ai/ws"

# Funding rate polling interval (60 seconds)
FUNDING_RATE_UPDATE_INTERNAL_SECOND = 60

# TODO: Verify if Lighter uses USD or USDT for quote currency
CURRENCY = "USD"
QUOTE_ASSET = CURRENCY  # Alias for consistency

# URL aliases for web_utils
REST_URL = PERPETUAL_BASE_URL
WSS_URL = PERPETUAL_WS_URL

# API Endpoints (Lighter v1 API)
# Public endpoints
ORDER_BOOK_PATH = "/api/v1/orderBooks"  # Returns metadata only
ORDER_BOOK_ORDERS_PATH = "/api/v1/orderBookOrders"  # Returns actual bids/asks
ORDER_BOOK_DETAILS_PATH = "/api/v1/orderBookDetails"
FUNDINGS_PATH = "/api/v1/fundings"
CANDLESTICKS_PATH = "/api/v1/candles"
RECENT_TRADES_PATH = "/api/v1/recentTrades"
TRADES_PATH = "/api/v1/trades"
EXCHANGE_STATS_PATH = "/api/v1/exchangeStats"

# Private endpoints
ACCOUNT_INFO_PATH = "/api/v1/account"
NEXT_NONCE_PATH = "/api/v1/nextNonce"
SEND_TX_PATH = "/api/v1/sendTx"
SEND_TX_BATCH_PATH = "/api/v1/sendTxBatch"
ACCOUNT_TXS_PATH = "/api/v1/accountTxs"
ACCOUNT_ACTIVE_ORDERS_PATH = "/api/v1/accountActiveOrders"
ACCOUNT_INACTIVE_ORDERS_PATH = "/api/v1/accountInactiveOrders"
ACCOUNT_LIMITS_PATH = "/api/v1/accountLimits"
POSITION_FUNDING_PATH = "/api/v1/positionFunding"

# Unified endpoint paths for compatibility
EXCHANGE_INFO_URL = ORDER_BOOK_DETAILS_PATH
SNAPSHOT_REST_URL = ORDER_BOOK_ORDERS_PATH  # Changed from ORDER_BOOK_PATH to get actual depth data
TICKER_PRICE_CHANGE_URL = ORDER_BOOK_DETAILS_PATH
CREATE_ORDER_URL = SEND_TX_PATH
CANCEL_ORDER_URL = SEND_TX_PATH
ACCOUNT_TRADE_LIST_URL = TRADES_PATH
ORDER_URL = ACCOUNT_ACTIVE_ORDERS_PATH
POSITION_INFORMATION_URL = ACCOUNT_INFO_PATH
GET_LAST_FUNDING_RATE_PATH_URL = FUNDINGS_PATH
PING_URL = "/"  # Root endpoint for health check

# WebSocket channels
# TODO: Verify actual WebSocket channel names from Lighter documentation
WS_ORDER_UPDATES_CHANNEL = "orderUpdates"
WS_POSITION_UPDATES_CHANNEL = "positionUpdates"
WS_ACCOUNT_UPDATES_CHANNEL = "accountUpdates"
WS_FILLS_CHANNEL = "fills"

# Endpoint names for WebSocket subscriptions
TRADES_ENDPOINT_NAME = "trades"
DEPTH_ENDPOINT_NAME = "orderbook"
USER_ORDERS_ENDPOINT_NAME = WS_ORDER_UPDATES_CHANNEL
USEREVENT_ENDPOINT_NAME = WS_ACCOUNT_UPDATES_CHANNEL

# Order State Mapping
# Map Lighter order statuses to Hummingbot OrderState
ORDER_STATE = {
    "pending": OrderState.PENDING_CREATE,
    "open": OrderState.OPEN,
    "active": OrderState.OPEN,
    "filled": OrderState.FILLED,
    "partially_filled": OrderState.PARTIALLY_FILLED,
    "canceled": OrderState.CANCELED,
    "cancelled": OrderState.CANCELED,  # Alternative spelling
    "rejected": OrderState.FAILED,
    "expired": OrderState.CANCELED,
    "failed": OrderState.FAILED,
}

# WebSocket heartbeat interval
HEARTBEAT_TIME_INTERVAL = 30.0

# Rate Limiting
# TODO: Verify actual rate limits from Lighter API documentation
# Using conservative 600 requests/minute until confirmed
MAX_REQUEST = 600
ALL_ENDPOINTS_LIMIT = "All"

RATE_LIMITS = [
    # Global rate limit
    RateLimit(ALL_ENDPOINTS_LIMIT, limit=MAX_REQUEST, time_interval=60),

    # Public endpoints
    RateLimit(limit_id=ORDER_BOOK_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=ORDER_BOOK_DETAILS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=FUNDINGS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=CANDLESTICKS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=RECENT_TRADES_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=TRADES_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=EXCHANGE_STATS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),

    # Private endpoints
    RateLimit(limit_id=ACCOUNT_INFO_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=NEXT_NONCE_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=SEND_TX_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=SEND_TX_BATCH_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=ACCOUNT_TXS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=ACCOUNT_ACTIVE_ORDERS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=ACCOUNT_INACTIVE_ORDERS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=ACCOUNT_LIMITS_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
    RateLimit(limit_id=POSITION_FUNDING_PATH, limit=MAX_REQUEST, time_interval=60,
              linked_limits=[LinkedLimitWeightPair(ALL_ENDPOINTS_LIMIT)]),
]

# Error Messages
ORDER_NOT_EXIST_MESSAGE = "order does not exist"
UNKNOWN_ORDER_MESSAGE = "Order was never placed, already canceled, or filled"

# Funding Payment Interval
# TODO: Verify if Lighter uses hourly (3600) or 8-hour (28800) funding intervals
# Defaulting to hourly based on typical perpetual exchange patterns
FUNDING_PAYMENT_INTERVAL_SECONDS = 3600  # 1 hour
