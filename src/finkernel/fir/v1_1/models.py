"""Typed immutable data contracts for FIR 1.1; no runtime behavior."""
from __future__ import annotations
from typing import Annotated, Literal, Optional, Tuple, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

Currency = Literal["EUR", "USD", "JPY", "GBP", "CHF", "CAD", "AUD", "SEK", "NOK", "DKK"]
RoundingMode = Literal["half_even", "half_up", "toward_zero"]
DecimalString = Annotated[str, Field(pattern=r"^(?:0|0\.[0-9]*[1-9]|[1-9][0-9]*(?:\.[0-9]*[1-9])?)$")]
PositiveDecimalString = Annotated[str, Field(pattern=r"^(?:0\.[0-9]*[1-9]|[1-9][0-9]*(?:\.[0-9]*[1-9])?)$")]
SignedDecimalString = Annotated[str, Field(pattern=r"^(?:0|-?(?:0\.[0-9]*[1-9]|[1-9][0-9]*(?:\.[0-9]*[1-9])?))$")]
Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
UUIDString = Annotated[str, Field(pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")]

class FIR11Node(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

class FIR11Product(FIR11Node):
    id: str
    name: str
    category: str
    subtype: str
    currency: Currency

class FIR11Money(FIR11Node):
    amount: PositiveDecimalString
    currency: Currency

class FIR11Settlement(FIR11Node):
    currency: Currency
    payment_lag: int = Field(ge=0, le=30)
    payment_lag_unit: Literal["business_days", "calendar_days"]

class FIR11Terms(FIR11Node):
    notional: FIR11Money
    inception_date: str
    maturity_date: str
    settlement: FIR11Settlement

class FIR11MarketIdentifier(FIR11Node):
    scheme: str
    value: str

class FIR11Underlying(FIR11Node):
    id: str
    type: Literal["equity_index", "equity"]
    name: str
    currency: Currency
    market_identifier: Optional[FIR11MarketIdentifier]

class FIR11Reference(FIR11Node):
    aggregation: Literal["WORST_OF", "BEST_OF"]
    underlyings: Tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_underlyings(self):
        if len(set(self.underlyings)) != len(self.underlyings):
            raise ValueError("reference underlyings must be unique")
        return self

class FIR11ObservationSchedule(FIR11Node):
    frequency: Literal["monthly", "quarterly", "semi_annual", "annual"]
    first_observation: str
    calendar: Literal["TARGET", "NYSE", "TOKYO", "LONDON"]
    business_day_convention: Literal["following", "modified_following", "preceding", "modified_preceding", "unadjusted"]

class FIR11Condition(FIR11Node):
    reference: str
    operator: Literal["GTE", "GT", "LTE", "LT"]
    threshold: PositiveDecimalString

class FIR11CouponMemorySettings(FIR11Node):
    enabled: bool
    unpaid_coupon: Optional[Literal["accumulate"]] = None

    @model_validator(mode="after")
    def validate_memory_policy(self):
        is_set = "unpaid_coupon" in self.model_fields_set
        if self.enabled and self.unpaid_coupon != "accumulate":
            raise ValueError("enabled coupon memory requires unpaid_coupon='accumulate'")
        if not self.enabled and is_set:
            raise ValueError("disabled coupon memory must omit unpaid_coupon")
        return self

class FIR11MemoryCouponParams(FIR11Node):
    annual_rate: DecimalString
    condition: FIR11Condition
    memory: FIR11CouponMemorySettings

class FIR11AutocallParams(FIR11Node):
    start_observation: int = Field(ge=1)
    trigger: FIR11Condition
    terminate_product: Literal[True]

class FIR11CapitalProtectionParams(FIR11Node):
    barrier_level: PositiveDecimalString
    observation: Literal["maturity"]

class FIR11MemoryCoupon(FIR11Node):
    id: str
    kind: Literal["MEMORY_COUPON"]
    params: FIR11MemoryCouponParams

class FIR11Autocall(FIR11Node):
    id: str
    kind: Literal["AUTOCALL"]
    params: FIR11AutocallParams

class FIR11CapitalProtection(FIR11Node):
    id: str
    kind: Literal["CONDITIONAL_CAPITAL_PROTECTION"]
    params: FIR11CapitalProtectionParams

FIR11Component = Annotated[Union[FIR11MemoryCoupon, FIR11Autocall, FIR11CapitalProtection], Field(discriminator="kind")]

class FIR11Performance(FIR11Node):
    initial_fixing_date: str
    initial_fixing_source: str
    price_field: Literal["close", "official_close", "adjusted_close"]
    formula: Literal["price_over_initial"]
    fx_treatment: Literal["local_currency", "convert_to_product_currency", "quanto"]
    fx_fixing_date_rule: Optional[str]
    fx_fixing_source: Optional[str]
    fx_quote_convention: Optional[Literal["product_per_underlying", "underlying_per_product"]]
    quanto_rate: Optional[PositiveDecimalString]
    quanto_quote_convention: Optional[Literal["product_per_underlying", "underlying_per_product"]]

class FIR11CouponTerms(FIR11Node):
    day_count: Literal["ACT_360", "ACT_365F", "30_360"]
    accrual_start_rule: Literal["inception_date_for_first_period_then_previous_observation"]
    accrual_end_rule: Literal["observation_date"]
    payment_date_rule: Literal["observation_date"]
    stub_rule: Literal["short_first", "long_first", "short_last", "long_last"]
    settlement_currency: Currency
    settlement_precision: int = Field(ge=0, le=8)
    rounding_mode: RoundingMode

class FIR11AutocallRedemption(FIR11Node):
    principal_fraction: PositiveDecimalString
    unpaid_coupon_policy: Literal["pay_all", "forfeit"]

class FIR11CouponMemoryDisposition(FIR11Node):
    action: Literal["pay_all", "forfeit"]

class FIR11MaturityRedemption(FIR11Node):
    above_barrier_principal_fraction: PositiveDecimalString
    below_barrier_formula: Literal["worst_of_performance"]
    equality_treatment: Literal["protected", "unprotected"]
    coupon_memory_disposition: FIR11CouponMemoryDisposition

class FIR11ExecutionTerms(FIR11Node):
    performance: FIR11Performance
    coupon: FIR11CouponTerms
    same_date_priority: Tuple[Literal["coupon", "autocall", "capital_redemption"], ...] = Field(min_length=3, max_length=3)
    autocall_redemption: FIR11AutocallRedemption
    maturity_redemption: FIR11MaturityRedemption
    settlement_calendar: Literal["TARGET", "NYSE", "TOKYO", "LONDON"]
    settlement_business_day_convention: Literal["following", "modified_following", "preceding", "modified_preceding", "unadjusted"]

    @model_validator(mode="after")
    def unique_priority(self):
        if len(set(self.same_date_priority)) != len(self.same_date_priority):
            raise ValueError("same_date_priority entries must be unique")
        return self

class FIR11Contract(FIR11Node):
    fir_version: Literal["1.1"]
    product: FIR11Product
    terms: FIR11Terms
    underlyings: Tuple[FIR11Underlying, ...] = Field(min_length=1)
    reference: FIR11Reference
    observation_schedule: FIR11ObservationSchedule
    components: Tuple[FIR11Component, ...] = Field(min_length=1)
    execution_terms: FIR11ExecutionTerms

class FIR11RecordProvenance(FIR11Node):
    record_id: UUIDString
    recorded_at: str
    source_event_id: str
    source_event_hash: Sha256
    contract_hash: Sha256
    psl_version: Literal["1.1"]
    fir_version: Literal["1.1"]
    runtime_contract_version: Literal["FK-RUNTIME/1.1"]
    event_schema_version: Literal["FK-EVENT/1.1"]
    canonicalization_profile: Literal["FIR-C14N/1.1"]
    conformance_profile: Literal["FK-CONFORMANCE/1.1"]

class FIR11CouponMemoryBalance(FIR11Node):
    record_type: Literal["coupon_memory_balance"]
    balance_id: UUIDString
    product_id: str
    contract_hash: Sha256
    currency: Currency
    exact_amount: DecimalString
    as_of: str
    source_event_ids: Tuple[str, ...] = Field(min_length=1)
    provenance: FIR11RecordProvenance

    @model_validator(mode="after")
    def validate_identity_and_provenance(self):
        if self.balance_id != self.provenance.record_id or self.contract_hash != self.provenance.contract_hash:
            raise ValueError("balance identity and contract hash must match provenance")
        if len(set(self.source_event_ids)) != len(self.source_event_ids):
            raise ValueError("source_event_ids must be unique")
        return self

class FIR11PaymentObligation(FIR11Node):
    record_type: Literal["payment_obligation"]
    obligation_id: UUIDString
    product_id: str
    contract_hash: Sha256
    source_memory_balance_ids: Tuple[UUIDString, ...] = Field(min_length=1)
    exact_amount: DecimalString
    settlement_amount: DecimalString
    settlement_currency: Currency
    settlement_precision: int = Field(ge=0, le=8)
    rounding_mode: RoundingMode
    rounding_difference: SignedDecimalString
    created_at: str
    due_date: str
    provenance: FIR11RecordProvenance

    @model_validator(mode="after")
    def validate_identity_and_provenance(self):
        if self.obligation_id != self.provenance.record_id or self.contract_hash != self.provenance.contract_hash:
            raise ValueError("obligation identity and contract hash must match provenance")
        if len(set(self.source_memory_balance_ids)) != len(self.source_memory_balance_ids):
            raise ValueError("source_memory_balance_ids must be unique")
        return self

class FIR11SettlementEvidence(FIR11Node):
    record_type: Literal["settlement_evidence"]
    settlement_id: UUIDString
    obligation_id: UUIDString
    product_id: str
    contract_hash: Sha256
    settled_amount: DecimalString
    currency: Currency
    settlement_date: str
    settlement_reference: str
    provenance: FIR11RecordProvenance

    @model_validator(mode="after")
    def validate_identity_and_provenance(self):
        if self.settlement_id != self.provenance.record_id or self.contract_hash != self.provenance.contract_hash:
            raise ValueError("settlement identity and contract hash must match provenance")
        return self

class FIR11MaturityDispositionEvidence(FIR11Node):
    record_type: Literal["maturity_disposition_evidence"]
    disposition_id: UUIDString
    product_id: str
    contract_hash: Sha256
    action: Literal["pay_all", "forfeit"]
    maturity_date: str
    eligible_coupon_memory_amount: DecimalString
    currency: Currency
    payment_obligation_ids: Tuple[UUIDString, ...]
    forfeited_amount: DecimalString
    provenance: FIR11RecordProvenance

    @model_validator(mode="after")
    def validate_identity_and_provenance(self):
        if self.disposition_id != self.provenance.record_id or self.contract_hash != self.provenance.contract_hash:
            raise ValueError("disposition identity and contract hash must match provenance")
        if len(set(self.payment_obligation_ids)) != len(self.payment_obligation_ids):
            raise ValueError("payment_obligation_ids must be unique")
        return self

FIR11LifecycleRecord = Annotated[Union[FIR11CouponMemoryBalance, FIR11PaymentObligation, FIR11SettlementEvidence, FIR11MaturityDispositionEvidence], Field(discriminator="record_type")]
