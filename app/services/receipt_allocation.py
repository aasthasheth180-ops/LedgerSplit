from collections import defaultdict
from datetime import date as CalendarDate
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field


Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=3)]


class ItemAssignment(BaseModel):
    user_id: int = Field(gt=0, le=2147483647)
    quantity: Quantity


class ReceiptItem(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: Quantity
    unit_price: Money
    line_total: Money
    assignments: list[ItemAssignment] = Field(default_factory=list, max_length=100)


class ReceiptShare(BaseModel):
    user_id: int = Field(gt=0, le=2147483647)
    value: Money = Decimal(0)


class ReceiptReview(BaseModel):
    merchant: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, min_length=1, max_length=255)
    date: CalendarDate | None = None
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    subtotal: Money
    tax: Money
    discount: Money
    tip: Money
    total: Money
    items: list[ReceiptItem] = Field(min_length=1, max_length=100)
    split_mode: Literal["Items", "Equal", "Percent", "Exact"] = "Items"
    shares: list[ReceiptShare] = Field(default_factory=list, max_length=100)


def distribute(amount: int, weights: dict[int, int]) -> dict[int, int]:
    denominator = sum(weights.values())
    shares = {}
    remainders = {}
    for user, weight in weights.items():
        shares[user], remainders[user] = divmod(amount * weight, denominator)
    missing = amount - sum(shares.values())
    for user in sorted(weights, key=lambda user: (-remainders[user], user))[:missing]:
        shares[user] += 1
    return shares


def allocate_receipt(review: ReceiptReview) -> dict[int, Decimal]:
    return receipt_allocations(review)[0]


def receipt_allocations(review: ReceiptReview) -> tuple[dict[int, Decimal], dict[int, dict[str, Decimal]]]:
    scale = 1 if review.currency == "JPY" else 100

    def minor(value):
        scaled = value * scale
        if scaled != scaled.to_integral_value():
            raise ValueError("Amount exceeds the currency precision")
        return int(scaled)

    subtotal, tax, discount, tip, total = map(minor, (
        review.subtotal, review.tax, review.discount, review.tip, review.total,
    ))
    if subtotal <= 0 or total <= 0 or discount > subtotal or total != subtotal - discount + tax + tip:
        raise ValueError("Receipt subtotal, adjustments and final total do not reconcile")
    base = defaultdict(int)
    line_sum = 0
    for item in review.items:
        unit_price, line_total = minor(item.unit_price), minor(item.line_total)
        if Decimal(unit_price) * item.quantity != line_total:
            raise ValueError("Item quantity and unit price do not match the line total")
        line_sum += line_total
        if review.split_mode != "Items":
            continue
        quantities = {entry.user_id: int(entry.quantity * 1000) for entry in item.assignments}
        if len(quantities) != len(item.assignments) or sum(quantities.values()) != item.quantity * 1000:
            raise ValueError("Assign the full item quantity once per participant")
        for user, share in distribute(line_total, quantities).items():
            base[user] += share
    if line_sum != subtotal:
        raise ValueError("Item totals do not match the receipt subtotal")
    if review.split_mode != "Items":
        if not review.shares or len({row.user_id for row in review.shares}) != len(review.shares):
            raise ValueError("Select distinct split members")
        if review.split_mode == "Equal":
            amounts = distribute(total, {row.user_id: 1 for row in review.shares})
        elif review.split_mode == "Percent":
            weights = {row.user_id: int(row.value * 100) for row in review.shares}
            if sum(weights.values()) != 10000:
                raise ValueError("Percent shares must total 100")
            amounts = distribute(total, weights)
        else:
            amounts = {row.user_id: minor(row.value) for row in review.shares}
            if sum(amounts.values()) != total:
                raise ValueError("Exact shares must equal the receipt total")
        return {user: Decimal(amount) / scale for user, amount in sorted(amounts.items())}, {}
    taxes, discounts, tips = (distribute(amount, base) for amount in (tax, discount, tip))
    shares = {
        user: Decimal(base[user] + taxes[user] - discounts[user] + tips[user]) / scale
        for user in sorted(base)
    }
    breakdown = {user: {
        "subtotal": Decimal(base[user]) / scale,
        "tax": Decimal(taxes[user]) / scale,
        "discount": Decimal(discounts[user]) / scale,
        "tip": Decimal(tips[user]) / scale,
    } for user in shares}
    return shares, breakdown
