from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
import csv
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required   
from django import forms
from django.db.models import Sum, Q
from django.utils import timezone

from .models import Transaction
from django.core.paginator import Paginator

# Transaction Form
class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = [
            'transaction_type',
            'amount',
            'category',
            'date',
            'description',
        ]

# User Registration
def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return render(request, 'transactions/register_success.html')

    else:
        form = UserCreationForm()

    return render(request, 'transactions/register.html', {'form': form})


# User Login
def user_login(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('dashboard')

    else:
        form = AuthenticationForm()

    return render(request, 'transactions/login.html', {'form': form})


# User Logout
def user_logout(request):
    logout(request)
    return redirect('login')

# Expense Tracker Dashboard

# Expense Tracker Dashboard
@login_required
def dashboard(request):
    all_transactions = Transaction.objects.filter(user=request.user)
    transactions = all_transactions

    # Search transactions
    search_query = request.GET.get('search', '')

    if search_query:
        transactions = transactions.filter(
            Q(description__icontains=search_query) |
            Q(category__icontains=search_query)
        )

    # Filter by transaction type
    transaction_type = request.GET.get('type', '')

    if transaction_type:
        transactions = transactions.filter(
            transaction_type=transaction_type
        )

    # Filter by category
    category = request.GET.get('category', '')

    if category:
        transactions = transactions.filter(category=category)

    # Monthly financial calculations
    current_month = timezone.localdate()

    selected_month = request.GET.get('month', '')

    if selected_month:
        try:
            selected_date = timezone.datetime.strptime(
                selected_month, '%Y-%m'
            ).date()
        except ValueError:
            selected_date = current_month
    else:
            selected_date = current_month

    monthly_transactions = all_transactions.filter(
            date__year=selected_date.year,
            date__month=selected_date.month
    )

    monthly_income = monthly_transactions.filter(
        transaction_type='Income'
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    monthly_expenses = monthly_transactions.filter(
        transaction_type='Expense'
    ).aggregate(Sum('amount'))['amount__sum'] or 0
    # Prepare data for income vs expenses chart
    comparison_labels = ['Income', 'Expenses']

    comparison_data = [
        float(monthly_income),
        float(monthly_expenses)
    ]
    # Category-wise monthly expenses
    category_expenses = monthly_transactions.filter(
        transaction_type='Expense'
    ).values('category').annotate(
        total=Sum('amount')
    ).order_by('-total')
    # Monthly spending trends
    monthly_trends = all_transactions.filter(
        transaction_type='Expense'
    ).values(
        'date__year', 'date__month'
    ).annotate(
        total=Sum('amount')
    ).order_by('date__year', 'date__month')

    trend_labels = [
        f"{item['date__month']}/{item['date__year']}"
        for item in monthly_trends
    ]

    trend_data = [
        float(item['total'])
        for item in monthly_trends
    ]
    # Prepare data for expense chart
    chart_labels = [item['category'] for item in category_expenses]
    chart_data = [float(item['total']) for item in category_expenses]

    # Financial calculations
    total_income = all_transactions.filter(
        transaction_type='Income'
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    total_expenses = all_transactions.filter(
        transaction_type='Expense'
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    balance = total_income - total_expenses
    # Pagination
    transactions = transactions.order_by('-date')

    paginator = Paginator(transactions, 10)

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)
    context = {
        'total_income': total_income,
        'total_expenses': total_expenses,
        'balance': balance,
        'monthly_income': monthly_income,
        'monthly_expenses': monthly_expenses,
        'selected_month': selected_date.strftime('%Y-%m'),
        'category_expenses': category_expenses,
        'chart_labels': chart_labels,
        'chart_data': chart_data,
        'comparison_labels': comparison_labels,
        'comparison_data': comparison_data,
        'trend_labels': trend_labels,
        'trend_data': trend_data,
        'transactions': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'selected_type': transaction_type,
        'selected_category': category,
        'categories': Transaction.CATEGORIES,
    }

    return render(request, 'transactions/dashboard.html', context)




# Add Income or Expense
@login_required
def add_transaction(request):

    if request.method == 'POST':
        form = TransactionForm(request.POST)

        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            transaction.save()

            return redirect('dashboard')

    else:
        form = TransactionForm()

    return render(request, 'transactions/add_transaction.html', {'form': form})
# Edit Income or Expense
@login_required
def edit_transaction(request, pk):
    transaction = get_object_or_404(
        Transaction,
        pk=pk,
        user=request.user
    )

    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=transaction)

        if form.is_valid():
            form.save()
            return redirect('dashboard')
    else:
        form = TransactionForm(instance=transaction)

    return render(
        request,
        'transactions/edit_transaction.html',
        {'form': form}
    )
# Delete Income or Expense
@login_required
def delete_transaction(request, pk):
    transaction = get_object_or_404(
        Transaction,
        pk=pk,
        user=request.user
    )

    if request.method == 'POST':
        transaction.delete()
        return redirect('dashboard')

    return render(
        request,
        'transactions/delete_transaction.html',
        {'transaction': transaction}
    )

# Export Transactions to CSV
@login_required
def export_transactions(request):
    transactions = Transaction.objects.filter(user=request.user)

    selected_month = request.GET.get('month', '')

    if selected_month:
        try:
            selected_date = timezone.datetime.strptime(
                selected_month, '%Y-%m'
            ).date()

            transactions = transactions.filter(
                date__year=selected_date.year,
                date__month=selected_date.month
            )
        except ValueError:
            pass

    transactions = transactions.order_by('-date')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="transactions_report.csv"'

    writer = csv.writer(response)

    writer.writerow([
        'Date',
        'Transaction Type',
        'Category',
        'Amount',
        'Description'
    ])

    for transaction in transactions:
        writer.writerow([
            transaction.date,
            transaction.transaction_type,
            transaction.category,
            transaction.amount,
            transaction.description
        ])

    return response

# Export Monthly Financial Report as PDF
@login_required
def export_pdf(request):
    selected_month = request.GET.get('month', '')

    try:
        selected_date = timezone.datetime.strptime(
            selected_month, '%Y-%m'
        ).date()
    except ValueError:
        selected_date = timezone.localdate()

    transactions = Transaction.objects.filter(
        user=request.user,
        date__year=selected_date.year,
        date__month=selected_date.month
    ).order_by('-date')

    total_income = transactions.filter(
        transaction_type='Income'
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    total_expenses = transactions.filter(
        transaction_type='Expense'
    ).aggregate(Sum('amount'))['amount__sum'] or 0

    balance = total_income - total_expenses

    category_expenses = transactions.filter(
        transaction_type='Expense'
    ).values('category').annotate(
        total=Sum('amount')
    ).order_by('-total')

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4
    )

    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(
        "Personal Expense Tracker - Financial Report",
        styles['Title']
    ))

    elements.append(Spacer(1, 15))

    elements.append(Paragraph(
        f"Report Month: {selected_date.strftime('%B %Y')}",
        styles['Heading2']
    ))

    elements.append(Spacer(1, 15))

    summary_data = [
        ['Financial Summary', 'Amount (INR)'],
        ['Total Income', f'Rs. {total_income}'],
        ['Total Expenses', f'Rs. {total_expenses}'],
        ['Remaining Balance', f'Rs. {balance}']
    ]

    summary_table = Table(summary_data)

    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))

    elements.append(summary_table)
    elements.append(Spacer(1, 20))

    elements.append(Paragraph(
        "Category-wise Expenses",
        styles['Heading2']
    ))

    category_data = [['Category', 'Amount (INR)']]

    for item in category_expenses:
        category_data.append([
            item['category'],
            f"Rs. {item['total']}"
        ])

    category_table = Table(category_data)

    category_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 8),
    ]))

    elements.append(category_table)
    elements.append(Spacer(1, 20))

    elements.append(Paragraph(
        "Transaction Details",
        styles['Heading2']
    ))

    transaction_data = [
        ['Date', 'Type', 'Category', 'Amount', 'Description']
    ]

    for transaction in transactions:
        transaction_data.append([
            transaction.date.strftime('%d-%m-%Y'),
            transaction.transaction_type,
            transaction.category,
            f"Rs. {transaction.amount}",
            transaction.description or '-'
        ])

    transaction_table = Table(
        transaction_data,
        repeatRows=1,
        colWidths=[65, 65, 75, 75, 170]
    )

    transaction_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 6),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
    ]))

    elements.append(transaction_table)

    document.build(elements)

    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(
        pdf,
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="financial_report_{selected_date.strftime("%Y_%m")}.pdf"'
    )

    return response
