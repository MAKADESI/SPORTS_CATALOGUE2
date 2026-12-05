from django.test import TestCase
from django.contrib.auth import get_user_model
from datetime import timedelta
from django.utils import timezone
from django.db import IntegrityError, transaction
from unittest.mock import patch

from apps.accounts.models import (
    CustomerProfile,
    EmailVerificationToken,
    DeliveryAddress,
)

User = get_user_model()

class CustomerProfileTests(TestCase):
    def test_customer_profile_creation(self):
        user = User.objects.create_user(
            username='testcustomer',
            email='customer@example.com',
            password='TestPassword123!'
        )

        profile = CustomerProfile.objects.create(
            user=user,
            phone_number='0712345678'
        )

        self.assertEqual(profile.user, user)
        self.assertEqual(profile.phone_number, '0712345678')
        self.assertFalse(profile.email_verified)

    def test_customer_profile_deleted_with_user(self):
        user = User.objects.create_user(
            username='deletecustomer',
            email='delete@example.com',
            password='TestPassword123!'
        )

        profile = CustomerProfile.objects.create(user=user)

        user.delete()

        self.assertFalse(
            CustomerProfile.objects.filter(pk=profile.pk).exists()
        )

    def test_email_verification_token_creation(self):
        user = User.objects.create_user(
            username='tokenuser',
            email='token@example.com',
            password='TestPassword123!'
        )

        token = EmailVerificationToken.objects.create(
            user=user
        )

        self.assertEqual(token.user, user)
        self.assertIsNotNone(token.token)
        self.assertFalse(token.is_expired)

    def test_email_verification_token_expires_after_24_hours(self):
        user = User.objects.create_user(
            username='expiryuser',
            email='expiry@example.com',
            password='TestPassword123!'
        )

        before_creation = timezone.now()

        token = EmailVerificationToken.objects.create(
            user=user
        )

        expected_expiry = before_creation + timedelta(hours=24)

        self.assertAlmostEqual(
            token.expires_at.timestamp(),
            expected_expiry.timestamp(),
            delta=2
        )

    def test_email_verification_token_detects_expiry(self):
        user = User.objects.create_user(
            username='expireduser',
            email='expired@example.com',
            password='TestPassword123!'
        )

        token = EmailVerificationToken.objects.create(
            user=user,
            expires_at=timezone.now() - timedelta(hours=1)
        )

        self.assertTrue(token.is_expired)

    def test_email_verification_tokens_are_unique(self):
        user1 = User.objects.create_user(
            username='userone',
            email='one@example.com',
            password='TestPassword123!'
        )

        user2 = User.objects.create_user(
            username='usertwo',
            email='two@example.com',
            password='TestPassword123!'
        )

        token1 = EmailVerificationToken.objects.create(user=user1)
        token2 = EmailVerificationToken.objects.create(user=user2)

        self.assertNotEqual(token1.token, token2.token)

    def test_delivery_address_creation(self):
        user = User.objects.create_user(
            username='addressuser',
            email='address@example.com',
            password='TestPassword123!'
        )

        address = DeliveryAddress.objects.create(
            user=user,
            recipient_name='Test Customer',
            phone_number='0712345678',
            address_line_1='123 Test Street',
            city='Nairobi',
            county='Nairobi',
            is_default=True
        )

        self.assertEqual(address.user, user)
        self.assertEqual(address.city, 'Nairobi')
        self.assertTrue(address.is_default)

    def test_user_can_have_multiple_delivery_addresses(self):
        user = User.objects.create_user(
            username='multiaddress',
            email='multi@example.com',
            password='TestPassword123!'
        )

        address1 = DeliveryAddress.objects.create(
            user=user,
            recipient_name='Test Customer',
            phone_number='0712345678',
            address_line_1='First Street',
            city='Nairobi',
            county='Nairobi'
        )

        address2 = DeliveryAddress.objects.create(
            user=user,
            recipient_name='Test Customer',
            phone_number='0712345678',
            address_line_1='Second Street',
            city='Mombasa',
            county='Mombasa'
        )

        self.assertEqual(
            DeliveryAddress.objects.filter(user=user).count(),
            2
        )
    def test_user_cannot_have_two_default_addresses(self):
        user = User.objects.create_user(
            username='defaultuser',
            email='default@example.com',
            password='TestPassword123!'
        )

        DeliveryAddress.objects.create(
            user=user,
            recipient_name='Test Customer',
            phone_number='0712345678',
            address_line_1='First Street',
            city='Nairobi',
            county='Nairobi',
            is_default=True
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DeliveryAddress.objects.create(
                    user=user,
                    recipient_name='Test Customer',
                    phone_number='0712345678',
                    address_line_1='Second Street',
                    city='Mombasa',
                    county='Mombasa',
                    is_default=True
                )

    def test_delivery_addresses_deleted_with_user(self):
        user = User.objects.create_user(
            username='addressdelete',
            email='addressdelete@example.com',
            password='TestPassword123!'
        )

        DeliveryAddress.objects.create(
            user=user,
            recipient_name='Test Customer',
            phone_number='0712345678',
            address_line_1='First Street',
            city='Nairobi',
            county='Nairobi'
        )

        DeliveryAddress.objects.create(
            user=user,
            recipient_name='Test Customer',
            phone_number='0712345678',
            address_line_1='Second Street',
            city='Mombasa',
            county='Mombasa'
        )

        user.delete()

        self.assertEqual(
            DeliveryAddress.objects.filter(user_id=user.pk).count(),
            0
        )
    @patch('apps.accounts.serializers.send_verification_email')
    def test_customer_registration(self, mock_send_email):

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.client.post(
                '/api/accounts/register/',
                {
                    'email': 'newcustomer@example.com',
                    'password': 'StrongPassword!482',
                    'phone_number': '0712345678'
                },
                format='json'
            )

        self.assertEqual(response.status_code, 201)

        user = User.objects.get(email='newcustomer@example.com')

        self.assertFalse(user.is_active)

        self.assertEqual(
            user.customer_profile.phone_number,
            '0712345678'
        )

        self.assertTrue(
            EmailVerificationToken.objects.filter(user=user).exists()
        )

        self.assertEqual(len(callbacks), 1)
        mock_send_email.assert_called_once()

    @patch('apps.accounts.serializers.send_verification_email')
    def test_registration_rejects_duplicate_email(self, mock_send_email):
        self.client.post(
            '/api/accounts/register/',
            {
                'email': 'duplicate@example.com',
                'password': 'StrongPassword!482'
            },
            format='json'
        )

        response = self.client.post(
            '/api/accounts/register/',
            {
                'email': 'DUPLICATE@example.com',
                'password': 'StrongPassword!482'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            User.objects.filter(email__iexact='duplicate@example.com').count(),
            1
        )

    def test_registration_rejects_weak_password(self):
        response = self.client.post(
            '/api/accounts/register/',
            {
                'email': 'weakpassword@example.com',
                'password': '123'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 400)

        self.assertFalse(
            User.objects.filter(
                email='weakpassword@example.com'
            ).exists()
        )

    def test_email_verification_activates_user(self):
        user = User.objects.create_user(
            username='verifyuser',
            email='verify@example.com',
            password='TestPassword123!',
            is_active=False
        )

        CustomerProfile.objects.create(user=user)

        token = EmailVerificationToken.objects.create(user=user)

        response = self.client.post(
            '/api/accounts/verify-email/',
            {'token': str(token.token)},
            format='json'
        )

        user.refresh_from_db()
        user.customer_profile.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(user.is_active)
        self.assertTrue(user.customer_profile.email_verified)
        self.assertFalse(
            EmailVerificationToken.objects.filter(user=user).exists()
        )

    def test_email_verification_rejects_invalid_token(self):
        response = self.client.post(
            '/api/accounts/verify-email/',
            {'token': '00000000-0000-0000-0000-000000000000'},
            format='json'
        )

        self.assertEqual(response.status_code, 400)

    def test_email_verification_rejects_expired_token(self):
        user = User.objects.create_user(
            username='expiredverify',
            email='expiredverify@example.com',
            password='TestPassword123!',
            is_active=False
        )

        CustomerProfile.objects.create(user=user)

        token = EmailVerificationToken.objects.create(
            user=user,
            expires_at=timezone.now() - timedelta(hours=1)
        )

        response = self.client.post(
            '/api/accounts/verify-email/',
            {'token': str(token.token)},
            format='json'
        )

        user.refresh_from_db()

        self.assertEqual(response.status_code, 400)
        self.assertFalse(user.is_active)
        self.assertFalse(
            EmailVerificationToken.objects.filter(pk=token.pk).exists()
        )

    def test_verified_user_can_login_with_email(self):
        user = User.objects.create_user(
            username='loginuser',
            email='login@example.com',
            password='StrongPassword!482',
            is_active=True
        )

        CustomerProfile.objects.create(
            user=user,
            email_verified=True
        )

        response = self.client.post(
            '/api/accounts/token/',
            {
                'email': 'login@example.com',
                'password': 'StrongPassword!482'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_unverified_user_cannot_login(self):
        user = User.objects.create_user(
            username='inactiveuser',
            email='inactive@example.com',
            password='StrongPassword!482',
            is_active=False
        )

        CustomerProfile.objects.create(user=user)

        response = self.client.post(
            '/api/accounts/token/',
            {
                'email': 'inactive@example.com',
                'password': 'StrongPassword!482'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 401)

    def test_login_rejects_incorrect_password(self):
        user = User.objects.create_user(
            username='wrongpassuser',
            email='wrongpass@example.com',
            password='CorrectPassword!482',
            is_active=True
        )

        response = self.client.post(
            '/api/accounts/token/',
            {
                'email': 'wrongpass@example.com',
                'password': 'WrongPassword!482'
            },
            format='json'
        )

        self.assertEqual(response.status_code, 401)

    def test_authenticated_user_can_view_own_profile(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='profileuser',
            email='profile@example.com',
            password='TestPassword123!',
            is_active=True
        )

        CustomerProfile.objects.create(
            user=user,
            phone_number='0712345678'
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.get('/api/accounts/profile/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['email'], 'profile@example.com')
        self.assertEqual(response.data['phone_number'], '0712345678')

    def test_unauthenticated_user_cannot_view_profile(self):
        response = self.client.get('/api/accounts/profile/')

        self.assertEqual(response.status_code, 401)

    def test_authenticated_user_can_update_phone_number(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='updateuser',
            email='update@example.com',
            password='TestPassword123!',
            is_active=True
        )

        CustomerProfile.objects.create(
            user=user,
            phone_number='0711111111'
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.patch(
            '/api/accounts/profile/',
            {'phone_number': '0722222222'},
            format='json'
        )

        user.customer_profile.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            user.customer_profile.phone_number,
            '0722222222'
        )

    def test_customer_cannot_change_email_verified_status(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='verificationupdate',
            email='verificationupdate@example.com',
            password='TestPassword123!',
            is_active=True
        )

        CustomerProfile.objects.create(
            user=user,
            email_verified=False
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.patch(
            '/api/accounts/profile/',
            {'email_verified': True},
            format='json'
        )

        user.customer_profile.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertFalse(user.customer_profile.email_verified)

    def test_authenticated_user_can_create_delivery_address(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='addressapi',
            email='addressapi@example.com',
            password='TestPassword123!',
            is_active=True
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(
            '/api/accounts/addresses/',
            {
                'recipient_name': 'Test Customer',
                'phone_number': '0712345678',
                'address_line_1': '123 Test Street',
                'city': 'Nairobi',
                'county': 'Nairobi',
                'is_default': True
            },
            format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            DeliveryAddress.objects.filter(user=user).count(),
            1
        )

    def test_user_can_only_see_own_delivery_addresses(self):
        from rest_framework.test import APIClient

        user1 = User.objects.create_user(
            username='ownerone',
            email='ownerone@example.com',
            password='TestPassword123!',
            is_active=True
        )

        user2 = User.objects.create_user(
            username='ownertwo',
            email='ownertwo@example.com',
            password='TestPassword123!',
            is_active=True
        )

        DeliveryAddress.objects.create(
            user=user1,
            recipient_name='Customer One',
            phone_number='0711111111',
            address_line_1='First Street',
            city='Nairobi',
            county='Nairobi'
        )

        DeliveryAddress.objects.create(
            user=user2,
            recipient_name='Customer Two',
            phone_number='0722222222',
            address_line_1='Second Street',
            city='Mombasa',
            county='Mombasa'
        )

        client = APIClient()
        client.force_authenticate(user=user1)

        response = client.get('/api/accounts/addresses/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(
            response.data[0]['recipient_name'],
            'Customer One'
        )

    def test_unauthenticated_user_cannot_access_addresses(self):
        response = self.client.get('/api/accounts/addresses/')

        self.assertEqual(response.status_code, 401)

    def test_new_default_address_replaces_previous_default(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='defaultuser',
            email='defaultuser@example.com',
            password='TestPassword123!',
            is_active=True
        )

        old_address = DeliveryAddress.objects.create(
            user=user,
            recipient_name='Old Address',
            phone_number='0711111111',
            address_line_1='Old Street',
            city='Nairobi',
            county='Nairobi',
            is_default=True
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.post(
            '/api/accounts/addresses/',
            {
                'recipient_name': 'New Address',
                'phone_number': '0722222222',
                'address_line_1': 'New Street',
                'city': 'Mombasa',
                'county': 'Mombasa',
                'is_default': True
            },
            format='json'
        )

        self.assertEqual(response.status_code, 201)

        old_address.refresh_from_db()
        self.assertFalse(old_address.is_default)

        self.assertEqual(
            DeliveryAddress.objects.filter(
                user=user,
                is_default=True
            ).count(),
            1
        )

    def test_user_cannot_access_another_users_address(self):
        from rest_framework.test import APIClient

        owner = User.objects.create_user(
            username='addressowner',
            email='owner@example.com',
            password='TestPassword123!'
        )

        other_user = User.objects.create_user(
            username='otheruser',
            email='other@example.com',
            password='TestPassword123!'
        )

        address = DeliveryAddress.objects.create(
            user=owner,
            recipient_name='Owner',
            phone_number='0711111111',
            address_line_1='Owner Street',
            city='Nairobi',
            county='Nairobi'
        )

        client = APIClient()
        client.force_authenticate(user=other_user)

        response = client.get(
            f'/api/accounts/addresses/{address.id}/'
        )

        self.assertEqual(response.status_code, 404)

    def test_user_can_update_own_delivery_address(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='updateuser',
            email='update@example.com',
            password='TestPassword123!'
        )

        address = DeliveryAddress.objects.create(
            user=user,
            recipient_name='Old Name',
            phone_number='0711111111',
            address_line_1='Old Street',
            city='Nairobi',
            county='Nairobi'
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.patch(
            f'/api/accounts/addresses/{address.id}/',
            {'recipient_name': 'Updated Name'},
            format='json'
        )

        self.assertEqual(response.status_code, 200)

        address.refresh_from_db()
        self.assertEqual(address.recipient_name, 'Updated Name')

    def test_user_can_delete_own_delivery_address(self):
        from rest_framework.test import APIClient

        user = User.objects.create_user(
            username='deleteuser',
            email='delete@example.com',
            password='TestPassword123!'
        )

        address = DeliveryAddress.objects.create(
            user=user,
            recipient_name='Customer',
            phone_number='0711111111',
            address_line_1='Test Street',
            city='Nairobi',
            county='Nairobi'
        )

        client = APIClient()
        client.force_authenticate(user=user)

        response = client.delete(
            f'/api/accounts/addresses/{address.id}/'
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            DeliveryAddress.objects.filter(id=address.id).exists()
        )

    def test_user_cannot_delete_another_users_address(self):
        from rest_framework.test import APIClient

        owner = User.objects.create_user(
            username='deleteowner',
            email='deleteowner@example.com',
            password='TestPassword123!'
        )

        other_user = User.objects.create_user(
            username='deleteother',
            email='deleteother@example.com',
            password='TestPassword123!'
        )

        address = DeliveryAddress.objects.create(
            user=owner,
            recipient_name='Owner',
            phone_number='0711111111',
            address_line_1='Owner Street',
            city='Nairobi',
            county='Nairobi'
        )

        client = APIClient()
        client.force_authenticate(user=other_user)

        response = client.delete(
            f'/api/accounts/addresses/{address.id}/'
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            DeliveryAddress.objects.filter(id=address.id).exists()
        )
