"""Представления трекера привычек."""

import csv
from collections import Counter
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import CategoryForm, HabitEntryForm, HabitForm
from .models import Category, Habit, HabitEntry

DONE_FILTER = Q(habit__target_type=Habit.TargetType.BOOLEAN, value__gte=1) | Q(
    habit__target_type=Habit.TargetType.NUMERIC, value__gte=F("habit__target_value")
)


def home(request):
    """Главная страница. Авторизованных сразу ведём на дашборд."""
    if request.user.is_authenticated:
        return redirect("tracker:dashboard")
    return render(request, "home.html")


def _parse_date(value, default=None):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return default


def _filtered_entries(request):
    """Возвращает журнал отметок пользователя с учётом фильтров из GET."""
    entries = (
        HabitEntry.objects.filter(habit__user=request.user)
        .select_related("habit", "habit__category")
        .order_by("-date", "habit__name")
    )

    category_id = request.GET.get("category", "")
    habit_id = request.GET.get("habit", "")
    status = request.GET.get("status", "")
    date_from = _parse_date(request.GET.get("date_from"))
    date_to = _parse_date(request.GET.get("date_to"))

    if category_id.isdigit():
        entries = entries.filter(habit__category_id=category_id)
    if habit_id.isdigit():
        entries = entries.filter(habit_id=habit_id)
    if date_from:
        entries = entries.filter(date__gte=date_from)
    if date_to:
        entries = entries.filter(date__lte=date_to)
    if status == "done":
        entries = entries.filter(DONE_FILTER)
    elif status == "missed":
        entries = entries.exclude(DONE_FILTER)

    return entries, {
        "category": category_id,
        "habit": habit_id,
        "status": status,
        "date_from": date_from,
        "date_to": date_to,
    }


@login_required
def dashboard(request):
    """Сводка на сегодня: отметки, серии и обзор недели."""
    today = timezone.localdate()
    habits = list(
        Habit.objects.filter(user=request.user, is_archived=False)
        .select_related("category")
        .prefetch_related("entries")
    )

    habit_rows = []
    done_sets = {}
    done_count = 0
    for habit in habits:
        entries = list(habit.entries.all())
        done = {entry.date for entry in entries if entry.is_done}
        done_sets[habit.pk] = done
        entry_today = next((entry for entry in entries if entry.date == today), None)
        is_done = bool(entry_today and entry_today.is_done)
        if is_done:
            done_count += 1
        habit_rows.append(
            {
                "habit": habit,
                "entry": entry_today,
                "is_done": is_done,
                "streak": habit.current_streak(today),
            }
        )

    total = len(habits)
    week_days = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        done = sum(1 for done in done_sets.values() if day in done)
        week_days.append(
            {
                "date": day,
                "done": done,
                "total": total,
                "percent": round(done / total * 100) if total else 0,
            }
        )

    context = {
        "habit_rows": habit_rows,
        "today": today,
        "done_count": done_count,
        "total_count": total,
        "week_days": week_days,
        "best_streak": max((row["streak"] for row in habit_rows), default=0),
    }
    return render(request, "tracker/dashboard.html", context)


@login_required
def habit_list(request):
    """Список привычек с фильтром по категории, статусу и поиску."""
    habits = (
        Habit.objects.filter(user=request.user)
        .select_related("category")
        .prefetch_related("entries")
    )

    category_id = request.GET.get("category", "")
    status = request.GET.get("status", "active")
    query = request.GET.get("q", "").strip()

    if category_id.isdigit():
        habits = habits.filter(category_id=category_id)
    if status == "active":
        habits = habits.filter(is_archived=False)
    elif status == "archived":
        habits = habits.filter(is_archived=True)
    if query:
        habits = habits.filter(Q(name__icontains=query) | Q(description__icontains=query))

    habits = list(habits)
    for habit in habits:
        habit.streak = habit.current_streak()
        habit.rate = habit.completion_rate(30)

    context = {
        "habits": habits,
        "categories": Category.objects.filter(user=request.user),
        "selected_category": category_id,
        "status": status,
        "query": query,
    }
    return render(request, "tracker/habit_list.html", context)


@login_required
def habit_detail(request, pk):
    """Карточка привычки: статистика, график и история отметок."""
    habit = get_object_or_404(
        Habit.objects.select_related("category"), pk=pk, user=request.user
    )

    today = timezone.localdate()
    start = today - timedelta(days=29)
    entries = list(habit.entries_between(start, today))
    by_date = {entry.date: entry for entry in entries}

    chart_labels = []
    chart_values = []
    chart_done = []
    for offset in range(30):
        day = start + timedelta(days=offset)
        entry = by_date.get(day)
        chart_labels.append(day.strftime("%d.%m"))
        chart_values.append(entry.value if entry else 0)
        chart_done.append(1 if entry and entry.is_done else 0)

    context = {
        "habit": habit,
        "current_streak": habit.current_streak(today),
        "longest_streak": habit.longest_streak(),
        "completion_rate": habit.completion_rate(30, today),
        "total_done": sum(1 for entry in habit.entries.all() if entry.is_done),
        "entry_form": HabitEntryForm(habit=habit, initial={"date": today}),
        "recent_entries": habit.entries.select_related("habit")[:30],
        "chart_labels": chart_labels,
        "chart_values": chart_values,
        "chart_done": chart_done,
        "today": today,
    }
    return render(request, "tracker/habit_detail.html", context)


@login_required
def habit_create(request):
    form = HabitForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        habit = form.save(commit=False)
        habit.user = request.user
        habit.save()
        messages.success(request, f"Привычка «{habit.name}» создана.")
        return redirect(habit.get_absolute_url())
    return render(
        request,
        "tracker/habit_form.html",
        {"form": form, "title": "Новая привычка"},
    )


@login_required
def habit_edit(request, pk):
    habit = get_object_or_404(Habit, pk=pk, user=request.user)
    form = HabitForm(request.POST or None, instance=habit, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения сохранены.")
        return redirect(habit.get_absolute_url())
    return render(
        request,
        "tracker/habit_form.html",
        {"form": form, "title": f"Редактирование: {habit.name}", "habit": habit},
    )


@login_required
def habit_delete(request, pk):
    habit = get_object_or_404(Habit, pk=pk, user=request.user)
    if request.method == "POST":
        name = habit.name
        habit.delete()
        messages.success(request, f"Привычка «{name}» удалена.")
        return redirect("tracker:habit_list")
    return render(request, "tracker/habit_confirm_delete.html", {"habit": habit})


@login_required
def category_list(request):
    categories = Category.objects.filter(user=request.user).annotate(
        habits_count_db=Count("habits")
    )
    return render(
        request, "tracker/category_list.html", {"categories": categories}
    )


@login_required
def category_create(request):
    form = CategoryForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        category = form.save(commit=False)
        category.user = request.user
        category.save()
        messages.success(request, f"Категория «{category.name}» создана.")
        return redirect("tracker:category_list")
    return render(
        request,
        "tracker/category_form.html",
        {"form": form, "title": "Новая категория"},
    )


@login_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    form = CategoryForm(request.POST or None, instance=category, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения сохранены.")
        return redirect("tracker:category_list")
    return render(
        request,
        "tracker/category_form.html",
        {"form": form, "title": f"Редактирование: {category.name}"},
    )


@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == "POST":
        name = category.name
        category.delete()
        messages.success(request, f"Категория «{name}» удалена.")
        return redirect("tracker:category_list")
    return render(
        request, "tracker/category_confirm_delete.html", {"category": category}
    )


@login_required
@require_POST
def log_entry(request, pk):
    """Создаёт или обновляет отметку привычки за выбранный день."""
    habit = get_object_or_404(Habit, pk=pk, user=request.user)
    form = HabitEntryForm(request.POST, habit=habit)
    if form.is_valid():
        entry, created = HabitEntry.objects.update_or_create(
            habit=habit,
            date=form.cleaned_data["date"],
            defaults={
                "value": form.cleaned_data["value"],
                "note": form.cleaned_data.get("note", ""),
            },
        )
        if entry.value == 0:
            entry.delete()
            messages.info(request, "Отметка удалена.")
        else:
            messages.success(
                request,
                f"Отмечено: {habit.name} — {entry.value} {habit.unit}.",
            )
    else:
        messages.error(request, "Не удалось сохранить отметку. Проверьте данные.")
    return redirect(_safe_next(request) or "tracker:dashboard")


@login_required
@require_POST
def toggle_entry(request, pk):
    """Быстрая отметка «сделано / не сделано» для привычки на сегодня."""
    habit = get_object_or_404(Habit, pk=pk, user=request.user)
    day = _parse_date(request.POST.get("date"), timezone.localdate())
    entry = habit.entries.filter(date=day).first()
    if entry and entry.is_done:
        entry.delete()
        messages.info(request, f"Отметка снята: {habit.name}.")
    else:
        HabitEntry.objects.update_or_create(
            habit=habit,
            date=day,
            defaults={"value": max(habit.target_value, 1)},
        )
        messages.success(request, f"Отмечено: {habit.name}.")
    return redirect(_safe_next(request) or "tracker:dashboard")


@login_required
@require_POST
def entry_delete(request, pk):
    entry = get_object_or_404(HabitEntry, pk=pk, habit__user=request.user)
    habit = entry.habit
    entry.delete()
    messages.info(request, f"Отметка «{habit.name}» удалена.")
    return redirect(_safe_next(request) or "tracker:dashboard")


def _safe_next(request):
    """Извлекает локальный адрес возврата из POST/GET, игнорируя внешние."""
    target = request.POST.get("next") or request.GET.get("next")
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return None


@login_required
def log_list(request):
    """Журнал отметок с фильтрами по датам и категориям."""
    entries, filters = _filtered_entries(request)
    entries = list(entries[:500])

    context = {
        "entries": entries,
        "categories": Category.objects.filter(user=request.user),
        "habits": Habit.objects.filter(user=request.user),
        "filters": filters,
        "done_total": sum(1 for entry in entries if entry.is_done),
        "count_total": len(entries),
    }
    return render(request, "tracker/log_list.html", context)


@login_required
def stats(request):
    """Статистика с графиками: динамика выполнения и разбивка по категориям."""
    entries_qs, filters = _filtered_entries(request)

    date_to = filters["date_to"] or timezone.localdate()
    date_from = filters["date_from"] or (date_to - timedelta(days=29))
    if date_from > date_to:
        date_from, date_to = date_to, date_from

    range_entries = list(
        entries_qs.filter(date__range=(date_from, date_to)).select_related(
            "habit", "habit__category"
        )
    )

    done_counts = Counter()
    category_counts = Counter()
    for entry in range_entries:
        if entry.is_done:
            done_counts[entry.date] += 1
            label = entry.habit.category.name if entry.habit.category else "Без категории"
            category_counts[label] += 1

    labels = []
    values = []
    day = date_from
    while day <= date_to:
        labels.append(day.strftime("%d.%m"))
        values.append(done_counts.get(day, 0))
        day += timedelta(days=1)

    total_days = (date_to - date_from).days + 1
    context = {
        "categories": Category.objects.filter(user=request.user),
        "habits": Habit.objects.filter(user=request.user),
        "filters": filters,
        "date_from": date_from,
        "date_to": date_to,
        "total_done": sum(values),
        "total_days": total_days,
        "active_habits": Habit.objects.filter(
            user=request.user, is_archived=False
        ).count(),
        "avg_per_day": round(sum(values) / total_days, 1) if total_days else 0,
        "line_labels": labels,
        "line_values": values,
        "category_labels": list(category_counts.keys()),
        "category_values": list(category_counts.values()),
        "has_data": bool(range_entries),
    }
    return render(request, "tracker/stats.html", context)


@login_required
def export_csv(request):
    """Выгрузка отфильтрованного журнала в CSV."""
    entries, _ = _filtered_entries(request)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="habitracker.csv"'
    response.write("\ufeff")  # BOM, чтобы Excel корректно открывал кириллицу

    writer = csv.writer(response, delimiter=";")
    writer.writerow(
        ["Дата", "Привычка", "Категория", "Значение", "Единица", "Выполнено", "Заметка"]
    )
    for entry in entries:
        writer.writerow(
            [
                entry.date.strftime("%d.%m.%Y"),
                entry.habit.name,
                entry.habit.category.name if entry.habit.category else "",
                entry.value,
                entry.habit.unit,
                "да" if entry.is_done else "нет",
                entry.note,
            ]
        )
    return response
