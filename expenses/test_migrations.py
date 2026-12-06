from datetime import date
from decimal import Decimal

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class LegacyExpenseBackfillTests(TransactionTestCase):
    migrate_from = [("expenses", "0001_initial")]
    migrate_to = [("expenses", "0002_financial_models_and_legacy_backfill")]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        User = old_apps.get_model("auth", "User")
        Expense = old_apps.get_model("expenses", "Expense")

        user = User.objects.create(username="legacy-owner", password="unused")
        Expense.objects.create(
            owner_id=user.pk,
            amount=12.34,
            category="Food",
            date=date(2026, 12, 1),
            description="Grocery shopping",
        )

        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        new_apps = executor.loader.project_state(
            executor.loader.graph.leaf_nodes()
        ).apps
        self.Expense = new_apps.get_model("expenses", "Expense")
        self.Category = new_apps.get_model("expenses", "Category")

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_legacy_amount_and_category_are_preserved_and_linked(self):
        expense = self.Expense.objects.get(description="Grocery shopping")
        self.assertEqual(expense.amount, Decimal("12.340000000000"))
        self.assertEqual(expense.legacy_amount, 12.34)
        self.assertEqual(expense.legacy_category, "Food")
        self.assertEqual(expense.title, "Grocery shopping")
        self.assertEqual(expense.category.name, "Food")
        self.assertEqual(expense.category.kind, "expense")
