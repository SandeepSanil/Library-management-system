from django.contrib import messages
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import BookForm, IssueBookForm, MemberForm
from .models import Books, Loans, Members


def dashboard(request):
    """Render the library dashboard with summary statistics and recent loan activity."""
    today = timezone.localdate()
    error_message = None

    total_books = 0
    total_members = 0
    borrowed_books = 0
    returned_books = 0
    overdue_books = 0
    recent_loans = []

    try:
        total_books = Books.objects.count()
        total_members = Members.objects.count()
        borrowed_books = Loans.objects.filter(loan_status__iexact='Borrowed').count()
        returned_books = Loans.objects.filter(loan_status__iexact='Returned').count()
        overdue_books = Loans.objects.filter(
            loan_status__iexact='Borrowed',
            due_date__lt=today,
        ).count()

        loans_qs = (
            Loans.objects.select_related('book', 'member')
            .order_by('-issue_date', '-loan_id')[:10]
        )
        for loan in loans_qs:
            status = (loan.loan_status or '').strip()
            is_overdue = (
                status.lower() == 'borrowed'
                and loan.due_date is not None
                and loan.due_date < today
            )
            recent_loans.append({
                'loan_id': loan.loan_id,
                'book_title': loan.book.title if loan.book else 'Unknown Book',
                'book_author': loan.book.author if loan.book else '',
                'member_name': loan.member.member_name if loan.member else 'Unknown Member',
                'issue_date': loan.issue_date,
                'due_date': loan.due_date,
                'return_date': loan.return_date,
                'loan_status': status or 'Unknown',
                'is_overdue': is_overdue,
            })
    except DatabaseError as exc:
        error_message = f'Unable to load dashboard data from MySQL: {exc}'

    context = {
        'active_page': 'dashboard',
        'page_title': 'Dashboard',
        'today': today,
        'total_books': total_books,
        'total_members': total_members,
        'borrowed_books': borrowed_books,
        'returned_books': returned_books,
        'overdue_books': overdue_books,
        'recent_loans': recent_loans,
        'error_message': error_message,
    }
    return render(request, 'library/dashboard.html', context)


def _handle_entity_form(
    request,
    *,
    form_class,
    instance,
    template_name,
    active_page,
    page_title,
    submit_label,
    success_url,
    entity_label,
    label_attr,
    unique_field,
    unique_error_msg,
    success_verb,
    context_key,
):
    """Shared create/edit handler for model forms with consistent error and flash handling."""
    if request.method == 'POST':
        form = form_class(request.POST, instance=instance)
        if form.is_valid():
            try:
                saved_obj = form.save()
                display_name = getattr(saved_obj, label_attr)
                messages.success(
                    request,
                    f'{entity_label} "{display_name}" was {success_verb} successfully.',
                )
                return redirect(success_url)
            except IntegrityError:
                form.add_error(unique_field, unique_error_msg)
            except DatabaseError as exc:
                form.add_error(None, f'Database error while saving {entity_label.lower()}: {exc}')
    else:
        form = form_class(instance=instance)

    context = {
        'active_page': active_page,
        'page_title': page_title,
        'today': timezone.localdate(),
        'form': form,
        context_key: instance,
        'submit_label': submit_label,
        'is_edit': instance is not None,
    }
    return render(request, template_name, context)


def _delete_with_loan_guard(
    request,
    *,
    obj,
    loan_filter,
    entity_label,
    display_name,
    active_page,
    page_title,
    template_name,
    redirect_url,
    context_key,
):
    """Shared confirmation and safe deletion handler blocked when loan records exist."""
    active_loan_count = Loans.objects.filter(
        loan_status__iexact='Borrowed',
        **loan_filter,
    ).count()
    total_loan_count = Loans.objects.filter(**loan_filter).count()
    can_delete = total_loan_count == 0

    if request.method == 'POST':
        if active_loan_count > 0:
            messages.error(
                request,
                f'Cannot delete {entity_label.lower()} "{display_name}" because {active_loan_count} active borrowed loan(s) exist.',
            )
            return redirect(redirect_url)
        if total_loan_count > 0:
            messages.error(
                request,
                f'Cannot delete {entity_label.lower()} "{display_name}" because {total_loan_count} historical loan record(s) reference it.',
            )
            return redirect(redirect_url)

        try:
            obj.delete()
            messages.success(request, f'{entity_label} "{display_name}" was deleted successfully.')
            return redirect(redirect_url)
        except (IntegrityError, DatabaseError) as exc:
            messages.error(request, f'Unable to delete {entity_label.lower()} "{display_name}": {exc}')
            return redirect(redirect_url)

    context = {
        'active_page': active_page,
        'page_title': page_title,
        'today': timezone.localdate(),
        context_key: obj,
        'active_loan_count': active_loan_count,
        'total_loan_count': total_loan_count,
        'can_delete': can_delete,
    }
    return render(request, template_name, context)


# --- Book Management ---

def book_list(request):
    """Display all books with search by title, author, or category and available copy counts."""
    query = request.GET.get('q', '').strip()
    selected_category = request.GET.get('category', '').strip()
    error_message = None

    books = Books.objects.none()
    categories = []
    total_available = 0

    try:
        books = Books.objects.all().order_by('-book_id')
        if query:
            books = books.filter(
                Q(title__icontains=query)
                | Q(author__icontains=query)
                | Q(category__icontains=query)
            )
        if selected_category:
            books = books.filter(category__iexact=selected_category)

        categories = list(
            Books.objects.exclude(category__isnull=True)
            .exclude(category__exact='')
            .values_list('category', flat=True)
            .distinct()
            .order_by('category')
        )
        aggregates = books.aggregate(available_sum=Sum('available_copies'))
        total_available = aggregates['available_sum'] or 0
    except DatabaseError as exc:
        error_message = f'Unable to load books from MySQL: {exc}'

    context = {
        'active_page': 'books',
        'page_title': 'Books Management',
        'today': timezone.localdate(),
        'books': books,
        'query': query,
        'selected_category': selected_category,
        'categories': categories,
        'total_available': total_available,
        'error_message': error_message,
    }
    return render(request, 'library/book_list.html', context)


def book_create(request):
    """Create a new book record in the Books table."""
    return _handle_entity_form(
        request,
        form_class=BookForm,
        instance=None,
        template_name='library/book_form.html',
        active_page='books',
        page_title='Add New Book',
        submit_label='Save Book',
        success_url='library:books',
        entity_label='Book',
        label_attr='title',
        unique_field='isbn',
        unique_error_msg='A book with this ISBN already exists.',
        success_verb='added',
        context_key='book',
    )


def book_edit(request, book_id):
    """Edit an existing book record."""
    book = get_object_or_404(Books, pk=book_id)
    return _handle_entity_form(
        request,
        form_class=BookForm,
        instance=book,
        template_name='library/book_form.html',
        active_page='books',
        page_title=f'Edit Book: {book.title}',
        submit_label='Update Book',
        success_url='library:books',
        entity_label='Book',
        label_attr='title',
        unique_field='isbn',
        unique_error_msg='A book with this ISBN already exists.',
        success_verb='updated',
        context_key='book',
    )


def book_delete(request, book_id):
    """Confirm and delete a book when no loan records block deletion."""
    book = get_object_or_404(Books, pk=book_id)
    return _delete_with_loan_guard(
        request,
        obj=book,
        loan_filter={'book': book},
        entity_label='Book',
        display_name=book.title,
        active_page='books',
        page_title=f'Delete Book: {book.title}',
        template_name='library/book_confirm_delete.html',
        redirect_url='library:books',
        context_key='book',
    )


# --- Member Management ---

def member_list(request):
    """Display all library members with search and active borrowed book counts."""
    query = request.GET.get('q', '').strip()
    error_message = None
    members = Members.objects.none()

    try:
        members = (
            Members.objects.annotate(
                active_loan_count=Count(
                    'loans',
                    filter=Q(loans__loan_status__iexact='Borrowed'),
                ),
                total_loan_count=Count('loans'),
            )
            .order_by('-member_id')
        )
        if query:
            members = members.filter(
                Q(member_name__icontains=query)
                | Q(email__icontains=query)
                | Q(phone__icontains=query)
                | Q(address__icontains=query)
            )
    except DatabaseError as exc:
        error_message = f'Unable to load members from MySQL: {exc}'

    context = {
        'active_page': 'members',
        'page_title': 'Members Management',
        'today': timezone.localdate(),
        'members': members,
        'query': query,
        'error_message': error_message,
    }
    return render(request, 'library/member_list.html', context)


def member_create(request):
    """Register a new library member."""
    return _handle_entity_form(
        request,
        form_class=MemberForm,
        instance=None,
        template_name='library/member_form.html',
        active_page='members',
        page_title='Register New Member',
        submit_label='Register Member',
        success_url='library:members',
        entity_label='Member',
        label_attr='member_name',
        unique_field='email',
        unique_error_msg='A member with this email address already exists.',
        success_verb='registered',
        context_key='member',
    )


def member_edit(request, member_id):
    """Edit an existing library member."""
    member = get_object_or_404(Members, pk=member_id)
    return _handle_entity_form(
        request,
        form_class=MemberForm,
        instance=member,
        template_name='library/member_form.html',
        active_page='members',
        page_title=f'Edit Member: {member.member_name}',
        submit_label='Update Member',
        success_url='library:members',
        entity_label='Member',
        label_attr='member_name',
        unique_field='email',
        unique_error_msg='A member with this email address already exists.',
        success_verb='updated',
        context_key='member',
    )


def member_delete(request, member_id):
    """Confirm and delete a member when no loan records block deletion."""
    member = get_object_or_404(Members, pk=member_id)
    return _delete_with_loan_guard(
        request,
        obj=member,
        loan_filter={'member': member},
        entity_label='Member',
        display_name=member.member_name,
        active_page='members',
        page_title=f'Delete Member: {member.member_name}',
        template_name='library/member_confirm_delete.html',
        redirect_url='library:members',
        context_key='member',
    )


def issue_book(request):
    """Issue an available book and record the loan in one database transaction."""
    form = IssueBookForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                book = Books.objects.select_for_update().get(
                    pk=form.cleaned_data['book'].pk,
                )
                if book.available_copies is None or book.available_copies < 1:
                    form.add_error(
                        'book',
                        'This book is no longer available. Choose another book.',
                    )
                else:
                    book.available_copies -= 1
                    book.save(update_fields=['available_copies'])
                    Loans.objects.create(
                        book=book,
                        member=form.cleaned_data['member'],
                        issue_date=timezone.localdate(),
                        due_date=form.cleaned_data['due_date'],
                        loan_status='Borrowed',
                    )
                    messages.success(
                        request,
                        f'"{book.title}" was issued to '
                        f'{form.cleaned_data["member"].member_name}.',
                    )
                    return redirect('library:dashboard')
        except IntegrityError as exc:
            form.add_error(None, f'Unable to issue this book because of a database constraint: {exc}')
        except DatabaseError as exc:
            form.add_error(None, f'Database error while issuing this book: {exc}')

    context = {
        'active_page': 'issue_book',
        'page_title': 'Issue a Book',
        'today': timezone.localdate(),
        'form': form,
    }
    return render(request, 'library/issue_book.html', context)


def return_book_list(request):
    """List active loans that can be returned."""
    error_message = None
    active_loans = []

    try:
        active_loans = list(
            Loans.objects.filter(
                loan_status__iexact='Borrowed',
                return_date__isnull=True,
            )
            .select_related('book', 'member')
            .order_by('due_date', 'loan_id')
        )
    except DatabaseError as exc:
        error_message = f'Unable to load active loans from MySQL: {exc}'

    context = {
        'active_page': 'return_book',
        'page_title': 'Return Books',
        'today': timezone.localdate(),
        'active_loans': active_loans,
        'error_message': error_message,
    }
    return render(request, 'library/return_books.html', context)


@require_POST
def return_book(request, loan_id):
    """Return one active loan and restore its book copy atomically."""
    error_message = None

    try:
        with transaction.atomic():
            loan = Loans.objects.select_for_update().get(pk=loan_id)
            if (
                (loan.loan_status or '').strip().casefold() != 'borrowed'
                or loan.return_date is not None
            ):
                error_message = 'This loan has already been returned or is not active.'
            elif loan.book_id is None:
                error_message = 'This loan has no linked book, so it cannot be returned.'
            else:
                book = Books.objects.select_for_update().get(pk=loan.book_id)
                if book.available_copies is None:
                    error_message = 'The book availability count is missing; the loan was not changed.'
                elif (
                    book.total_copies is not None
                    and book.available_copies >= book.total_copies
                ):
                    error_message = 'The book is already at its total copy count; the loan was not changed.'
                else:
                    book.available_copies += 1
                    book.save(update_fields=['available_copies'])
                    loan.loan_status = 'Returned'
                    loan.return_date = timezone.localdate()
                    loan.save(update_fields=['loan_status', 'return_date'])
    except Loans.DoesNotExist:
        error_message = 'The loan could not be found.'
    except Books.DoesNotExist:
        error_message = 'The book linked to this loan could not be found; the loan was not changed.'
    except IntegrityError as exc:
        error_message = f'Unable to return this loan because of a database constraint: {exc}'
    except DatabaseError as exc:
        error_message = f'Database error while returning this loan: {exc}'

    if error_message:
        messages.error(request, error_message)
    else:
        messages.success(request, 'Book returned successfully and availability was updated.')
    return redirect('library:return_book')


def loan_history(request):
    """Display borrowing records with status, overdue, and book/member search filters."""
    today = timezone.localdate()
    selected_status = request.GET.get('status', 'all').strip().lower()
    query = request.GET.get('q', '').strip()
    filter_error = None
    error_message = None
    loans = []

    if selected_status not in {'all', 'borrowed', 'returned', 'overdue'}:
        filter_error = 'Unknown status filter; showing all loan records.'
        selected_status = 'all'

    try:
        loans_queryset = Loans.objects.select_related('book', 'member').all()
        if selected_status == 'borrowed':
            loans_queryset = loans_queryset.filter(loan_status__iexact='Borrowed')
        elif selected_status == 'returned':
            loans_queryset = loans_queryset.filter(loan_status__iexact='Returned')
        elif selected_status == 'overdue':
            loans_queryset = loans_queryset.filter(
                loan_status__iexact='Borrowed',
                due_date__lt=today,
            )

        if query:
            loans_queryset = loans_queryset.filter(
                Q(book__title__icontains=query)
                | Q(book__author__icontains=query)
                | Q(member__member_name__icontains=query)
            )

        loans = list(loans_queryset.order_by('-issue_date', '-loan_id'))
    except DatabaseError as exc:
        error_message = f'Unable to load loan history from MySQL: {exc}'

    context = {
        'active_page': 'loan_history',
        'page_title': 'Loan History',
        'today': today,
        'loans': loans,
        'loan_count': len(loans),
        'selected_status': selected_status,
        'query': query,
        'filter_error': filter_error,
        'error_message': error_message,
    }
    return render(request, 'library/loan_history.html', context)
