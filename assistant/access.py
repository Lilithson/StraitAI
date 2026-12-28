from hashlib import sha256

from django.db.models import F
from django.http import Http404

from academics.models import CourseOffering, StudentProfile

from .models import Conversation


class Workspace:
    """Use the same group and offering predicates as the two dashboards."""

    def __init__(self, user, role):
        self.user = user
        self.role = role
        offerings = CourseOffering.objects.select_related("course", "term")
        self.student = None
        if role == "student":
            self.student = StudentProfile.objects.select_related("department").filter(user=user).first()
            offerings = offerings.filter(
                enrollments__student__user=user,
                enrollments__student__department_id=F("course__department_id"),
            )
        else:
            offerings = offerings.filter(instructor__user=user)
        self.offerings = {course.pk: course for course in offerings.order_by(
            "-term__start_date", "course__code", "pk"
        )}
        self.chats = Conversation.objects.filter(owner=user, role=role)

    def scope(self, offering_id):
        if offering_id is not None and offering_id not in self.offerings:
            raise Http404
        # Personal POs can depend on every enrollment, even in a single-course chat.
        ids = list(self.offerings) if self.role == "student" or offering_id is None else [offering_id]
        return sha256(str((offering_id, ids)).encode()).hexdigest()

    def accessible(self, chat):
        return (chat.offering_id is None or chat.offering_id in self.offerings) and (
            chat.scope == self.scope(chat.offering_id)
        )

    def conversation(self, pk, *, lock=False):
        chats = self.chats.select_for_update() if lock else self.chats
        chat = chats.filter(pk=pk).first()
        if not chat or not self.accessible(chat):
            raise Http404
        return chat
