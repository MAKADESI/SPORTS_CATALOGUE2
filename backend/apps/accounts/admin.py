from django.contrib import admin
from .models import CustomerProfile, DeliveryAddress, EmailVerificationToken

@admin.register(EmailVerificationToken)
class EmailVerificationTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'token', 'created_at', 'expires_at')
    search_fields = ('user__email',)
    readonly_fields = ('token', 'created_at')

@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone_number', 'created_at')
    search_fields = ('user__username', 'user__email', 'phone_number')
    list_filter = ('created_at',)

@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(admin.ModelAdmin):
    list_display = (
        'recipient_name',
        'user',
        'phone_number',
        'city',
        'county',
        'is_default',
    )

    search_fields = (
        'recipient_name',
        'user__username',
        'user__email',
        'phone_number',
        'city',
        'county',
    )

    list_filter = ('is_default', 'county', 'city')