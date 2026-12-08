from django.urls import path

from . import views

app_name = 'library'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('books/', views.book_list, name='books'),
    path('books/add/', views.book_create, name='book_create'),
    path('books/<int:book_id>/edit/', views.book_edit, name='book_edit'),
    path('books/<int:book_id>/delete/', views.book_delete, name='book_delete'),
    path('members/', views.member_list, name='members'),
    path('members/add/', views.member_create, name='member_create'),
    path('members/<int:member_id>/edit/', views.member_edit, name='member_edit'),
    path('members/<int:member_id>/delete/', views.member_delete, name='member_delete'),
    path('issue-books/', views.issue_book, name='issue_book'),
    path('return-books/', views.return_book_list, name='return_book'),
    path('return-books/<int:loan_id>/return/', views.return_book, name='loan_return'),
    path('loans/', views.loan_history, name='loan_history'),
]
