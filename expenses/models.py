from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.timezone import now


class Category(models.Model):
    EXPENSE = "expense"
    INCOME = "income"
    KIND_CHOICES = (
        (EXPENSE, "Expense"),
        (INCOME, "Income"),
    )

    name = models.CharField(max_length=255)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default=EXPENSE)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="finance_categories",
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ("kind", "name")

    def __str__(self):
        return self.name


class Expense(models.Model):
    amount = models.DecimalField(
        max_digits=30,
        decimal_places=12,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    legacy_amount = models.FloatField(null=True, blank=True)
    title = models.CharField(max_length=150, blank=True, default="")
    date = models.DateField(default=now)
    description = models.TextField()
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses",
        limit_choices_to={"kind": Category.EXPENSE},
    )
    legacy_category = models.CharField(max_length=255, blank=True, null=True)
    payment_method = models.CharField(max_length=50, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-date", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="expense_amount_positive",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.title:
            self.title = self.description[:150]
        if self.category_id:
            self.legacy_category = self.category.name
        self.updated_at = timezone.now()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {
                "updated_at",
                "title",
                "legacy_category",
            }
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.title or self.description[:150]


class Income(models.Model):
    amount = models.DecimalField(
        max_digits=30,
        decimal_places=12,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    date = models.DateField(default=now)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="income_records",
        limit_choices_to={"kind": Category.INCOME},
    )
    payment_method = models.CharField(max_length=50, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-date", "-pk")
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="income_amount_positive",
            ),
        ]

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"updated_at"}
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Budget(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="budgets",
        limit_choices_to={"kind": Category.EXPENSE},
    )
    amount = models.DecimalField(
        max_digits=30,
        decimal_places=12,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ("-year", "-month", "category__name")
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="budget_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(month__gte=1) & Q(month__lte=12),
                name="budget_month_in_range",
            ),
            models.UniqueConstraint(
                fields=("owner", "year", "month"),
                condition=Q(category__isnull=True),
                name="unique_overall_budget_per_month",
            ),
            models.UniqueConstraint(
                fields=("owner", "year", "month", "category"),
                condition=Q(category__isnull=False),
                name="unique_category_budget_per_month",
            ),
        ]

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"updated_at"}
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.owner} budget for {self.year:04d}-{self.month:02d}"