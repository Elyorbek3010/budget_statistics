"""URL routes for transaction ledger endpoints."""

from django.urls import path
from .views import TransactionDetailView, TransactionListCreateView

app_name = "transactions"

urlpatterns = [
    path(
        "transactions/",
        TransactionListCreateView.as_view(),
        name="transaction-list-create",
    ),
    path(
        "transactions/<uuid:transaction_id>/",
        TransactionDetailView.as_view(),
        name="transaction-detail",
    ),
]
