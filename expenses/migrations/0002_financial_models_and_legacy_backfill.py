from decimal import Decimal, InvalidOperation

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import migrations, models
from django.db.models import Q


EXPENSE_CATEGORIES = (
    "Food",
    "Shopping",
    "Transportation",
    "Education",
    "Healthcare",
    "Entertainment",
    "Rent",
    "Bills",
    "Travel",
    "Other",
)

INCOME_CATEGORIES = (
    "Salary",
    "Freelancing",
    "Business",
    "Investments",
    "Gift",
    "Other",
)


def backfill_expenses_and_seed_categories(apps, schema_editor):
    database = schema_editor.connection.alias
    Category = apps.get_model("expenses", "Category")
    Expense = apps.get_model("expenses", "Expense")

    for kind, names in (
        ("expense", EXPENSE_CATEGORIES),
        ("income", INCOME_CATEGORIES),
    ):
        for name in names:
            if not Category.objects.using(database).filter(
                owner__isnull=True,
                kind=kind,
                name=name,
            ).exists():
                Category.objects.using(database).create(
                    owner=None,
                    kind=kind,
                    name=name,
                )

    for expense in Expense.objects.using(database).all().iterator():
        try:
            amount = Decimal(str(expense.legacy_amount))
            if not amount.is_finite():
                raise InvalidOperation
            converted_amount = amount.quantize(Decimal("0.000000000001"))
        except (InvalidOperation, TypeError, ValueError):
            raise RuntimeError(
                "Expense amount conversion failed; no data was discarded. "
                "Review existing expense amounts before applying this migration."
            ) from None

        if (
            converted_amount != amount
            or converted_amount <= 0
            or converted_amount >= Decimal("1000000000000000000")
        ):
            raise RuntimeError(
                "An existing expense amount is outside the supported positive "
                "decimal range; no data was discarded. Review the backup before "
                "applying this migration."
            )

        category = None
        legacy_category = (expense.legacy_category or "").strip()
        if legacy_category:
            category = (
                Category.objects.using(database)
                .filter(
                    owner_id=expense.owner_id,
                    kind="expense",
                    name=legacy_category,
                )
                .first()
            )
            if category is None:
                category = (
                    Category.objects.using(database)
                    .filter(
                        owner__isnull=True,
                        kind="expense",
                        name=legacy_category,
                    )
                    .first()
                )
            if category is None:
                category = Category.objects.using(database).create(
                    owner_id=expense.owner_id,
                    kind="expense",
                    name=legacy_category,
                )

        expense.amount = converted_amount
        expense.title = (expense.description or "").strip()[:150] or "Expense"
        expense.category_id = category.pk if category else None
        expense.save(
            using=database,
            update_fields=("amount", "title", "category"),
        )


class Migration(migrations.Migration):
    dependencies = [
        ("expenses", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameField(
            model_name="expense",
            old_name="amount",
            new_name="legacy_amount",
        ),
        migrations.RenameField(
            model_name="expense",
            old_name="category",
            new_name="legacy_category",
        ),
        migrations.AlterField(
            model_name="expense",
            name="legacy_amount",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AlterModelOptions(
            name="category",
            options={"ordering": ("kind", "name"), "verbose_name_plural": "Categories"},
        ),
        migrations.AlterModelOptions(
            name="expense",
            options={"ordering": ("-date", "-pk")},
        ),
        migrations.AddField(
            model_name="category",
            name="created_at",
            field=models.DateTimeField(
                default=django.utils.timezone.now,
                editable=False,
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="kind",
            field=models.CharField(
                choices=[("expense", "Expense"), ("income", "Income")],
                default="expense",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="owner",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="finance_categories",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="expense",
            name="amount",
            field=models.DecimalField(
                decimal_places=12,
                default=Decimal("0.01"),
                max_digits=30,
                validators=[MinValueValidator(Decimal("0.01"))],
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="expense",
            name="category",
            field=models.ForeignKey(
                blank=True,
                limit_choices_to={"kind": "expense"},
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="expenses",
                to="expenses.category",
            ),
        ),
        migrations.AddField(
            model_name="expense",
            name="created_at",
            field=models.DateTimeField(
                default=django.utils.timezone.now,
                editable=False,
            ),
        ),
        migrations.AddField(
            model_name="expense",
            name="notes",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="expense",
            name="payment_method",
            field=models.CharField(blank=True, default="", max_length=50),
        ),
        migrations.AddField(
            model_name="expense",
            name="title",
            field=models.CharField(blank=True, default="", max_length=150),
        ),
        migrations.AddField(
            model_name="expense",
            name="updated_at",
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.CreateModel(
            name="Income",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "amount",
                    models.DecimalField(
                        decimal_places=12,
                        max_digits=30,
                        validators=[MinValueValidator(Decimal("0.01"))],
                    ),
                ),
                ("title", models.CharField(max_length=150)),
                ("description", models.TextField(blank=True, default="")),
                ("date", models.DateField(default=django.utils.timezone.now)),
                ("payment_method", models.CharField(blank=True, default="", max_length=50)),
                ("notes", models.TextField(blank=True, default="")),
                (
                    "created_at",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                ("updated_at", models.DateTimeField(default=django.utils.timezone.now)),
                (
                    "category",
                    models.ForeignKey(
                        blank=True,
                        limit_choices_to={"kind": "income"},
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="income_records",
                        to="expenses.category",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ("-date", "-pk")},
        ),
        migrations.CreateModel(
            name="Budget",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("year", models.PositiveSmallIntegerField()),
                (
                    "month",
                    models.PositiveSmallIntegerField(
                        validators=[MinValueValidator(1), MaxValueValidator(12)]
                    ),
                ),
                (
                    "amount",
                    models.DecimalField(
                        decimal_places=12,
                        max_digits=30,
                        validators=[MinValueValidator(Decimal("0.01"))],
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(default=django.utils.timezone.now, editable=False),
                ),
                ("updated_at", models.DateTimeField(default=django.utils.timezone.now)),
                (
                    "category",
                    models.ForeignKey(
                        blank=True,
                        limit_choices_to={"kind": "expense"},
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="budgets",
                        to="expenses.category",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ("-year", "-month", "category__name")},
        ),
        migrations.RunPython(backfill_expenses_and_seed_categories, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="expense",
            constraint=models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="expense_amount_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="income",
            constraint=models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="income_amount_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="budget",
            constraint=models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="budget_amount_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="budget",
            constraint=models.CheckConstraint(
                condition=Q(month__gte=1) & Q(month__lte=12),
                name="budget_month_in_range",
            ),
        ),
        migrations.AddConstraint(
            model_name="budget",
            constraint=models.UniqueConstraint(
                condition=Q(category__isnull=True),
                fields=("owner", "year", "month"),
                name="unique_overall_budget_per_month",
            ),
        ),
        migrations.AddConstraint(
            model_name="budget",
            constraint=models.UniqueConstraint(
                condition=Q(category__isnull=False),
                fields=("owner", "year", "month", "category"),
                name="unique_category_budget_per_month",
            ),
        ),
    ]
