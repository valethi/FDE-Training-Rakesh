"""Settings and price table (NFR-010, A-006, Q-007: fail fast when the model has no price)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PRICES = PACKAGE_ROOT / "config" / "prices.json"


class ConfigError(ValueError):
    """Raised before any API call when configuration is missing or invalid."""


@dataclass(frozen=True)
class Price:
    input: Decimal
    output: Decimal
    cache_write: Decimal
    cache_read: Decimal


class PriceTable:
    def __init__(self, prices: dict[str, Price]):
        self._prices = prices

    @classmethod
    def load(cls, path: Path) -> PriceTable:
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise ConfigError(f"Price file {path} not found. Set INVOICE_PRICES_FILE.") from exc
        prices: dict[str, Price] = {}
        for model, p in raw.items():
            if model.startswith("_"):
                continue
            try:
                price = Price(*(Decimal(str(p[k])) for k in ("input", "output", "cache_write", "cache_read")))
            except (KeyError, InvalidOperation) as exc:
                raise ConfigError(f"Price entry for {model} needs input, output, cache_write and cache_read.") from exc
            if min(price.input, price.output, price.cache_write, price.cache_read) <= 0:
                raise ConfigError(f"Prices for {model} must be greater than zero.")
            prices[model] = price
        return cls(prices)

    def require(self, model: str) -> Price:
        if model not in self._prices:
            raise ConfigError(
                f"No price configured for model {model!r}. Add it to the price file before running "
                "(no API call was made)."
            )
        return self._prices[model]

    def get(self, model: str) -> Price | None:
        return self._prices.get(model)


@dataclass(frozen=True)
class Settings:
    model: str = "claude-sonnet-5-5"
    effort: str = "medium"
    max_tokens: int = 16000
    tol: Decimal = Decimal("0.01")
    date_locale: str | None = None  # "DMY" or "MDY"; unset means ambiguous dates are flagged (FR-019)
    prices_file: Path = DEFAULT_PRICES
    output_dir: Path = Path("out")
    refusal_fallback: bool = True
    max_file_bytes: int = 10 * 1024 * 1024

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        env = dict(os.environ if env is None else env)
        effort = env.get("INVOICE_EFFORT", "medium")
        if effort not in ("low", "medium", "high", "xhigh", "max"):
            raise ConfigError(f"INVOICE_EFFORT must be low, medium, high, xhigh or max, got {effort!r}.")
        locale = env.get("INVOICE_DATE_LOCALE") or None
        if locale not in (None, "DMY", "MDY"):
            raise ConfigError(f"INVOICE_DATE_LOCALE must be DMY or MDY, got {locale!r}.")
        try:
            max_tokens = int(env.get("INVOICE_MAX_TOKENS", "16000"))
            tol = Decimal(env.get("INVOICE_TOL", "0.01"))
        except (ValueError, InvalidOperation) as exc:
            raise ConfigError("INVOICE_MAX_TOKENS must be an integer and INVOICE_TOL a number.") from exc
        if not 1024 <= max_tokens <= 64000:
            raise ConfigError("INVOICE_MAX_TOKENS must be between 1024 and 64000 (non-streaming requests).")
        if tol < 0:
            raise ConfigError("INVOICE_TOL must not be negative.")
        return cls(
            model=env.get("INVOICE_MODEL", "claude-sonnet-5-5"),
            effort=effort,
            max_tokens=max_tokens,
            tol=tol,
            date_locale=locale,
            prices_file=Path(env.get("INVOICE_PRICES_FILE", str(DEFAULT_PRICES))),
            output_dir=Path(env.get("INVOICE_OUTPUT_DIR", "out")),
            refusal_fallback=env.get("INVOICE_REFUSAL_FALLBACK", "true").lower() != "false",
        )
