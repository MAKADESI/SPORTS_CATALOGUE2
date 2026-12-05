from django.contrib import admin
from apps.orders.models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        'product_name',
        'sku',
        'size',
        'color',
        'unit_price',
        'quantity',
    )
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'recipient_name',
        'phone_number',
        'status',
        'payment_status',
        'created_at',
    )

    list_filter = (
        'status',
        'payment_status',
        'created_at',
    )

    search_fields = (
        'id',
        'recipient_name',
        'phone_number',
        'user__email',
    )

    readonly_fields = (
        'created_at',
        'updated_at',
    )

    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'order',
        'product_name',
        'sku',
        'quantity',
        'unit_price',
    )

    search_fields = (
        'product_name',
        'sku',
        'order__id',
    )

    readonly_fields = (
        'order',
        'variant',
        'product_name',
        'sku',
        'size',
        'color',
        'unit_price',
        'quantity',
    )