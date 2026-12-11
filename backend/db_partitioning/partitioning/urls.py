from django.urls import path
from .views import (
    OrderListCreateAPIView,
    OrderExplainAPIView
)

urlpatterns = [

    path(
        "orders/",
        OrderListCreateAPIView.as_view(),
        name="orders"
    ),

    path(
        "orders/explain/",
        OrderExplainAPIView.as_view(),
        name="order-explain"
    ),

]