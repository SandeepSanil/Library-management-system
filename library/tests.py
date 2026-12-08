from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase

from . import views


class IssueBookViewTests(SimpleTestCase):
    def setUp(self):
        self.request_factory = RequestFactory()

    @patch('library.views.messages.success')
    @patch('library.views.redirect', return_value=HttpResponse(status=302))
    @patch('library.views.Loans.objects.create')
    @patch('library.views.Books.objects.select_for_update')
    @patch('library.views.transaction.atomic', return_value=nullcontext())
    @patch('library.views.IssueBookForm')
    def test_issue_decrements_stock_and_creates_borrowed_loan(
        self,
        form_class,
        atomic,
        select_for_update,
        create_loan,
        redirect,
        success_message,
    ):
        member = SimpleNamespace(member_name='A Reader')
        selected_book = SimpleNamespace(pk=7)
        book = SimpleNamespace(
            pk=7,
            title='A Book',
            available_copies=1,
            save=Mock(),
        )
        select_for_update.return_value.get.return_value = book
        form = form_class.return_value
        form.is_valid.return_value = True
        form.cleaned_data = {
            'book': selected_book,
            'member': member,
            'due_date': date(2026, 12, 14),
        }
        request = self.request_factory.post('/issue-books/')

        response = views.issue_book(request)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(book.available_copies, 0)
        book.save.assert_called_once_with(update_fields=['available_copies'])
        create_loan.assert_called_once_with(
            book=book,
            member=member,
            issue_date=views.timezone.localdate(),
            due_date=date(2026, 12, 14),
            loan_status='Borrowed',
        )
        atomic.assert_called_once()

    @patch('library.views.render', return_value=HttpResponse())
    @patch('library.views.Loans.objects.create')
    @patch('library.views.Books.objects.select_for_update')
    @patch('library.views.transaction.atomic', return_value=nullcontext())
    @patch('library.views.IssueBookForm')
    def test_issue_rechecks_stock_after_book_is_locked(
        self,
        form_class,
        atomic,
        select_for_update,
        create_loan,
        render,
    ):
        book = SimpleNamespace(pk=7, available_copies=0)
        select_for_update.return_value.get.return_value = book
        form = form_class.return_value
        form.is_valid.return_value = True
        form.cleaned_data = {'book': SimpleNamespace(pk=7)}
        request = self.request_factory.post('/issue-books/')

        views.issue_book(request)

        form.add_error.assert_called_once_with(
            'book',
            'This book is no longer available. Choose another book.',
        )
        create_loan.assert_not_called()
        render.assert_called_once()


class ReturnBookViewTests(SimpleTestCase):
    def setUp(self):
        self.request_factory = RequestFactory()

    @patch('library.views.messages.success')
    @patch('library.views.messages.error')
    @patch('library.views.redirect', return_value=HttpResponse(status=302))
    @patch('library.views.Books.objects.select_for_update')
    @patch('library.views.Loans.objects.select_for_update')
    @patch('library.views.transaction.atomic', return_value=nullcontext())
    def test_return_marks_loan_and_restores_one_copy(
        self,
        atomic,
        select_loan,
        select_book,
        redirect,
        error_message,
        success_message,
    ):
        loan = SimpleNamespace(
            loan_status='Borrowed',
            return_date=None,
            book_id=9,
            save=Mock(),
        )
        book = SimpleNamespace(
            available_copies=1,
            total_copies=3,
            save=Mock(),
        )
        select_loan.return_value.get.return_value = loan
        select_book.return_value.get.return_value = book
        request = self.request_factory.post('/return-books/5/return/')

        response = views.return_book(request, loan_id=5)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(book.available_copies, 2)
        self.assertEqual(loan.loan_status, 'Returned')
        self.assertEqual(loan.return_date, views.timezone.localdate())
        book.save.assert_called_once_with(update_fields=['available_copies'])
        loan.save.assert_called_once_with(update_fields=['loan_status', 'return_date'])
        atomic.assert_called_once()
        success_message.assert_called_once()
        error_message.assert_not_called()

    @patch('library.views.messages.success')
    @patch('library.views.messages.error')
    @patch('library.views.redirect', return_value=HttpResponse(status=302))
    @patch('library.views.Books.objects.select_for_update')
    @patch('library.views.Loans.objects.select_for_update')
    @patch('library.views.transaction.atomic', return_value=nullcontext())
    def test_return_rejects_a_loan_already_returned(
        self,
        atomic,
        select_loan,
        select_book,
        redirect,
        error_message,
        success_message,
    ):
        loan = SimpleNamespace(
            loan_status='Returned',
            return_date=date(2026, 11, 29),
            book_id=9,
            save=Mock(),
        )
        select_loan.return_value.get.return_value = loan
        request = self.request_factory.post('/return-books/5/return/')

        response = views.return_book(request, loan_id=5)

        self.assertEqual(response.status_code, 302)
        select_book.assert_not_called()
        loan.save.assert_not_called()
        error_message.assert_called_once_with(
            request,
            'This loan has already been returned or is not active.',
        )
        success_message.assert_not_called()


class LoanHistoryViewTests(SimpleTestCase):
    def setUp(self):
        self.request_factory = RequestFactory()

    @patch('library.views.render', return_value=HttpResponse())
    @patch('library.views.Loans.objects.select_related')
    def test_overdue_filter_only_selects_borrowed_loans_past_due(
        self,
        select_related,
        render,
    ):
        queryset = Mock()
        queryset.all.return_value = queryset
        queryset.filter.return_value = queryset
        queryset.order_by.return_value = []
        select_related.return_value = queryset
        request = self.request_factory.get('/loans/', {'status': 'overdue'})

        response = views.loan_history(request)

        self.assertEqual(response.status_code, 200)
        queryset.filter.assert_called_once_with(
            loan_status__iexact='Borrowed',
            due_date__lt=views.timezone.localdate(),
        )
        self.assertEqual(
            render.call_args.args[2]['selected_status'],
            'overdue',
        )

    @patch('library.views.render', return_value=HttpResponse())
    @patch('library.views.Loans.objects.select_related')
    def test_invalid_status_filter_is_reported_and_shows_all_loans(
        self,
        select_related,
        render,
    ):
        queryset = Mock()
        queryset.all.return_value = queryset
        queryset.order_by.return_value = []
        select_related.return_value = queryset
        request = self.request_factory.get('/loans/', {'status': 'unknown'})

        response = views.loan_history(request)

        self.assertEqual(response.status_code, 200)
        queryset.filter.assert_not_called()
        context = render.call_args.args[2]
        self.assertEqual(context['selected_status'], 'all')
        self.assertEqual(
            context['filter_error'],
            'Unknown status filter; showing all loan records.',
        )


class IssueReturnWorkflowTests(SimpleTestCase):
    @patch('library.views.messages.success')
    @patch('library.views.redirect', return_value=HttpResponse(status=302))
    @patch('library.views.Loans.objects.create')
    @patch('library.views.Books.objects.select_for_update')
    @patch('library.views.Loans.objects.select_for_update')
    @patch('library.views.transaction.atomic', return_value=nullcontext())
    @patch('library.views.IssueBookForm')
    def test_issue_then_return_restores_original_availability(
        self,
        form_class,
        atomic,
        select_loan,
        select_book,
        create_loan,
        redirect,
        success_message,
    ):
        book = SimpleNamespace(
            pk=12,
            title='A Test Book',
            available_copies=1,
            total_copies=1,
            save=Mock(),
        )
        member = SimpleNamespace(member_name='A Reader')
        created_loans = []

        def create_loan_record(**fields):
            loan = SimpleNamespace(
                loan_status=fields['loan_status'],
                return_date=None,
                book_id=book.pk,
                save=Mock(),
            )
            created_loans.append(loan)
            return loan

        create_loan.side_effect = create_loan_record
        select_book.return_value.get.return_value = book
        select_loan.return_value.get.side_effect = lambda **kwargs: created_loans[0]
        form = form_class.return_value
        form.is_valid.return_value = True
        form.cleaned_data = {
            'book': SimpleNamespace(pk=book.pk),
            'member': member,
            'due_date': date(2026, 12, 14),
        }
        request_factory = RequestFactory()

        issue_response = views.issue_book(
            request_factory.post('/issue-books/'),
        )
        return_response = views.return_book(
            request_factory.post('/return-books/41/return/'),
            loan_id=41,
        )

        self.assertEqual(issue_response.status_code, 302)
        self.assertEqual(return_response.status_code, 302)
        self.assertEqual(len(created_loans), 1)
        self.assertEqual(created_loans[0].loan_status, 'Returned')
        self.assertEqual(created_loans[0].return_date, views.timezone.localdate())
        self.assertEqual(book.available_copies, 1)
        self.assertEqual(atomic.call_count, 2)
        self.assertEqual(success_message.call_count, 2)
