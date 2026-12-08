from django.db import models


class Books(models.Model):
    book_id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=150)
    author = models.CharField(max_length=100)
    category = models.CharField(max_length=50, blank=True, null=True)
    isbn = models.CharField(unique=True, max_length=30, blank=True, null=True)
    publisher = models.CharField(max_length=100, blank=True, null=True)
    publication_year = models.IntegerField(blank=True, null=True)
    total_copies = models.IntegerField(blank=True, null=True)
    available_copies = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'books'

    def __str__(self):
        return f"{self.title} by {self.author}"


class Members(models.Model):
    member_id = models.AutoField(primary_key=True)
    member_name = models.CharField(max_length=100)
    email = models.CharField(unique=True, max_length=100, blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    join_date = models.DateField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'members'

    def __str__(self):
        return self.member_name


class Loans(models.Model):
    loan_id = models.AutoField(primary_key=True)
    book = models.ForeignKey(Books, models.DO_NOTHING, blank=True, null=True)
    member = models.ForeignKey(Members, models.DO_NOTHING, blank=True, null=True)
    issue_date = models.DateField()
    due_date = models.DateField()
    return_date = models.DateField(blank=True, null=True)
    loan_status = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'loans'

    def __str__(self):
        book_title = self.book.title if self.book else "Unknown Book"
        member_name = self.member.member_name if self.member else "Unknown Member"
        return f"Loan #{self.loan_id}: {book_title} -> {member_name} ({self.loan_status})"
