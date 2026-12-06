from django.contrib import admin
from .models import Budget, Category, Expense, Income


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "owner", "created_at")
    list_filter = ("kind",)
    search_fields = ("name", "owner__username")


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("title", "amount", "date", "category", "owner")
    list_filter = ("date", "category")
    search_fields = ("title", "description", "owner__username")
    readonly_fields = ("legacy_amount", "legacy_category")


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ("title", "amount", "date", "category", "owner")
    list_filter = ("date", "category")
    search_fields = ("title", "description", "owner__username")


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("owner", "year", "month", "category", "amount")
    list_filter = ("year", "month", "category")
    search_fields = ("owner__username", "category__name")