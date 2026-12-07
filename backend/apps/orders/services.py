from django.db import transaction
from rest_framework.exceptions import ValidationError

from apps.inventory.models import Stock
from apps.orders.models import Order, OrderItem


@transaction.atomic
def cancel_order(order_id, *, customer=None, staff=False):
    if (customer is None and not staff) or (customer is not None and staff):
        raise ValidationError(
            "Specify either a customer or a staff cancellation."
        )

    order = Order.objects.select_for_update().get(pk=order_id)

    if order.status == Order.Status.CANCELLED:
        raise ValidationError("This order has already been cancelled.")

    if customer is not None:
        if order.user_id != customer.id:
            raise ValidationError("You cannot cancel this order.")

        if order.status != Order.Status.PENDING:
            raise ValidationError(
                "Only pending orders can be cancelled."
            )

    if staff and order.status in [
        Order.Status.SHIPPED,
        Order.Status.DELIVERED,
    ]:
        raise ValidationError(
            "Shipped or delivered orders cannot be cancelled."
        )

    items = list(
        OrderItem.objects.filter(order=order).order_by('variant_id')
    )

    stock_records = Stock.objects.select_for_update().filter(
        variant_id__in=[item.variant_id for item in items]
    ).order_by('variant_id')

    stock_by_variant = {
        stock.variant_id: stock for stock in stock_records
    }

    for item in items:
        stock = stock_by_variant.get(item.variant_id)

        if stock is None:
            raise ValidationError(
                f"Stock record missing for {item.sku}."
            )

        stock.quantity += item.quantity
        stock.save(update_fields=['quantity', 'updated_at'])

    order.status = Order.Status.CANCELLED
    order.save(update_fields=['status', 'updated_at'])

    return order
