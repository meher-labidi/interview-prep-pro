from django.conf import settings
from django.db import models
from django.db.models import Avg


class InterviewSession(models.Model):
    ACTIVE = "active"
    FINISHED = "finished"
    STATUSES = [(ACTIVE, "In progress"), (FINISHED, "Finished")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interview_sessions")
    job_title = models.CharField(max_length=150)
    company = models.CharField(max_length=150)
    location = models.CharField(max_length=150, blank=True)
    interviewer = models.CharField(max_length=150, blank=True)
    job_description = models.TextField()
    cv_text = models.TextField()
    company_research = models.TextField(blank=True)
    interviewer_research = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=ACTIVE)
    summary = models.TextField(blank=True)
    used_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.job_title} @ {self.company}"

    @property
    def is_finished(self) -> bool:
        return self.status == self.FINISHED

    @property
    def answered_count(self) -> int:
        return self.questions.exclude(answer="").count()

    @property
    def total_questions(self) -> int:
        return self.questions.count()

    @property
    def average_score(self):
        value = self.questions.exclude(score__isnull=True).aggregate(avg=Avg("score"))["avg"]
        return round(value, 1) if value is not None else None

    def next_question(self):
        return self.questions.filter(answer="").order_by("position").first()


class Question(models.Model):
    session = models.ForeignKey(InterviewSession, on_delete=models.CASCADE, related_name="questions")
    position = models.PositiveSmallIntegerField()
    text = models.TextField()
    answer = models.TextField(blank=True)
    feedback = models.TextField(blank=True)
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["position"]
        unique_together = [("session", "position")]

    def __str__(self):
        return f"Q{self.position}: {self.text[:50]}"

    @property
    def is_answered(self) -> bool:
        return bool(self.answer)

    @property
    def score_level(self) -> str:
        if self.score is None:
            return "none"
        return "high" if self.score >= 8 else "mid" if self.score >= 5 else "low"
