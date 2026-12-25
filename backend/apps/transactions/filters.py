"""Query filters for the Transaction list endpoint."""

import django_filters
from rest_framework.exceptions import ValidationError
from .models import Transaction


class TransactionFilter(django_filters.FilterSet):
    """FilterSet supporting type, category, currency, classification, void status, and date range."""

    transaction_type = django_filters.ChoiceFilter(
        choices=Transaction.TransactionType.choices
    )
    category = django_filters.UUIDFilter(field_name="category_id")
    wallet_currency = django_filters.UUIDFilter(field_name="wallet_currency_id")
    currency = django_filters.CharFilter(
        field_name="wallet_currency__currency",
        lookup_expr="iexact",
    )
    income_classification = django_filters.ChoiceFilter(
        choices=Transaction.IncomeClassification.choices
    )
    date_from = django_filters.IsoDateTimeFilter(
        field_name="transaction_date",
        lookup_expr="gte",
    )
    date_to = django_filters.IsoDateTimeFilter(
        field_name="transaction_date",
        lookup_expr="lte",
    )
    is_voided = django_filters.BooleanFilter(field_name="is_voided")

    class Meta:
        model = Transaction
        fields = (
            "transaction_type",
            "category",
            "wallet_currency",
            "currency",
            "income_classification",
            "date_from",
            "date_to",
            "is_voided",
        )

    @property
    def qs(self):
        if self.is_valid():
            date_from = self.form.cleaned_data.get("date_from")
            date_to = self.form.cleaned_data.get("date_to")
            if date_from and date_to and date_from > date_to:
                raise ValidationError(
                    {"date_from": "date_from cannot be later than date_to."}
                )
        return super().qs
