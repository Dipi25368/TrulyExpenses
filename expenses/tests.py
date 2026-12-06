from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Budget, Category, Expense, Income

User = get_user_model()


class PublicHomeTests(TestCase):
    def test_homepage_is_public_and_has_account_actions(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Manage your money with clarity")
        self.assertContains(response, reverse("register"))
        self.assertContains(response, reverse("login"))

    def test_dashboard_remains_private(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('dashboard')}",
        )


class ExpenseAccessAndCrudTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="owner", password="Safe-pass-172!")
        self.other_user = User.objects.create_user(
            username="other", password="Safe-pass-172!"
        )
        self.category = Category.objects.create(
            name="Food",
            owner=self.user,
            kind=Category.EXPENSE,
        )
        self.other_category = Category.objects.create(
            name="Shopping",
            owner=self.other_user,
            kind=Category.EXPENSE,
        )
        self.client.login(username="owner", password="Safe-pass-172!")

    def test_expense_crud_is_scoped_to_the_authenticated_owner(self):
        own_expense = Expense.objects.create(
            owner=self.user,
            amount="25.50",
            title="Lunch",
            description="Lunch",
            category=self.category,
            date="2026-12-01",
        )
        other_expense = Expense.objects.create(
            owner=self.other_user,
            amount="80.00",
            title="Private purchase",
            description="Private purchase",
            category=self.other_category,
            date="2026-12-02",
        )

        listing = self.client.get(reverse("expenses"))
        self.assertContains(listing, "Lunch")
        self.assertNotContains(listing, "Private purchase")

        edit_url = reverse("edit_expense", args=[own_expense.pk])
        response = self.client.post(
            edit_url,
            {
                "amount": "30.00",
                "title": "Updated lunch",
                "description": "Updated lunch",
                "category": str(self.category.pk),
                "date": "2026-12-01",
                "payment_method": "Card",
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("expenses"))
        own_expense.refresh_from_db()
        self.assertEqual(own_expense.description, "Updated lunch")
        self.assertEqual(own_expense.amount, Decimal("30.00"))

        forbidden = self.client.get(reverse("edit_expense", args=[other_expense.pk]))
        self.assertEqual(forbidden.status_code, 404)

        deleted = self.client.post(reverse("delete_expense", args=[own_expense.pk]))
        self.assertRedirects(deleted, reverse("expenses"))
        self.assertFalse(Expense.objects.filter(pk=own_expense.pk).exists())
        self.assertTrue(Expense.objects.filter(pk=other_expense.pk).exists())

    def test_csv_report_escapes_formula_values(self):
        Expense.objects.create(
            owner=self.user,
            amount=Decimal("10.00"),
            title="=HYPERLINK(\"https://example.invalid\")",
            category=self.category,
            date="2026-12-01",
        )
        Expense.objects.create(
            owner=self.user,
            amount=Decimal("11.00"),
            title="\ufeff=1+1",
            category=self.category,
            date="2026-12-02",
        )
        response = self.client.get(reverse("report_csv", args=["expenses"]))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"'=HYPERLINK", response.content)
        self.assertIn(b"'\xef\xbb\xbf=1+1", response.content)

    def test_expense_creation_rejects_nonpositive_amounts(self):
        response = self.client.post(
            reverse("add_expense"),
            {
                "amount": "0",
                "title": "Invalid expense",
                "description": "Invalid expense",
                "category": "",
                "date": "2026-12-01",
                "payment_method": "",
                "notes": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Expense.objects.filter(owner=self.user, description="Invalid expense").exists()
        )


class IncomeBudgetAndReportingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="finance-owner", password="Safe-pass-172!")
        self.other_user = User.objects.create_user(
            username="finance-other", password="Safe-pass-172!"
        )
        self.client.login(username="finance-owner", password="Safe-pass-172!")
        self.income_category = Category.objects.get(
            owner__isnull=True,
            kind=Category.INCOME,
            name="Salary",
        )
        self.expense_category = Category.objects.get(
            owner__isnull=True,
            kind=Category.EXPENSE,
            name="Food",
        )

    def test_income_crud_and_reports_are_owner_scoped(self):
        income = Income.objects.create(
            owner=self.user,
            amount=Decimal("1250.00"),
            title="Monthly salary",
            description="December pay",
            category=self.income_category,
            date="2026-12-01",
        )
        Income.objects.create(
            owner=self.other_user,
            amount=Decimal("9999.00"),
            title="Other user's salary",
            category=self.income_category,
            date="2026-12-01",
        )
        listing = self.client.get(reverse("income"))
        self.assertContains(listing, "Monthly salary")
        self.assertNotContains(listing, "9,999.00")

        report = self.client.get(reverse("report_csv", args=["income"]))
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"Monthly salary", report.content)
        self.assertNotIn(b"Other user", report.content)

        pdf_report = self.client.get(reverse("report_pdf", args=["income"]))
        self.assertEqual(pdf_report.status_code, 200)
        self.assertEqual(pdf_report["Content-Type"], "application/pdf")
        self.assertTrue(pdf_report.content.startswith(b"%PDF-"))

        response = self.client.post(
            reverse("edit_income", args=[income.pk]),
            {
                "amount": "1300.00",
                "title": "Updated salary",
                "description": "Updated pay",
                "category": str(self.income_category.pk),
                "date": "2026-12-01",
                "payment_method": "Bank transfer",
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("income"))
        income.refresh_from_db()
        self.assertEqual(income.amount, Decimal("1300.00"))

    def test_budget_alerts_calculate_actual_user_spending(self):
        today = timezone.localdate()
        Expense.objects.create(
            owner=self.user,
            amount=Decimal("80.00"),
            title="Groceries",
            description="Weekly groceries",
            category=self.expense_category,
            date=today,
        )
        Budget.objects.create(
            owner=self.user,
            year=today.year,
            month=today.month,
            category=self.expense_category,
            amount=Decimal("100.00"),
        )
        response = self.client.get(reverse("budgets"))
        self.assertContains(response, "used at least 75%")
        self.assertContains(response, "$80.00")

    def test_dashboard_and_transaction_search_use_real_user_records(self):
        Expense.objects.create(
            owner=self.user,
            amount=Decimal("20.00"),
            title="Bus fare",
            description="Commute",
            category=self.expense_category,
            date=timezone.localdate(),
        )
        Income.objects.create(
            owner=self.user,
            amount=Decimal("100.00"),
            title="Side work",
            category=self.income_category,
            date=timezone.localdate(),
        )
        dashboard = self.client.get(reverse("dashboard"))
        self.assertContains(dashboard, "$80.00")
        self.assertContains(dashboard, "Bus fare")

        analytics = self.client.get(reverse("analytics"))
        for chart_id in (
            "monthlyComparison",
            "expenseBreakdown",
            "incomeBreakdown",
            "monthlySavings",
            "monthlyExpenseTrend",
            "yearlyOverview",
        ):
            self.assertContains(analytics, f'id="{chart_id}"')
        self.assertContains(analytics, 'id="expense-data"')
        self.assertContains(analytics, 'id="income-data"')

        results = self.client.get(reverse("transactions"), {"search": "Commute"})
        self.assertContains(results, "Bus fare")
        self.assertNotContains(results, "Side work")
