from django.urls import path
from .views import StockListView, StockUpdateView, StockCreateView

urlpatterns = [
    path('stock/', StockListView.as_view(), name='stock-list'),
    path('stock/<int:pk>/', StockUpdateView.as_view(), name='stock-update'),
    path('stock/create/', StockCreateView.as_view(), name='stock-create'),
]