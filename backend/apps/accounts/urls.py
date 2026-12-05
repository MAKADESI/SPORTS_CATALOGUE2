from django.urls import path
from rest_framework_simplejwt.views import TokenBlacklistView

from .views import (
    RegistrationView,
    VerifyEmailView,
    CustomerProfileView,
    DeliveryAddressListCreateView,
    DeliveryAddressDetailView,
)



urlpatterns = [
    path('register/', RegistrationView.as_view(), name='register'),
    path('verify-email/', VerifyEmailView.as_view(), name='verify-email'),
    path('logout/', TokenBlacklistView.as_view(), name='logout'),
    path('profile/', CustomerProfileView.as_view(), name='customer-profile'),
    path(
    'addresses/<int:pk>/',
    DeliveryAddressDetailView.as_view(),
    name='delivery-address-detail'
),
    path(
    'addresses/',
    DeliveryAddressListCreateView.as_view(),
    name='delivery-address-list'
),

]


