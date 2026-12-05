
from django.db import transaction
from rest_framework import serializers

from apps.catalog.models import ProductVariant
from apps.inventory.models import Stock
from apps.orders.models import Order, OrderItem


class OrderItemInputSerializer(serializers.Serializer):
    variant = serializers.PrimaryKeyRelatedField(
        queryset=ProductVariant.objects.select_related('product').all()
    )
    quantity = serializers.IntegerField(min_value=1)

    def validate_variant(self, variant):
        if not variant.product.is_published or not variant.product.available:
            raise serializers.ValidationError(
                "This product is currently unavailable."
            )
        return variant


class OrderItemReadSerializer(serializers.ModelSerializer):
    subtotal = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True
    )

    class Meta:
        model = OrderItem
        fields = [
            'product_name',
            'sku',
            'size',
            'color',
            'unit_price',
            'quantity',
            'subtotal',
        ]


class OrderReadSerializer(serializers.ModelSerializer):
    items = OrderItemReadSerializer(many=True, read_only=True)
    total_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True
    )

    class Meta:
        model = Order
        fields = [
            'id',
            'status',
            'payment_status',
            'recipient_name',
            'phone_number',
            'delivery_address',
            'city',
            'county',
            'items',
            'total_amount',
            'created_at',
        ]

class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemInputSerializer(
        many=True,
        allow_empty=False
    )

    recipient_name = serializers.CharField(
        max_length=150,
        required=True,
        allow_blank=False
    )
    phone_number = serializers.CharField(
        max_length=20,
        required=True,
        allow_blank=False
    )
    delivery_address = serializers.CharField(
        required=True,
        allow_blank=False
    )
    city = serializers.CharField(
        max_length=100,
        required=True,
        allow_blank=False
    )
    county = serializers.CharField(
        max_length=100,
        required=True,
        allow_blank=False
    )

    class Meta:
        model = Order
        fields = [
            'recipient_name',
            'phone_number',
            'delivery_address',
            'city',
            'county',
            'items',
        ]

    def validate_items(self, items):
        variant_ids = [item['variant'].id for item in items]

        if len(variant_ids) != len(set(variant_ids)):
            raise serializers.ValidationError(
                "Each product variant should appear only once."
            )

        return items

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        user = validated_data.pop('user', None)

        variant_ids = [item['variant'].id for item in items_data]

        stock_records = Stock.objects.select_for_update().filter(
            variant_id__in=variant_ids
        ).order_by('variant_id')

        stock_by_variant = {
            stock.variant_id: stock for stock in stock_records
        }

        for item in items_data:
            variant = item['variant']
            quantity = item['quantity']
            stock = stock_by_variant.get(variant.id)

            if stock is None:
                raise serializers.ValidationError({
                    'items': f'No stock record exists for {variant.sku}.'
                })

            if stock.quantity < quantity:
                raise serializers.ValidationError({
                    'items': f'Insufficient stock for {variant.sku}.'
                })

        order = Order.objects.create(user=user, **validated_data)

        for item in items_data:
            variant = item['variant']
            quantity = item['quantity']
            stock = stock_by_variant[variant.id]

            price = (
                variant.price
                if variant.price is not None
                else variant.product.price
            )

            OrderItem.objects.create(
                order=order,
                variant=variant,
                product_name=variant.product.name,
                sku=variant.sku,
                size=variant.size,
                color=variant.color,
                unit_price=price,
                quantity=quantity,
            )

            stock.quantity -= quantity
            stock.save(update_fields=['quantity', 'updated_at'])

        return order

    class Meta:
        model = Order
        fields = [
            'recipient_name',
            'phone_number',
            'delivery_address',
            'city',
            'county',
            'items',
        ]

    def validate_items(self, items):
        variant_ids = [item['variant'].id for item in items]

        if len(variant_ids) != len(set(variant_ids)):
            raise serializers.ValidationError(
                "Each product variant should appear only once."
            )

        return items

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        user = validated_data.pop('user', None)

        variant_ids = [
            item['variant'].id for item in items_data
        ]

        # Lock stock records while processing the order.
        stock_records = Stock.objects.select_for_update().filter(
            variant_id__in=variant_ids
        ).order_by('variant_id')

        stock_by_variant = {
            stock.variant_id: stock for stock in stock_records
        }

        # Check that every requested item has sufficient stock.
        for item in items_data:
            variant = item['variant']
            quantity = item['quantity']

            stock = stock_by_variant.get(variant.id)

            if stock is None:
                raise serializers.ValidationError({
                    'items': f'No stock record exists for {variant.sku}.'
                })

            if stock.quantity < quantity:
                raise serializers.ValidationError({
                    'items': f'Insufficient stock for {variant.sku}.'
                })

        order = Order.objects.create(
            user=user,
            **validated_data
        )

        for item in items_data:
            variant = item['variant']
            quantity = item['quantity']
            stock = stock_by_variant[variant.id]

            price = (
                variant.price
                if variant.price is not None
                else variant.product.price
            )

            OrderItem.objects.create(
                order=order,
                variant=variant,
                product_name=variant.product.name,
                sku=variant.sku,
                size=variant.size,
                color=variant.color,
                unit_price=price,
                quantity=quantity,
            )

            stock.quantity -= quantity
            stock.save(update_fields=['quantity', 'updated_at'])

        return order
