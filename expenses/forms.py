from django import forms
from django.db.models import Q

from .models import Budget, Category, Expense, Income

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ("name", "kind")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "maxlength": 255}),
            "kind": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        if self.instance.pk and (
            self.instance.expenses.exists()
            or self.instance.income_records.exists()
            or self.instance.budgets.exists()
        ):
            self.fields["kind"].disabled = True

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        duplicates = Category.objects.filter(
            name__iexact=name,
            kind=self.cleaned_data.get("kind"),
        ).filter(Q(owner=self.user) | Q(owner__isnull=True))
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("You already have a category with this name.")
        return name

    def save(self, commit=True):
        category = super().save(commit=False)
        category.owner = self.user
        if commit:
            category.save()
        return category


class ExpenseForm(forms.ModelForm):
    amount = forms.DecimalField(
        max_digits=20,
        decimal_places=2,
        min_value=0.01,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "min": "0.01", "step": "0.01"}
        ),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),
        required=False,
        empty_label="Uncategorized",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    date = forms.DateField(
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"})
    )
    title = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control", "maxlength": 150}),
    )
    description = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )
    payment_method = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "maxlength": 50}),
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}),
    )

    class Meta:
        model = Expense
        fields = (
            "amount",
            "title",
            "description",
            "category",
            "date",
            "payment_method",
            "notes",
        )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            Q(owner=user) | Q(owner__isnull=True),
            kind=Category.EXPENSE,
        ).order_by("name")


class IncomeForm(forms.ModelForm):
    amount = forms.DecimalField(
        max_digits=20,
        decimal_places=2,
        min_value=0.01,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "min": "0.01", "step": "0.01"}
        ),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),
        required=False,
        empty_label="Uncategorized",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    date = forms.DateField(
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"})
    )

    class Meta:
        model = Income
        fields = (
            "amount",
            "title",
            "description",
            "category",
            "date",
            "payment_method",
            "notes",
        )
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "maxlength": 150}
            ),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "payment_method": forms.TextInput(
                attrs={"class": "form-control", "maxlength": 50}
            ),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            Q(owner=user) | Q(owner__isnull=True),
            kind=Category.INCOME,
        ).order_by("name")


class BudgetForm(forms.ModelForm):
    amount = forms.DecimalField(
        max_digits=20,
        decimal_places=2,
        min_value=0.01,
        widget=forms.NumberInput(
            attrs={"class": "form-control", "min": "0.01", "step": "0.01"}
        ),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),
        required=False,
        empty_label="Overall budget",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Budget
        fields = ("year", "month", "category", "amount")
        widgets = {
            "year": forms.NumberInput(
                attrs={"class": "form-control", "min": 2000, "max": 9999}
            ),
            "month": forms.Select(
                attrs={"class": "form-select"},
                choices=[(month, month) for month in range(1, 13)],
            ),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            Q(owner=user) | Q(owner__isnull=True),
            kind=Category.EXPENSE,
        ).order_by("name")

    def clean(self):
        cleaned_data = super().clean()
        category = cleaned_data.get("category")
        year = cleaned_data.get("year")
        month = cleaned_data.get("month")
        if year and month:
            duplicates = Budget.objects.filter(
                owner=self.user,
                year=year,
                month=month,
                category=category,
            )
            if self.instance.pk:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                self.add_error("category", "A budget already exists for this period.")
        return cleaned_data


class TransactionFilterForm(forms.Form):
    search = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    date_from = forms.DateField(
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    date_to = forms.DateField(
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    sort = forms.ChoiceField(
        required=False,
        choices=(
            ("-date", "Newest first"),
            ("date", "Oldest first"),
            ("-amount", "Highest amount"),
            ("amount", "Lowest amount"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, user, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(
            Q(owner=user) | Q(owner__isnull=True),
            kind=kind,
        ).order_by("name")

    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get("date_from")
        date_to = cleaned_data.get("date_to")
        if date_from and date_to and date_from > date_to:
            self.add_error("date_to", "End date must be on or after the start date.")
        return cleaned_data


class DashboardFilterForm(forms.Form):
    period = forms.ChoiceField(
        required=False,
        choices=(
            ("current_month", "Current month"),
            ("previous_month", "Previous month"),
            ("current_year", "Current year"),
            ("custom", "Custom range"),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("period") == "custom":
            date_from = cleaned_data.get("date_from")
            date_to = cleaned_data.get("date_to")
            if not date_from or not date_to:
                raise forms.ValidationError("Choose both dates for a custom range.")
            if date_from > date_to:
                self.add_error("date_to", "End date must be on or after the start date.")
        return cleaned_data


class TransactionSearchForm(forms.Form):
    search = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    transaction_type = forms.ChoiceField(
        required=False,
        choices=(("", "All types"), ("expense", "Expenses"), ("income", "Income")),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )

    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get("date_from")
        date_to = cleaned_data.get("date_to")
        if date_from and date_to and date_from > date_to:
            self.add_error("date_to", "End date must be on or after the start date.")
        return cleaned_data
