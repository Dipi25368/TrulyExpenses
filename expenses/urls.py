from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('expenses/', views.index, name='expenses'),
    path('add-expense/', views.add_expense, name='add_expense'),
    path('expenses/<int:expense_id>/edit/', views.edit_expense, name='edit_expense'),
    path('expenses/<int:expense_id>/delete/', views.delete_expense, name='delete_expense'),
    path('categories/', views.categories, name='categories'),
    path('categories/<int:category_id>/edit/', views.edit_category, name='edit_category'),
    path('categories/<int:category_id>/delete/', views.delete_category, name='delete_category'),
    path('income/', views.income_index, name='income'),
    path('income/add/', views.add_income, name='add_income'),
    path('income/<int:income_id>/edit/', views.edit_income, name='edit_income'),
    path('income/<int:income_id>/delete/', views.delete_income, name='delete_income'),
    path('budgets/', views.budgets, name='budgets'),
    path('budgets/<int:budget_id>/edit/', views.edit_budget, name='edit_budget'),
    path('budgets/<int:budget_id>/delete/', views.delete_budget, name='delete_budget'),
    path('transactions/', views.transactions, name='transactions'),
    path('analytics/', views.analytics, name='analytics'),
    path('reports/<str:transaction_type>/csv/', views.report_csv, name='report_csv'),
    path('reports/<str:transaction_type>/pdf/', views.report_pdf, name='report_pdf'),
]