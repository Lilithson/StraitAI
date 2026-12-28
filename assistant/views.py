import json
import logging
import re
import unicodedata
from functools import wraps
from uuid import UUID

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import Http404, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import provider, quota
from .access import Workspace
from .context import Context, InsufficientData, REFERENCE
from .models import Message

logger = logging.getLogger(__name__)


def workspace_view(view):
    @never_cache
    @wraps(view)
    def authorized(request, role, **kwargs):
        user = request.user
        if not user.is_authenticated:
            return JsonResponse({"error": "Sign in again to continue."}, status=401)
        if (role not in ("student", "instructor") or not user.is_active
                or not user.groups.filter(name=role.title()).exists()):
            return JsonResponse({"error": "Access denied."}, status=403)
        try:
            return view(request, Workspace(user, role), **kwargs)
        except Http404:
            return JsonResponse({"error": "This course or chat is unavailable."}, status=404)
    return authorized


def reply(workspace, status=200, **data):
    return JsonResponse({**data, **quota.allowance(workspace.user)}, status=status)


def page_offset(request):
    raw = request.GET.get("offset", "0")
    if len(raw) > 9 or not raw.isdecimal():
        raise Http404
    return int(raw)


@require_GET
@workspace_view
def index(request, workspace):
    start = page_offset(request)
    chats = list(workspace.chats.order_by("-updated_at", "-id")[start:start+21])
    history = []
    for chat in chats[:20]:
        allowed = workspace.accessible(chat)
        history.append({
            "id": chat.pk, "title": chat.title if allowed else "Previous academic scope",
            "available": allowed, "updated": chat.updated_at, "offering": chat.offering_id,
        })
    return reply(
        workspace, disabled=provider.disabled_reason(), history=history, more=len(chats) > 20,
        courses=[{"id": pk, "name": str(course)} for pk, course in workspace.offerings.items()],
        max_input=settings.AI_INPUT_CHARS,
    )


def serialize(message):
    data = {"author": message.author, "text": message.body, "created": message.created_at}
    if message.author != "assistant":
        return data

    def reference(match, field):
        value = message.references[match[1]]
        return value[field] if isinstance(value, dict) else value

    data["text"] = REFERENCE.sub(lambda m: reference(m, "figure"), message.body)
    figures = [
        message.references[key]["figure"]
        for key in dict.fromkeys(REFERENCE.findall(message.body))
        if isinstance(message.references[key], dict)
    ]
    if figures:
        data["reading_text"] = REFERENCE.sub(lambda m: reference(m, "label"), message.body)
        data["figures"] = figures
    return data


def check_in_reply(question):
    normalized = unicodedata.normalize("NFKD", question.casefold().replace("ı", "i"))
    normalized = normalized.encode("ascii", "ignore").decode("ascii")
    normalized = " ".join(re.sub(r"[!?,.]+", " ", normalized).split())
    if re.fullmatch(
        r"slm|selam|merhaba|yardim eder misin|(?:(?:slm|selam|merhaba) )?calisiyo(?:n|r)? mu(?:sun)?",
        normalized,
    ):
        return "Merhaba! Buradayım. Ders sonuçlarını, öğrenme çıktılarını veya çalışma planını konuşabiliriz."
    if re.fullmatch(
        r"hi|hello|hey|help|can you help(?: me)?|(?:(?:hi|hello|hey) )?are you (?:there|working(?: right now)?)",
        normalized,
    ):
        return "Hi! I’m here. Ask me about your course results, outcomes, or what to work on next."
    return None


@require_http_methods(["GET", "DELETE"])
@workspace_view
def detail(request, workspace, pk):
    if pk > 2**63 - 1:
        raise Http404
    if request.method == "DELETE":
        # Allow the owner to erase a chat even after losing access to a course.
        deleted, _ = workspace.chats.filter(pk=pk).delete()
        if not deleted:
            raise Http404
        return reply(workspace)
    chat = workspace.conversation(pk)
    start = page_offset(request)
    messages = list(chat.messages.order_by("-id")[start:start+51])
    return reply(workspace, id=pk, offering=chat.offering_id, more=len(messages) > 50,
                 messages=[serialize(m) for m in reversed(messages[:50])])


def parse(request):
    if request.content_type != "application/json" or int(request.META.get("CONTENT_LENGTH") or 0) > 16384:
        raise ValueError
    data = json.loads(request.read(16385))
    if not isinstance(data, dict) or set(data) != {"question", "request_id", "offering", "chat"}:
        raise ValueError
    question = data["question"]
    if (not isinstance(question, str) or not question.strip() or len(question) > settings.AI_INPUT_CHARS
            or "\x00" in question):
        raise ValueError
    question.encode("utf-8")
    for field in ("chat", "offering"):
        pk = data[field]
        if pk is not None and (type(pk) is not int or not 0 < pk < 2**63):
            raise ValueError
    return question.strip(), UUID(str(data["request_id"])), data["offering"], data["chat"]


@transaction.atomic
def save_exchange(workspace, chat_id, offering_id, scope, question, answer, references):
    # Check again after external I/O. Never resurrect a deleted chat or store
    # a response for a revoked assignment.
    if not get_user_model().objects.filter(
        pk=workspace.user.pk, is_active=True, groups__name=workspace.role.title()
    ).exists():
        raise Http404
    current = Workspace(workspace.user, workspace.role)
    if current.scope(offering_id) != scope:
        raise Http404
    if chat_id:
        chat = current.conversation(chat_id, lock=True)
        chat.save(update_fields=["updated_at"])
    else:
        chat = current.chats.create(owner=workspace.user, role=workspace.role,
                                   scope=scope, offering_id=offering_id, title=question[:80])
    messages = Message.objects.bulk_create([
        Message(conversation=chat, author="user", body=question),
        Message(conversation=chat, author="assistant", body=answer, references=references),
    ])
    return chat.pk, [serialize(m) for m in messages]


@require_POST
@workspace_view
@sensitive_variables()
def send(request, workspace):
    disabled = provider.disabled_reason()
    if disabled:
        return reply(workspace, 503, error=disabled, disabled=disabled)
    try:
        question, request_id, offering_id, chat_id = parse(request)
    except (ValueError, RecursionError):
        return reply(workspace, 400, error=f"Enter a valid question up to {settings.AI_INPUT_CHARS} characters.")
    scope = workspace.scope(offering_id)
    chat = workspace.conversation(chat_id) if chat_id else None
    if chat and chat.offering_id != offering_id:
        raise Http404
    check_in = check_in_reply(question)
    if check_in:
        pk, messages = save_exchange(workspace, chat_id, offering_id, scope, question, check_in, {})
        return reply(workspace, id=pk, messages=messages)
    status = quota.allowance(workspace.user)
    if status["blocked"]:
        return JsonResponse({**status, "error": status["blocked"]}, status=429)
    recent = []
    if chat:
        recent = list(chat.messages.order_by("-id")[:settings.AI_HISTORY_MESSAGES])
    try:
        context = Context(workspace, offering_id, question, recent)
    except InsufficientData as exc:
        return reply(workspace, 422, error=str(exc))
    history = []
    for message in reversed(recent):
        text = context.redact(message.body)
        if message.author == "user":
            text = context.mask_labels(text)
        history.append({"author": message.author, "text": text[:600]})
    try:
        attempt = quota.reserve(workspace.user, request_id)
    except quota.Refused as exc:
        return reply(workspace, exc.status, error=exc.reason)
    try:
        answer = provider.generate(workspace.role, context.facts, history, context.question)
        answer, references = context.validate_reply(answer)
    except provider.UnverifiedReply as exc:
        logger.warning("Academic assistant reply rejected: reason=%s role=%s", exc.reason, workspace.role)
        return reply(workspace, 503, error=str(exc))
    except provider.Unavailable as exc:
        return reply(workspace, 503, error=str(exc))
    except Exception as exc:
        # Transport exceptions can include prompts or credentials. Never echo or log them.
        if isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower():
            return reply(workspace, 504, error="The assistant timed out. Please try later.")
        return reply(workspace, 503, error="The assistant is temporarily unavailable.")
    else:
        pk, messages = save_exchange(workspace, chat_id, offering_id, scope, question, answer, references)
    finally:
        attempt.pending = False
        attempt.save(update_fields=["pending"])
    return reply(workspace, id=pk, messages=messages)
