import uuid
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import CustomerProfile, EmailVerificationToken
from .utils import send_verification_email
from .models import DeliveryAddress


User = get_user_model()


class RegistrationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        validators=[validate_password]
    )
    phone_number = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True
    )

    def validate_email(self, value):
        email = value.strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "An account with this email already exists."
            )

        return email

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data['email']
        password = validated_data['password']
        phone_number = validated_data.get('phone_number', '')

        user = User.objects.create_user(
            username=uuid.uuid4().hex,
            email=email,
            password=password,
            is_active=False
        )

        CustomerProfile.objects.create(
            user=user,
            phone_number=phone_number
        )
        verification_token = EmailVerificationToken.objects.create(user=user)
        transaction.on_commit(
            lambda: send_verification_email(user, verification_token.token)
        )
        def send_email_safely():
            try:
                send_verification_email(user, verification_token.token)
            except Exception:
                import logging
                logging.exception("Failed to send verification email.")

        transaction.on_commit(send_email_safely)

        return user
class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = User.EMAIL_FIELD

class CustomerProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(
        source='user.email',
        read_only=True    
    )

    class Meta:
        model = CustomerProfile
        fields = ['email', 'phone_number', 'email_verified']
        read_only_fields = ['email_verified']
class DeliveryAddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryAddress
        fields = [
            'id',
            'recipient_name',
            'phone_number',
            'address_line_1',
            'address_line_2',
            'city',
            'county',
            'postal_code',
            'is_default',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    