from decimal import Decimal
from typing import Optional

from pydantic import ConfigDict, Field, SecretStr, field_validator

from hummingbot.client.config.config_data_types import BaseConnectorConfigMap
from hummingbot.core.data_type.trade_fee import TradeFeeSchema

# TODO: Verify actual Lighter fee structure
# Assuming typical perpetual exchange fees until confirmed
DEFAULT_FEES = TradeFeeSchema(
    maker_percent_fee_decimal=Decimal("0.0002"),  # 0.02% maker
    taker_percent_fee_decimal=Decimal("0.0005"),  # 0.05% taker
    buy_percent_fee_deducted_from_returns=True
)

CENTRALIZED = True

EXAMPLE_PAIR = "BTC-USD"

BROKER_ID = "HBOT"


def validate_account_index(value: str) -> Optional[int]:
    """
    Validate that account_index is a valid non-negative integer
    """
    if isinstance(value, int):
        if value >= 0:
            return value
        raise ValueError("Account index must be non-negative")

    if isinstance(value, str):
        try:
            account_idx = int(value.strip())
            if account_idx >= 0:
                return account_idx
            raise ValueError("Account index must be non-negative")
        except ValueError:
            raise ValueError(f"Invalid account index '{value}', must be a non-negative integer")

    raise ValueError(f"Invalid account index type: {type(value)}")


def validate_api_key_index(value: str) -> Optional[int]:
    """
    Validate that api_key_index is a valid non-negative integer
    """
    if isinstance(value, int):
        if value >= 0:
            return value
        raise ValueError("API key index must be non-negative")

    if isinstance(value, str):
        try:
            api_key_idx = int(value.strip())
            if api_key_idx >= 0:
                return api_key_idx
            raise ValueError("API key index must be non-negative")
        except ValueError:
            raise ValueError(f"Invalid API key index '{value}', must be a non-negative integer")

    raise ValueError(f"Invalid API key index type: {type(value)}")


class LighterPerpetualConfigMap(BaseConnectorConfigMap):
    """
    Configuration map for Lighter Perpetual connector

    Required credentials:
    - account_index: Integer identifier for your Lighter account
    - api_key_index: Integer identifier for your API key
    - private_key: Private key for signing transactions
    """
    connector: str = "lighter_perpetual"

    lighter_perpetual_account_index: int = Field(
        default=...,
        json_schema_extra={
            "prompt": "Enter your Lighter account index (integer)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )

    lighter_perpetual_api_key_index: int = Field(
        default=...,
        json_schema_extra={
            "prompt": "Enter your Lighter API key index (integer)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )

    lighter_perpetual_private_key: SecretStr = Field(
        default=...,
        json_schema_extra={
            "prompt": "Enter your Lighter private key (for signing transactions)",
            "is_secure": True,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )

    model_config = ConfigDict(title="lighter_perpetual")

    @field_validator("lighter_perpetual_account_index", mode="before")
    @classmethod
    def validate_account_idx(cls, value) -> int:
        """Validate account index is a non-negative integer"""
        return validate_account_index(value)

    @field_validator("lighter_perpetual_api_key_index", mode="before")
    @classmethod
    def validate_api_key_idx(cls, value) -> int:
        """Validate API key index is a non-negative integer"""
        return validate_api_key_index(value)


KEYS = LighterPerpetualConfigMap.model_construct()

# Testnet configuration (if applicable)
OTHER_DOMAINS = ["lighter_perpetual_testnet"]
OTHER_DOMAINS_PARAMETER = {"lighter_perpetual_testnet": "lighter_perpetual_testnet"}
OTHER_DOMAINS_EXAMPLE_PAIR = {"lighter_perpetual_testnet": "BTC-USD"}
OTHER_DOMAINS_DEFAULT_FEES = {"lighter_perpetual_testnet": DEFAULT_FEES}


class LighterPerpetualTestnetConfigMap(BaseConnectorConfigMap):
    """
    Configuration map for Lighter Perpetual testnet connector
    """
    connector: str = "lighter_perpetual_testnet"

    lighter_perpetual_testnet_account_index: int = Field(
        default=...,
        json_schema_extra={
            "prompt": "Enter your Lighter testnet account index (integer)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )

    lighter_perpetual_testnet_api_key_index: int = Field(
        default=...,
        json_schema_extra={
            "prompt": "Enter your Lighter testnet API key index (integer)",
            "is_secure": False,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )

    lighter_perpetual_testnet_private_key: SecretStr = Field(
        default=...,
        json_schema_extra={
            "prompt": "Enter your Lighter testnet private key (for signing transactions)",
            "is_secure": True,
            "is_connect_key": True,
            "prompt_on_new": True,
        }
    )

    model_config = ConfigDict(title="lighter_perpetual_testnet")

    @field_validator("lighter_perpetual_testnet_account_index", mode="before")
    @classmethod
    def validate_account_idx(cls, value) -> int:
        """Validate account index is a non-negative integer"""
        return validate_account_index(value)

    @field_validator("lighter_perpetual_testnet_api_key_index", mode="before")
    @classmethod
    def validate_api_key_idx(cls, value) -> int:
        """Validate API key index is a non-negative integer"""
        return validate_api_key_index(value)


OTHER_DOMAINS_KEYS = {
    "lighter_perpetual_testnet": LighterPerpetualTestnetConfigMap.model_construct()
}
