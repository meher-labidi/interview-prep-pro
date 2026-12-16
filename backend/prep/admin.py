from django.contrib import admin

from .models import InterviewSession, Question


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    fields = ("position", "text", "score")
    readonly_fields = ("position", "text", "score")
    can_delete = False


@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = ("job_title", "company", "user", "status", "created_at")
    list_filter = ("status",)
    # CV text and answers are personal data: keep them out of the admin.
    exclude = ("cv_text", "job_description", "company_research", "interviewer_research", "summary")
    inlines = [QuestionInline]
