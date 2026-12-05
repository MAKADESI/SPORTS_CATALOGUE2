from rest_framework import serializers
from .models import Stock


class StockSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stock
        fields = [
            'id',
            'variant',
            'quantity',
            'updated_at',
        ]
        read_only_fields = ['id', 'variant', 'updated_at']
        
class StockCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stock
        fields = [
            'id',
            'variant',
            'quantity',
            'updated_at',
        ]
        read_only_fields = ['id', 'updated_at']