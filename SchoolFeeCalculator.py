import json
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


class TransactionType(Enum):
    DOMESTIC_TRANSFER = "domestic_transfer"
    INTERNATIONAL_TRANSFER = "international_transfer"
    CREDIT_CARD_PAYMENT = "credit_card_payment"
    CURRENCY_EXCHANGE = "currency_exchange"
    BUSINESS_PAYMENT = "business_payment"


class UserTier(Enum):
    REGULAR = "regular"
    PREMIUM = "premium"
    BUSINESS = "business"
    ENTERPRISE = "enterprise"


@dataclass
class FeeRule:
    percentage_fee: Decimal
    fixed_fee: Decimal
    min_fee: Decimal
    max_fee: Decimal
    description: str


@dataclass
class TransactionInput:
    amount: Decimal
    transaction_type: TransactionType
    user_tier: UserTier
    express_processing: bool = False
    weekend_processing: bool = False
    currency_conversion: bool = False
    amount_in_usd: Optional[Decimal] = None


@dataclass
class FeeBreakdown:
    base_amount: Decimal
    percentage_fee: Decimal
    fixed_fee: Decimal
    additional_charges: Decimal
    discount_applied: Decimal
    total_fees: Decimal
    net_amount: Decimal
    amount_payable: Decimal
    details: List[str]


def _initialize_fee_rules() -> Dict[TransactionType, FeeRule]:
    """Initialize fee rules for different transaction types."""
    return {
        TransactionType.DOMESTIC_TRANSFER: FeeRule(
            percentage_fee=Decimal("0.005"),  # 0.5%
            fixed_fee=Decimal("2.50"),
            min_fee=Decimal("1.00"),
            max_fee=Decimal("25.00"),
            description="Domestic bank transfer"
        ),
        TransactionType.INTERNATIONAL_TRANSFER: FeeRule(
            percentage_fee=Decimal("0.015"),  # 1.5%
            fixed_fee=Decimal("15.00"),
            min_fee=Decimal("10.00"),
            max_fee=Decimal("100.00"),
            description="International wire transfer"
        ),
        TransactionType.CREDIT_CARD_PAYMENT: FeeRule(
            percentage_fee=Decimal("0.029"),  # 2.9%
            fixed_fee=Decimal("0.30"),
            min_fee=Decimal("0.50"),
            max_fee=Decimal("50.00"),
            description="Credit card processing"
        ),
        TransactionType.CURRENCY_EXCHANGE: FeeRule(
            percentage_fee=Decimal("0.020"),  # 2%
            fixed_fee=Decimal("5.00"),
            min_fee=Decimal("3.00"),
            max_fee=Decimal("75.00"),
            description="Currency conversion"
        ),
        TransactionType.BUSINESS_PAYMENT: FeeRule(
            percentage_fee=Decimal("0.010"),  # 1%
            fixed_fee=Decimal("10.00"),
            min_fee=Decimal("5.00"),
            max_fee=Decimal("150.00"),
            description="Business payment processing"
        )
    }


class FeeCalculator:
    def __init__(self):
        self.fee_rules = _initialize_fee_rules()
        self.tier_discounts = self._initialize_tier_discounts()
        self.currency_rates = {"EUR": 0.85, "GBP": 0.75, "JPY": 110.0}

    @staticmethod
    def _initialize_tier_discounts() -> Dict[UserTier, Decimal]:
        """Initialize discount rates for different user tiers."""
        return {
            UserTier.REGULAR: Decimal("0.00"),  # 0%
            UserTier.PREMIUM: Decimal("0.20"),  # 20%
            UserTier.BUSINESS: Decimal("0.30"),  # 30%
            UserTier.ENTERPRISE: Decimal("0.50")  # 50%
        }

    @staticmethod
    def _format_currency(amount: Decimal) -> str:
        """Format decimal as currency string."""
        return f"${amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"

    @staticmethod
    def _is_weekend() -> bool:
        """Check if current day is weekend."""
        today = datetime.now().weekday()
        return today >= 5  # 5 = Saturday, 6 = Sunday

    def calculate_fees(self, transaction: TransactionInput) -> FeeBreakdown:
        """
        Calculate fees based on transaction details.

        Args:
            transaction: TransactionInput object containing all transaction details

        Returns:
            FeeBreakdown object with detailed fee calculation
        """
        details = []
        base_amount = transaction.amount

        # Convert to USD if foreign currency is provided
        if transaction.currency_conversion and transaction.amount_in_usd:
            base_amount = transaction.amount_in_usd
            conversion_rate = transaction.amount / base_amount
            details.append(f"Converted from foreign currency (rate: {conversion_rate:.4f})")

        # Get fee rules for transaction type
        rule = self.fee_rules[transaction.transaction_type]
        details.append(f"Transaction type: {rule.description}")

        # Calculate base fees
        percentage_fee = base_amount * rule.percentage_fee
        fixed_fee = rule.fixed_fee
        total_fee = percentage_fee + fixed_fee

        # Apply minimum/maximum caps
        if total_fee < rule.min_fee:
            total_fee = rule.min_fee
            percentage_fee = total_fee - fixed_fee
            details.append(f"Applied minimum fee: {self._format_currency(rule.min_fee)}")
        elif total_fee > rule.max_fee:
            total_fee = rule.max_fee
            percentage_fee = total_fee - fixed_fee
            details.append(f"Capped at maximum fee: {self._format_currency(rule.max_fee)}")

        # Add additional charges
        additional_charges = Decimal("0.00")

        if transaction.express_processing:
            express_fee = Decimal("15.00")
            additional_charges += express_fee
            details.append(f"Express processing fee: {self._format_currency(express_fee)}")

        if transaction.weekend_processing or (self._is_weekend() and transaction.weekend_processing):
            weekend_surcharge = total_fee * Decimal("0.10")
            additional_charges += weekend_surcharge
            details.append(f"Weekend processing surcharge: {self._format_currency(weekend_surcharge)}")

        if transaction.currency_conversion and not transaction.amount_in_usd:
            conversion_fee = Decimal("2.50")
            additional_charges += conversion_fee
            details.append(f"Currency conversion fee: {self._format_currency(conversion_fee)}")

        total_fee += additional_charges

        # Apply tier discount
        discount_rate = self.tier_discounts[transaction.user_tier]
        discount_amount = total_fee * discount_rate
        total_fee -= discount_amount

        if discount_amount > 0:
            details.append(
                f"{transaction.user_tier.value.title()} tier discount "
                f"({discount_rate * 100}%): -{self._format_currency(discount_amount)}"
            )

        # Ensure fee is not negative
        total_fee = max(total_fee, Decimal("0.00"))

        # Calculate final amounts
        net_amount = base_amount - total_fee  # Amount receiver gets
        amount_payable = base_amount  # Amount sender pays

        details.append(f"Total fees calculated: {self._format_currency(total_fee)}")

        return FeeBreakdown(
            base_amount=base_amount,
            percentage_fee=percentage_fee,
            fixed_fee=fixed_fee,
            additional_charges=additional_charges,
            discount_applied=discount_amount,
            total_fees=total_fee,
            net_amount=net_amount,
            amount_payable=amount_payable,
            details=details
        )

    def display_breakdown(self, breakdown: FeeBreakdown):
        """Display fee breakdown in a formatted way."""
        print("\n" + "=" * 50)
        print("FEE CALCULATION BREAKDOWN".center(50))
        print("=" * 50)

        print(f"\n{'Base Amount:':<25} {self._format_currency(breakdown.base_amount):>25}")
        print("-" * 50)

        print("\nFee Components:")
        print(f"{'  Percentage Fee:':<25} {self._format_currency(breakdown.percentage_fee):>25}")
        print(f"{'  Fixed Fee:':<25} {self._format_currency(breakdown.fixed_fee):>25}")

        if breakdown.additional_charges > 0:
            print(f"{'  Additional Charges:':<25} {self._format_currency(breakdown.additional_charges):>25}")

        if breakdown.discount_applied > 0:
            print(f"{'  Discount Applied:':<25} -{self._format_currency(breakdown.discount_applied):>24}")

        print("-" * 50)
        print(f"{'TOTAL FEES:':<25} {self._format_currency(breakdown.total_fees):>25}")
        print("=" * 50)

        print(f"\n{'Amount Payable:':<25} {self._format_currency(breakdown.amount_payable):>25}")
        print(f"{'Amount After Fees:':<25} {self._format_currency(breakdown.net_amount):>25}")

        if breakdown.details:
            print("\nCalculation Details:")
            for detail in breakdown.details:
                print(f"  • {detail}")

        print("\n" + "=" * 50)


# Example usage and interactive mode
def interactive_calculator():
    """Run an interactive fee calculator."""
    calculator = FeeCalculator()

    print("💸 Fee Calculator - Interactive Mode")
    print("-" * 40)

    while True:
        try:
            print("\nEnter transaction details:")
            print("-" * 40)

            # Get amount
            amount = Decimal(input("Transaction amount: $").strip())

            # Display transaction types
            print("\nAvailable Transaction Types:")
            for i, trans_type in enumerate(TransactionType, 1):
                rule = calculator.fee_rules[trans_type]
                print(f"{i}. {rule.description}")

            trans_choice = int(input("\nSelect transaction type (1-5): ")) - 1
            transaction_type = list(TransactionType)[trans_choice]

            # Display user tiers
            print("\nAvailable User Tiers:")
            for i, tier in enumerate(UserTier, 1):
                discount = calculator.tier_discounts[tier] * 100
                print(f"{i}. {tier.value.title()} ({discount}% discount)")

            tier_choice = int(input("\nSelect user tier (1-4): ")) - 1
            user_tier = list(UserTier)[tier_choice]

            # Get additional options
            express = input("\nExpress processing? (y/n): ").lower() == 'y'
            weekend = input("Weekend processing? (y/n): ").lower() == 'y'
            currency_conv = input("Currency conversion? (y/n): ").lower() == 'y'

            amount_in_usd = None
            if currency_conv:
                original_currency = input("Original currency (e.g., EUR, GBP): ").upper()
                if original_currency in calculator.currency_rates:
                    rate = Decimal(str(calculator.currency_rates[original_currency]))
                    amount_in_usd = amount / rate
                    print(f"Converted: {amount} {original_currency} = ${amount_in_usd:.2f} USD")

            # Create transaction input
            transaction = TransactionInput(
                amount=amount,
                transaction_type=transaction_type,
                user_tier=user_tier,
                express_processing=express,
                weekend_processing=weekend,
                currency_conversion=currency_conv,
                amount_in_usd=amount_in_usd
            )

            # Calculate fees
            breakdown = calculator.calculate_fees(transaction)

            # Display results
            calculator.display_breakdown(breakdown)

            # Continue or exit
            continue_calc = input("\nCalculate another transaction? (y/n): ").lower()
            if continue_calc != 'y':
                print("\nThank you for using the Fee Calculator!")
                break

        except (ValueError, IndexError, KeyError) as e:
            print(f"\n❌ Error: Invalid input. Please try again. ({e})")
        except Exception as e:
            print(f"\n❌ An error occurred: {e}")


# Example quick calculation
def quick_example():
    """Demonstrate a quick fee calculation example."""
    calculator = FeeCalculator()

    print("📋 Quick Example Calculation")
    print("-" * 40)

    # Example transaction
    transaction = TransactionInput(
        amount=Decimal("1000.00"),
        transaction_type=TransactionType.INTERNATIONAL_TRANSFER,
        user_tier=UserTier.PREMIUM,
        express_processing=True,
        weekend_processing=False,
        currency_conversion=False
    )

    breakdown = calculator.calculate_fees(transaction)
    calculator.display_breakdown(breakdown)


# Export to JSON functionality
def export_to_json(breakdown: FeeBreakdown, filename: str = "fee_calculation.json"):
    """Export fee breakdown to JSON file."""
    export_data = {
        "base_amount": float(breakdown.base_amount),
        "percentage_fee": float(breakdown.percentage_fee),
        "fixed_fee": float(breakdown.fixed_fee),
        "additional_charges": float(breakdown.additional_charges),
        "discount_applied": float(breakdown.discount_applied),
        "total_fees": float(breakdown.total_fees),
        "net_amount": float(breakdown.net_amount),
        "amount_payable": float(breakdown.amount_payable),
        "calculation_details": breakdown.details,
        "calculation_timestamp": datetime.now().isoformat()
    }

    with open(filename, 'w') as f:
        json.dump(export_data, f, indent=2)

    print(f"\n✅ Fee breakdown exported to {filename}")


if __name__ == "__main__":
    print("=" * 60)
    print("FEE CALCULATOR SYSTEM".center(60))
    print("=" * 60)

    print("\nSelect mode:")
    print("1. Interactive Calculator")
    print("2. Quick Example")

    choice = input("\nEnter choice (1 or 2): ").strip()

    if choice == "1":
        interactive_calculator()
    elif choice == "2":
        quick_example()

        # Example export
        calculator = FeeCalculator()
        example_transaction = TransactionInput(
            amount=Decimal("500.00"),
            transaction_type=TransactionType.DOMESTIC_TRANSFER,
            user_tier=UserTier.REGULAR
        )
        breakdown = calculator.calculate_fees(example_transaction)
        export_to_json(breakdown, "example_fee_calculation.json")
    else:
        print("Invalid choice. Exiting.")


