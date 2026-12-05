from rest_framework import generics
from rest_framework.permissions import IsAdminUser
from .models import Stock
from .serializers import StockSerializer, StockCreateSerializer


class StockListView(generics.ListAPIView):
    queryset = Stock.objects.select_related(
        'variant',
        'variant__product'
    ).all()
    serializer_class = StockSerializer
    permission_classes = [IsAdminUser]

class StockUpdateView(generics.UpdateAPIView):
    queryset = Stock.objects.all()
    serializer_class = StockSerializer
    permission_classes = [IsAdminUser]

class StockCreateView(generics.CreateAPIView):
    queryset = Stock.objects.all()
    serializer_class = StockCreateSerializer
    permission_classes = [IsAdminUser]