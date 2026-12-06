import csv
from io import BytesIO
from xml.sax.saxutils import escape
from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Q, Sum, Value, CharField
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from userpreferences.models import UserPreferences

from .forms import (
    BudgetForm,
    CategoryForm,
    DashboardFilterForm,
    ExpenseForm,
    IncomeForm,
    TransactionFilterForm,
    TransactionSearchForm,
)
from .models import Budget, Category, Expense, Income


def _categories_for_user(user):
    return Category.objects.filter(Q(owner=user) | Q(owner__isnull=True))


def _currency_code(user):
    currency = (
        UserPreferences.objects.filter(user=user)
        .values_list("currency", flat=True)
        .first()
        or "USD"
    )
    return {
        "Indian Rupee": "INR",
        "United States Dollar": "USD",
        "Euro": "EUR",
        "British Pound Sterling": "GBP",
    }.get(currency, currency)


def _csv_safe(value):
    text = "" if value is None else str(value)
    if text.lstrip("\ufeff").lstrip().startswith(("=", "+", "-", "@")):
        return f"'{text}"
    return text


def _report_queryset(request, transaction_type):
    form = TransactionSearchForm(request.GET)
    if not form.is_valid():
        return None

    model = Expense if transaction_type == "expenses" else Income
    queryset = model.objects.filter(owner=request.user).select_related("category")
    search = form.cleaned_data.get("search")
    date_from = form.cleaned_data.get("date_from")
    date_to = form.cleaned_data.get("date_to")
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(category__name__icontains=search)
        )
    if date_from:
        queryset = queryset.filter(date__gte=date_from)
    if date_to:
        queryset = queryset.filter(date__lte=date_to)
    return queryset.order_by("date", "pk")


def _notify_budget_thresholds(request, expense):
    budgets = Budget.objects.filter(
        owner=request.user,
        year=expense.date.year,
        month=expense.date.month,
    )
    for budget in budgets:
        if budget.category_id and budget.category_id != expense.category_id:
            continue
        matching_expenses = Expense.objects.filter(
            owner=request.user,
            date__year=budget.year,
            date__month=budget.month,
        )
        if budget.category_id:
            matching_expenses = matching_expenses.filter(category_id=budget.category_id)
        total = matching_expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
        if total > budget.amount:
            messages.error(
                request,
                f"Budget exceeded for {budget.category.name if budget.category_id else 'overall spending'}.",
            )
        elif total >= budget.amount * Decimal("0.90"):
            messages.warning(
                request,
                f"At least 90% of the {budget.category.name if budget.category_id else 'overall'} budget has been used.",
            )
        elif total >= budget.amount * Decimal("0.75"):
            messages.warning(
                request,
                f"At least 75% of the {budget.category.name if budget.category_id else 'overall'} budget has been used.",
            )


def _transaction_list(request, model, kind, template_name, context_name):
    transactions = model.objects.filter(owner=request.user).select_related("category")
    filters = TransactionFilterForm(
        request.GET,
        user=request.user,
        kind=kind,
    )
    if filters.is_valid():
        search = filters.cleaned_data.get("search")
        category = filters.cleaned_data.get("category")
        date_from = filters.cleaned_data.get("date_from")
        date_to = filters.cleaned_data.get("date_to")
        if search:
            transactions = transactions.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )
        if category:
            transactions = transactions.filter(category=category)
        if date_from:
            transactions = transactions.filter(date__gte=date_from)
        if date_to:
            transactions = transactions.filter(date__lte=date_to)
        sort = filters.cleaned_data.get("sort") or "-date"
    else:
        sort = "-date"

    transactions = transactions.order_by(sort, "-pk")
    total = transactions.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    page_obj = Paginator(transactions, 20).get_page(request.GET.get("page"))
    query_params = request.GET.copy()
    query_params.pop("page", None)
    return render(
        request,
        template_name,
        {
            context_name: page_obj,
            "page_obj": page_obj,
            "filters": filters,
            "total": total,
            "currency_code": _currency_code(request.user),
            "query_string": query_params.urlencode(),
        },
    )


@login_required(login_url="login")
def index(request):
    return _transaction_list(
        request,
        Expense,
        Category.EXPENSE,
        "expenses/index.html",
        "expenses",
    )


@login_required(login_url="login")
def add_expense(request):
    form = ExpenseForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        expense = form.save(commit=False)
        expense.owner = request.user
        expense.save()
        messages.success(request, "Expense added.")
        _notify_budget_thresholds(request, expense)
        return redirect("expenses")
    return render(
        request,
        "expenses/add_expense.html",
        {"form": form, "editing": False},
    )


@login_required(login_url="login")
def edit_expense(request, expense_id):
    expense = get_object_or_404(Expense, pk=expense_id, owner=request.user)
    form = ExpenseForm(request.POST or None, instance=expense, user=request.user)
    if request.method == "POST" and form.is_valid():
        expense = form.save()
        messages.success(request, "Expense updated.")
        _notify_budget_thresholds(request, expense)
        return redirect("expenses")
    return render(
        request,
        "expenses/add_expense.html",
        {"form": form, "editing": True},
    )


@login_required(login_url="login")
@require_POST
def delete_expense(request, expense_id):
    expense = get_object_or_404(Expense, pk=expense_id, owner=request.user)
    expense.delete()
    messages.success(request, "Expense deleted.")
    return redirect("expenses")


@login_required(login_url="login")
def categories(request):
    form = CategoryForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category added.")
        return redirect("categories")
    return render(
        request,
        "expenses/categories.html",
        {
            "categories": _categories_for_user(request.user).order_by("kind", "name"),
            "form": form,
        },
    )


@login_required(login_url="login")
def edit_category(request, category_id):
    category = get_object_or_404(Category, pk=category_id, owner=request.user)
    form = CategoryForm(request.POST or None, instance=category, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("categories")
    return render(
        request,
        "expenses/category_form.html",
        {"category": category, "form": form},
    )


@login_required(login_url="login")
@require_POST
def delete_category(request, category_id):
    category = get_object_or_404(Category, pk=category_id, owner=request.user)
    if category.budgets.exists():
        messages.error(request, "Remove this category from its budgets before deleting it.")
    else:
        category.delete()
        messages.success(
            request,
            "Category deleted. Existing transactions remain and are now uncategorized.",
        )
    return redirect("categories")


@login_required(login_url="login")
def income_index(request):
    return _transaction_list(
        request,
        Income,
        Category.INCOME,
        "expenses/income_index.html",
        "incomes",
    )


@login_required(login_url="login")
def add_income(request):
    form = IncomeForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        income = form.save(commit=False)
        income.owner = request.user
        income.save()
        messages.success(request, "Income added.")
        return redirect("income")
    return render(
        request,
        "expenses/income_form.html",
        {"form": form, "editing": False},
    )


@login_required(login_url="login")
def edit_income(request, income_id):
    income = get_object_or_404(Income, pk=income_id, owner=request.user)
    form = IncomeForm(request.POST or None, instance=income, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Income updated.")
        return redirect("income")
    return render(
        request,
        "expenses/income_form.html",
        {"form": form, "editing": True},
    )


@login_required(login_url="login")
@require_POST
def delete_income(request, income_id):
    income = get_object_or_404(Income, pk=income_id, owner=request.user)
    income.delete()
    messages.success(request, "Income deleted.")
    return redirect("income")


def _budget_actuals(user):
    overall = defaultdict(lambda: Decimal("0"))
    by_category = defaultdict(lambda: Decimal("0"))

    for row in (
        Expense.objects.filter(owner=user)
        .values("date__year", "date__month")
        .annotate(total=Sum("amount"))
    ):
        overall[(row["date__year"], row["date__month"])] = row["total"]

    for row in (
        Expense.objects.filter(owner=user, category__isnull=False)
        .values("date__year", "date__month", "category_id")
        .annotate(total=Sum("amount"))
    ):
        by_category[
            (row["date__year"], row["date__month"], row["category_id"])
        ] = row["total"]
    return overall, by_category


@login_required(login_url="login")
def budgets(request):
    form = BudgetForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        budget = form.save(commit=False)
        budget.owner = request.user
        budget.save()
        messages.success(request, "Budget saved.")
        return redirect("budgets")

    overall, by_category = _budget_actuals(request.user)
    budget_rows = Budget.objects.filter(owner=request.user).select_related("category")
    for budget in budget_rows:
        if budget.category_id:
            budget.actual = by_category[
                (budget.year, budget.month, budget.category_id)
            ]
        else:
            budget.actual = overall[(budget.year, budget.month)]
        budget.remaining = budget.amount - budget.actual
        budget.overspend = max(Decimal("0"), -budget.remaining)
        budget.utilization = (
            budget.actual * Decimal("100") / budget.amount
        ).quantize(Decimal("0.1"))
        if budget.actual > budget.amount:
            budget.alert_level = "exceeded"
        elif budget.utilization >= 90:
            budget.alert_level = "high"
        elif budget.utilization >= 75:
            budget.alert_level = "watch"
        else:
            budget.alert_level = ""

    return render(
        request,
        "expenses/budgets.html",
        {
            "budgets": budget_rows,
            "form": form,
            "currency_code": _currency_code(request.user),
        },
    )


@login_required(login_url="login")
def edit_budget(request, budget_id):
    budget = get_object_or_404(Budget, pk=budget_id, owner=request.user)
    form = BudgetForm(request.POST or None, instance=budget, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Budget updated.")
        return redirect("budgets")
    return render(
        request,
        "expenses/budget_form.html",
        {"form": form, "editing": True},
    )


@login_required(login_url="login")
@require_POST
def delete_budget(request, budget_id):
    budget = get_object_or_404(Budget, pk=budget_id, owner=request.user)
    budget.delete()
    messages.success(request, "Budget deleted.")
    return redirect("budgets")


def _month_start(year, month):
    return date(year, month, 1)


def _shift_month(year, month, amount):
    month_index = year * 12 + month - 1 + amount
    return month_index // 12, month_index % 12 + 1


def _dashboard_context(request):
    today = timezone.localdate()
    filter_form = DashboardFilterForm(request.GET or None)
    period = "current_month"
    date_from = _month_start(today.year, today.month)
    date_to = today

    if filter_form.is_valid():
        period = filter_form.cleaned_data.get("period") or period
        if period == "previous_month":
            year, month = _shift_month(today.year, today.month, -1)
            date_from = _month_start(year, month)
            date_to = date(year, month, monthrange(year, month)[1])
        elif period == "current_year":
            date_from = date(today.year, 1, 1)
            date_to = today
        elif period == "custom":
            date_from = filter_form.cleaned_data["date_from"]
            date_to = filter_form.cleaned_data["date_to"]

    expenses = Expense.objects.filter(owner=request.user)
    incomes = Income.objects.filter(owner=request.user)
    all_expenses = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    all_income = incomes.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    period_expenses = expenses.filter(date__range=(date_from, date_to))
    period_income = incomes.filter(date__range=(date_from, date_to))
    expense_total = period_expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    income_total = period_income.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    month_pairs = []
    year, month = today.year, today.month
    for offset in range(5, -1, -1):
        month_pairs.append(_shift_month(year, month, -offset))
    chart_start = _month_start(*month_pairs[0])
    expense_months = {
        (row["date__year"], row["date__month"]): row["total"]
        for row in expenses.filter(date__gte=chart_start, date__lte=today)
        .values("date__year", "date__month")
        .annotate(total=Sum("amount"))
    }
    income_months = {
        (row["date__year"], row["date__month"]): row["total"]
        for row in incomes.filter(date__gte=chart_start, date__lte=today)
        .values("date__year", "date__month")
        .annotate(total=Sum("amount"))
    }
    chart_labels = [
        _month_start(year, month).strftime("%b %Y") for year, month in month_pairs
    ]
    expense_chart = [
        float(expense_months.get(pair, Decimal("0"))) for pair in month_pairs
    ]
    income_chart = [
        float(income_months.get(pair, Decimal("0"))) for pair in month_pairs
    ]
    savings_chart = [
        income_value - expense_value
        for income_value, expense_value in zip(income_chart, expense_chart)
    ]

    year_pairs = [(today.year, month) for month in range(1, 13)]
    yearly_expenses = {
        row["date__month"]: float(row["total"])
        for row in expenses.filter(date__year=today.year)
        .values("date__month")
        .annotate(total=Sum("amount"))
    }
    yearly_income = {
        row["date__month"]: float(row["total"])
        for row in incomes.filter(date__year=today.year)
        .values("date__month")
        .annotate(total=Sum("amount"))
    }

    expense_categories = list(
        period_expenses.values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    income_categories = list(
        period_income.values("category__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    six_month_expense_average = sum(
        (expense_months.get(pair, Decimal("0")) for pair in month_pairs),
        Decimal("0"),
    ) / Decimal("6")
    six_month_income_average = sum(
        (income_months.get(pair, Decimal("0")) for pair in month_pairs),
        Decimal("0"),
    ) / Decimal("6")
    month_before = month_pairs[-2]
    current_month = month_pairs[-1]
    previous_month_expenses = expense_months.get(month_before, Decimal("0"))
    current_month_expenses = expense_months.get(current_month, Decimal("0"))
    expense_change = (
        (
            (current_month_expenses - previous_month_expenses)
            * Decimal("100")
            / previous_month_expenses
        ).quantize(Decimal("0.1"))
        if previous_month_expenses
        else None
    )
    recent = [
        {
            "title": item.title,
            "date": item.date,
            "amount": item.amount,
            "kind": "Expense",
            "category": item.category.name if item.category_id else "Uncategorized",
        }
        for item in expenses.select_related("category").order_by("-date", "-pk")[:5]
    ]
    recent.extend(
        {
            "title": item.title,
            "date": item.date,
            "amount": item.amount,
            "kind": "Income",
            "category": item.category.name if item.category_id else "Uncategorized",
        }
        for item in incomes.select_related("category").order_by("-date", "-pk")[:5]
    )
    recent.sort(key=lambda item: (item["date"], item["title"]), reverse=True)

    return {
        "filter_form": filter_form,
        "selected_period": period,
        "date_from": date_from,
        "date_to": date_to,
        "all_expenses": all_expenses,
        "all_income": all_income,
        "balance": all_income - all_expenses,
        "expense_total": expense_total,
        "income_total": income_total,
        "savings": income_total - expense_total,
        "savings_percentage": (
            ((income_total - expense_total) * Decimal("100") / income_total).quantize(
                Decimal("0.1")
            )
            if income_total
            else Decimal("0")
        ),
        "average_monthly_expenses": six_month_expense_average.quantize(
            Decimal("0.01")
        ),
        "average_monthly_income": six_month_income_average.quantize(Decimal("0.01")),
        "month_over_month_expense_change": expense_change,
        "month_over_month_expense_change_label": (
            f"{expense_change}%" if expense_change is not None else "No prior-month data"
        ),
        "chart_labels": chart_labels,
        "expense_chart": expense_chart,
        "income_chart": income_chart,
        "savings_chart": savings_chart,
        "year_chart_labels": [
            _month_start(year, month).strftime("%b") for year, month in year_pairs
        ],
        "year_expense_chart": [
            yearly_expenses.get(month, 0) for _, month in year_pairs
        ],
        "year_income_chart": [
            yearly_income.get(month, 0) for _, month in year_pairs
        ],
        "expense_categories": expense_categories,
        "income_categories": income_categories,
        "highest_expense_category": (
            expense_categories[0]["category__name"] or "Uncategorized"
            if expense_categories
            else "No expenses"
        ),
        "lowest_expense_category": (
            expense_categories[-1]["category__name"] or "Uncategorized"
            if expense_categories
            else "No expenses"
        ),
        "recent_transactions": recent[:8],
        "currency_code": _currency_code(request.user),
    }


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "home.html")


@login_required(login_url="login")
def dashboard(request):
    return render(request, "expenses/dashboard.html", _dashboard_context(request))


@login_required(login_url="login")
def analytics(request):
    context = _dashboard_context(request)
    return render(request, "expenses/analytics.html", context)


@login_required(login_url="login")
def transactions(request):
    filters = TransactionSearchForm(request.GET)
    expenses = Expense.objects.filter(owner=request.user).select_related("category")
    incomes = Income.objects.filter(owner=request.user).select_related("category")
    if filters.is_valid():
        search = filters.cleaned_data.get("search")
        kind = filters.cleaned_data.get("transaction_type")
        date_from = filters.cleaned_data.get("date_from")
        date_to = filters.cleaned_data.get("date_to")
        if search:
            search_query = (
                Q(title__icontains=search)
                | Q(description__icontains=search)
                | Q(category__name__icontains=search)
            )
            expenses = expenses.filter(search_query)
            incomes = incomes.filter(search_query)
        if kind == "expense":
            incomes = incomes.none()
        elif kind == "income":
            expenses = expenses.none()
        if date_from:
            expenses = expenses.filter(date__gte=date_from)
            incomes = incomes.filter(date__gte=date_from)
        if date_to:
            expenses = expenses.filter(date__lte=date_to)
            incomes = incomes.filter(date__lte=date_to)

    expense_rows = expenses.order_by().annotate(
        category_name=F("category__name"),
        transaction_type=Value("Expense", output_field=CharField()),
    ).values(
        "id",
        "title",
        "date",
        "amount",
        "category_name",
        "transaction_type",
    )
    income_rows = incomes.order_by().annotate(
        category_name=F("category__name"),
        transaction_type=Value("Income", output_field=CharField()),
    ).values(
        "id",
        "title",
        "date",
        "amount",
        "category_name",
        "transaction_type",
    )
    all_rows = expense_rows.union(income_rows, all=True).order_by("-date", "-id")
    page_obj = Paginator(all_rows, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "expenses/transactions.html",
        {
            "filters": filters,
            "transactions": page_obj,
            "page_obj": page_obj,
            "currency_code": _currency_code(request.user),
        },
    )


@login_required(login_url="login")
def report_csv(request, transaction_type):
    if transaction_type not in {"expenses", "income"}:
        return HttpResponse(status=404)
    queryset = _report_queryset(request, transaction_type)
    if queryset is None:
        return HttpResponse("Invalid report filters.", status=400)

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="{transaction_type}-report.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(
        (
            "Date",
            "Title",
            "Category",
            f"Amount ({_currency_code(request.user)})",
            "Payment method",
            "Description",
            "Notes",
        )
    )
    for item in queryset.iterator():
        writer.writerow(
            (
                item.date.isoformat(),
                _csv_safe(item.title),
                _csv_safe(item.category.name if item.category_id else ""),
                str(item.amount),
                _csv_safe(item.payment_method),
                _csv_safe(item.description),
                _csv_safe(item.notes),
            )
        )
    return response


@login_required(login_url="login")
def report_pdf(request, transaction_type):
    if transaction_type not in {"expenses", "income"}:
        return HttpResponse(status=404)
    queryset = _report_queryset(request, transaction_type)
    if queryset is None:
        return HttpResponse("Invalid report filters.", status=400)

    currency_code = _currency_code(request.user)
    styles = getSampleStyleSheet()
    body_style = styles["BodyText"]
    title = "Expense" if transaction_type == "expenses" else "Income"
    rows = [[
        Paragraph("<b>Date</b>", body_style),
        Paragraph("<b>Title</b>", body_style),
        Paragraph("<b>Category</b>", body_style),
        Paragraph(f"<b>Amount ({escape(currency_code)})</b>", body_style),
        Paragraph("<b>Payment method</b>", body_style),
        Paragraph("<b>Description</b>", body_style),
        Paragraph("<b>Notes</b>", body_style),
    ]]
    for item in queryset.iterator():
        rows.append(
            [
                Paragraph(escape(item.date.isoformat()), body_style),
                Paragraph(escape(item.title or ""), body_style),
                Paragraph(
                    escape(item.category.name if item.category_id else ""),
                    body_style,
                ),
                Paragraph(escape(str(item.amount)), body_style),
                Paragraph(escape(item.payment_method or ""), body_style),
                Paragraph(escape(item.description or ""), body_style),
                Paragraph(escape(item.notes or ""), body_style),
            ]
        )

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    story = [
        Paragraph(f"{title} report", styles["Title"]),
        Paragraph(f"Currency: {escape(currency_code)}", body_style),
        Spacer(1, 5 * mm),
    ]
    if len(rows) == 1:
        story.append(Paragraph("No transactions found.", body_style))
    else:
        report_table = Table(
            rows,
            colWidths=[22 * mm, 36 * mm, 30 * mm, 27 * mm, 34 * mm, 54 * mm, 50 * mm],
            repeatRows=1,
        )
        report_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eaf0f6")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d1dc")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(report_table)
    document.build(story)

    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="{transaction_type}-report.pdf"'
    )
    return response
