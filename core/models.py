from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator


class User(AbstractUser):
    ROLE_CHOICES = (
        ('ORGANIZER', 'Organizer'),
        ('JUDGE', 'Judge'),
        ('STUDENT', 'Student'),
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='STUDENT')

    is_available = models.BooleanField(default=True)

    expertise = models.CharField(max_length=255, blank=True, default="")

    groups = models.ManyToManyField(
        'auth.Group',
        related_name='core_user_groups',
        blank=True
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='core_user_permissions',
        blank=True
    )

    def __str__(self):
        return self.username


class Conference(models.Model):
    STATUS_CHOICES = (
        ('DRAFT', 'Draft'),
        ('ACTIVE', 'Active'),
        ('CLOSED', 'Closed'),
    )

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    presenter_name = models.CharField(max_length=200)
    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='organized_conferences')
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    submission_deadline = models.DateTimeField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='DRAFT')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class ReviewerAssignment(models.Model):
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='reviewer_assignments')
    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviewer_assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['conference', 'reviewer']

    def __str__(self):
        return f"{self.reviewer.username} - {self.conference.name}"


class Presentation(models.Model):
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='presentations')
    title = models.CharField(max_length=255)
    presenter_name = models.CharField(max_length=200, blank=True)
    required_judges = models.PositiveIntegerField(default=3, validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'title']

    def __str__(self):
        return f"{self.title} ({self.conference.name})"


class PresentationJudgeAssignment(models.Model):
    presentation = models.ForeignKey(Presentation, on_delete=models.CASCADE, related_name='judge_assignments')
    judge = models.ForeignKey(User, on_delete=models.CASCADE, related_name='presentation_assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['presentation', 'judge']
        ordering = ['-assigned_at']

    def __str__(self):
        return f"{self.judge.username} -> {self.presentation.title}"


class Evaluation(models.Model):
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='evaluations', null=True, blank=True)
    date = models.DateTimeField(auto_now_add=True)
    judge_name = models.CharField(max_length=100)
    showcase_name = models.CharField(max_length=200)

    creativity = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(20)])
    technical = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(20)])
    presentation = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(20)])
    impact = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(20)])
    execution = models.IntegerField(validators=[MinValueValidator(0), MaxValueValidator(20)])
    comments = models.TextField(blank=True, null=True)

    @property
    def total_score(self):
        return self.creativity + self.technical + self.presentation + self.impact + self.execution

    def __str__(self):
        return self.showcase_name


class EvaluationCriteria(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    max_score = models.IntegerField(default=20, validators=[MinValueValidator(1), MaxValueValidator(100)])

    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_criteria',
                                  limit_choices_to={'role': 'ORGANIZER'})
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='evaluation_criteria',
                                   null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ['order', 'name']

    def __str__(self):
        return f"{self.name} (Max: {self.max_score})"


class CriteriaAssignment(models.Model):
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE, related_name='criteria_assignments')
    judge = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assigned_criteria',
                              limit_choices_to={'role': 'JUDGE'})
    criteria = models.ManyToManyField(EvaluationCriteria, related_name='assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)
    assigned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True,
                                    related_name='criteria_assignments_made',
                                    limit_choices_to={'role': 'ORGANIZER'})

    class Meta:
        unique_together = ['conference', 'judge']
        ordering = ['-assigned_at']

    def __str__(self):
        return f"{self.judge.username} - {self.conference.name}"
