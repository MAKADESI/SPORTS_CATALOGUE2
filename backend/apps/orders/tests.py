
from decimal import Decimal

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.core.exceptions import ValidationError

from apps.catalog.models import Category, Brand, Product, ProductVariant
from apps.orders.models import Order, OrderItem

from apps.inventory.models import Stock
from rest_framework.test import APIClient

User = get_user_model()


class OrderModelTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='ordercustomer',
            email='customer@example.com',
            password='TestPassword123!'
        )

        category = Category.objects.create(
            name='Football Jerseys',
            slug='football-jerseys'
        )

        brand = Brand.objects.create(
            name='Nike',
            slug='nike'
        )

        product = Product.objects.create(
            name='Nike Football Jersey',
            slug='nike-football-jersey',
            category=category,
            brand=brand,
            price=Decimal('2500.00')
        )

        self.variant = ProductVariant.objects.create(
            product=product,
            sku='NIKE-JERSEY-M',
            size='M',
            color='Black'
        )

    def test_order_item_rejects_zero_quantity(self):
        order = Order.objects.create()

        item = OrderItem(
            order=order,
            variant=self.variant,
            product_name='Nike Football Jersey',
            sku='NIKE-JERSEY-M',
            unit_price=Decimal('2500.00'),
            quantity=0
        )

        with self.assertRaises(ValidationError):
            item.full_clean()

    def test_registered_customer_can_create_order(self):
        order = Order.objects.create(user=self.user)

        self.assertEqual(order.user, self.user)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(
            order.payment_status,
            Order.PaymentStatus.UNPAID
        )

    def test_guest_can_create_order(self):
        order = Order.objects.create()

        self.assertIsNone(order.user)

    def test_order_can_contain_multiple_items(self):
        order = Order.objects.create()

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name='Nike Football Jersey',
            sku='NIKE-JERSEY-M',
            size='M',
            color='Black',
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.assertEqual(order.items.count(), 1)

    def test_item_subtotal_is_calculated_correctly(self):
        order = Order.objects.create()

        item = OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name='Nike Football Jersey',
            sku='NIKE-JERSEY-M',
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.assertEqual(item.subtotal, Decimal('5000.00'))

    def test_order_total_is_calculated_correctly(self):
        order = Order.objects.create()

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name='Nike Football Jersey',
            sku='NIKE-JERSEY-M',
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.assertEqual(order.total_amount, Decimal('5000.00'))

    def test_empty_order_total_is_zero(self):
        order = Order.objects.create()

        self.assertEqual(order.total_amount, Decimal('0.00'))

    def test_variant_cannot_be_deleted_when_used_in_order(self):
        order = Order.objects.create()

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name='Nike Football Jersey',
            sku='NIKE-JERSEY-M',
            unit_price=Decimal('2500.00'),
            quantity=1
        )

        with self.assertRaises(ProtectedError):
            self.variant.delete()

    def test_deleting_order_deletes_its_items(self):
        order = Order.objects.create()

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name='Nike Football Jersey',
            sku='NIKE-JERSEY-M',
            unit_price=Decimal('2500.00'),
            quantity=1
        )

        order.delete()

        self.assertEqual(OrderItem.objects.count(), 0)


class OrderAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username='api_customer',
            email='api@example.com',
            password='TestPassword123!'
        )

        category = Category.objects.create(
            name='API Jerseys',
            slug='api-jerseys'
        )

        brand = Brand.objects.create(
            name='API Nike',
            slug='api-nike'
        )

        self.product = Product.objects.create(
            name='API Football Jersey',
            slug='api-football-jersey',
            category=category,
            brand=brand,
            price=Decimal('2500.00'),
            available=True,
            is_published=True
        )

        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku='API-JERSEY-M',
            size='M',
            color='Black'
        )

        self.stock = Stock.objects.create(
            variant=self.variant,
            quantity=10
        )

        self.payload = {
            'recipient_name': 'Test Customer',
            'phone_number': '0712345678',
            'delivery_address': 'Test Street',
            'city': 'Nairobi',
            'county': 'Nairobi',
            'items': [
                {
                    'variant': self.variant.id,
                    'quantity': 2
                }
            ]
        }

    def test_guest_can_place_order(self):
        response = self.client.post(
            '/api/orders/',
            self.payload,
            format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)
        self.assertIsNone(Order.objects.first().user)

    def test_authenticated_customer_can_place_order(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            '/api/orders/',
            self.payload,
            format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.first().user, self.user)

    def test_checkout_deducts_stock(self):
        response = self.client.post(
            '/api/orders/',
            self.payload,
            format='json'
        )

        self.assertEqual(response.status_code, 201)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 8)

    def test_insufficient_stock_rejects_order(self):
        self.payload['items'][0]['quantity'] = 11

        response = self.client.post(
            '/api/orders/',
            self.payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

    def test_unpublished_product_cannot_be_ordered(self):
        self.product.is_published = False
        self.product.save()

        response = self.client.post(
            '/api/orders/',
            self.payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_duplicate_variants_are_rejected(self):
        self.payload['items'].append({
            'variant': self.variant.id,
            'quantity': 1
        })

        response = self.client.post(
            '/api/orders/',
            self.payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_customer_cannot_view_another_customers_order(self):
        order = Order.objects.create(user=self.user)

        another_user = User.objects.create_user(
            username='another_customer',
            password='TestPassword123!'
        )

        self.client.force_authenticate(user=another_user)

        response = self.client.get(
            f'/api/orders/{order.id}/'
        )

        self.assertEqual(response.status_code, 404)

    def test_guest_cannot_retrieve_existing_order(self):
        order = Order.objects.create(user=self.user)

        response = self.client.get(
            f'/api/orders/{order.id}/'
        )

        self.assertEqual(response.status_code, 401)

    def test_empty_items_are_rejected(self):
        payload = self.payload.copy()
        payload['items'] = []

        response = self.client.post(
            '/api/orders/',
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_missing_delivery_information_is_rejected(self):
        payload = self.payload.copy()
        payload.pop('recipient_name')

        response = self.client.post(
            '/api/orders/',
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_blank_delivery_information_is_rejected(self):
        payload = self.payload.copy()
        payload['phone_number'] = ''

        response = self.client.post(
            '/api/orders/',
            payload,
            format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_staff_can_update_order_status(self):
        staff = User.objects.create_user(
            username='order_staff',
            password='TestPassword123!',
            is_staff=True
        )
        order = Order.objects.create(user=self.user)

        self.client.force_authenticate(user=staff)

        response = self.client.patch(
            f'/api/orders/{order.id}/status/',
            {'status': 'confirmed'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.UNPAID)

    def test_regular_customer_cannot_update_order_status(self):
        order = Order.objects.create(user=self.user)
        self.client.force_authenticate(user=self.user)

        response = self.client.patch(
            f'/api/orders/{order.id}/status/',
            {'status': 'confirmed'},
            format='json'
        )

        self.assertEqual(response.status_code, 403)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)


    def test_customer_can_cancel_pending_order_and_restore_stock(self):
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock.quantity, 10)

    def test_customer_cannot_cancel_another_customers_order(self):
        another_user = User.objects.create_user(
            username='another_customer',
            password='TestPassword123!'
        )
        order = Order.objects.create(user=another_user)

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 404)

    def test_customer_cannot_cancel_confirmed_order(self):
        order = Order.objects.create(
            user=self.user,
            status=Order.Status.CONFIRMED
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 400)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)

    def test_customer_can_cancel_paid_pending_order_without_refund(self):
        order = Order.objects.create(
            user=self.user,
            payment_status=Order.PaymentStatus.PAID
        )
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()

        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(self.stock.quantity, 10)

    def test_cannot_cancel_order_twice_or_restore_stock_twice(self):
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=self.user)

        first_response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )
        self.assertEqual(first_response.status_code, 200)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

        second_response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )
        self.assertEqual(second_response.status_code, 400)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

    def test_staff_can_cancel_order_and_restore_stock(self):
        staff = User.objects.create_user(
            username='cancellation_staff',
            password='TestPassword123!',
            is_staff=True
        )
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=staff)

        response = self.client.patch(
            f'/api/orders/{order.id}/status/',
            {'status': 'cancelled'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock.quantity, 10)

    def test_missing_stock_rolls_back_cancellation_and_restoration(self):
        second_variant = self.variant.__class__.objects.create(
            product=self.product,
            sku='ROLLBACK-TEST-SKU',
            size='L',
            color='Blue'
        )

        order = Order.objects.create(user=self.user)

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )
        OrderItem.objects.create(
            order=order,
            variant=second_variant,
            product_name=self.product.name,
            sku=second_variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=1
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 400)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(self.stock.quantity, 8)

    def test_cannot_cancel_order_twice_or_restore_stock_twice(self):
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=self.user)

        first_response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )
        self.assertEqual(first_response.status_code, 200)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

        second_response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )
        self.assertEqual(second_response.status_code, 400)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

    def test_staff_can_cancel_order_and_restore_stock(self):
        staff = User.objects.create_user(
            username='cancellation_staff',
            password='TestPassword123!',
            is_staff=True
        )
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=staff)

        response = self.client.patch(
            f'/api/orders/{order.id}/status/',
            {'status': 'cancelled'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock.quantity, 10)

    def test_missing_stock_rolls_back_cancellation_and_restoration(self):
        second_variant = self.variant.__class__.objects.create(
            product=self.product,
            sku='ROLLBACK-TEST-SKU',
            size='L',
            color='Blue'
        )

        order = Order.objects.create(user=self.user)

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )
        OrderItem.objects.create(
            order=order,
            variant=second_variant,
            product_name=self.product.name,
            sku=second_variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=1
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 400)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(self.stock.quantity, 8)

    def test_cannot_cancel_order_twice_or_restore_stock_twice(self):
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=self.user)

        first_response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )
        self.assertEqual(first_response.status_code, 200)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

        second_response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )
        self.assertEqual(second_response.status_code, 400)

        self.stock.refresh_from_db()
        self.assertEqual(self.stock.quantity, 10)

    def test_staff_can_cancel_order_and_restore_stock(self):
        staff = User.objects.create_user(
            username='cancellation_staff',
            password='TestPassword123!',
            is_staff=True
        )
        order = Order.objects.create(user=self.user)
        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=staff)

        response = self.client.patch(
            f'/api/orders/{order.id}/status/',
            {'status': 'cancelled'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock.quantity, 10)

    def test_missing_stock_rolls_back_cancellation_and_restoration(self):
        second_variant = self.variant.__class__.objects.create(
            product=self.product,
            sku='ROLLBACK-TEST-SKU',
            size='L',
            color='Blue'
        )

        order = Order.objects.create(user=self.user)

        OrderItem.objects.create(
            order=order,
            variant=self.variant,
            product_name=self.product.name,
            sku=self.variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=2
        )
        OrderItem.objects.create(
            order=order,
            variant=second_variant,
            product_name=self.product.name,
            sku=second_variant.sku,
            unit_price=Decimal('2500.00'),
            quantity=1
        )

        self.stock.quantity = 8
        self.stock.save()
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            f'/api/orders/{order.id}/cancel/'
        )

        self.assertEqual(response.status_code, 400)

        order.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(self.stock.quantity, 8)
