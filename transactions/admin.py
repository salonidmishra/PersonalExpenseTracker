from django.contrib import admin
from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'transaction_type',
        'amount',
        'category',
        'date',
    )

    list_filter = (
        'transaction_type',
        'category',
        'date',
    )

    search_fields = (
        'description',
        'category',
    )

    ordering = ('-date',)
