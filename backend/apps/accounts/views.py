from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db import IntegrityError, transaction

from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.permissions import IsAuthenticated
from rest_framework.generics import RetrieveUpdateAPIView

from .models import EmailVerificationToken, DeliveryAddress
from .serializers import (
    CustomerProfileSerializer,
    DeliveryAddressSerializer,
    EmailTokenObtainPairSerializer,
    RegistrationSerializer,
)
# Create your views here.
class RegistrationView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        try:
            return super().create(request, *args, **kwargs)
        except IntegrityError:
            return Response(
                {'email': ['An account with this email already exists.']},
                status=status.HTTP_400_BAD_REQUEST
            )

class EmailTokenObtainPairView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer
    permission_classes = [AllowAny]

class VerifyEmailView(APIView):
    permission_classes = [AllowAny]

    @transaction.atomic
    def post(self, request):
        token_value = request.data.get('token')

        if not token_value:
            return Response(
                {'error': 'Verification token is required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            verification_token = EmailVerificationToken.objects.select_for_update().get(
                token=token_value
            )
        except (ValidationError, ValueError, EmailVerificationToken.DoesNotExist):
            return Response(
                {'error': 'Invalid verification token.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if verification_token.expires_at <= timezone.now():
            verification_token.delete()
            return Response(
                {'error': 'Verification link has expired.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = verification_token.user
        user.customer_profile.email_verified = True
        user.customer_profile.save(update_fields=['email_verified'])

        user.is_active = True
        user.save(update_fields=['is_active'])

        # Invalidate all verification tokens belonging to this user.
        EmailVerificationToken.objects.filter(user=user).delete()

        return Response(
            {'message': 'Email verified successfully. Your account is now active.'},
            status=status.HTTP_200_OK
        )
class CustomerProfileView(RetrieveUpdateAPIView):
    serializer_class = CustomerProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user.customer_profile

class DeliveryAddressListCreateView(generics.ListCreateAPIView):
    serializer_class = DeliveryAddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return DeliveryAddress.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_create(self, serializer):
        if serializer.validated_data.get('is_default', False):
            DeliveryAddress.objects.filter(
                user=self.request.user,
                is_default=True
            ).update(is_default=False)

        serializer.save(user=self.request.user)

class DeliveryAddressDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = DeliveryAddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return DeliveryAddress.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_update(self, serializer):
        if serializer.validated_data.get('is_default', False):
            DeliveryAddress.objects.filter(
                user=self.request.user,
                is_default=True
            ).update(is_default=False)

        serializer.save()
