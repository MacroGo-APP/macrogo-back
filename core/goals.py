"""Metas congeladas: mudanças só valem de hoje para frente."""
from django.utils import timezone

from .models import DietUser, HydraUser, DietDayUser, HydraDayUser

PLAN_KEYS = {
    'Basal': 'basal',
    'Adicional Musculação': 'muscle',
    'Adicional Cardio': 'cardio',
}


def today():
    """Data de hoje no fuso configurado (America/Sao_Paulo)."""
    return timezone.localdate()


def current_goals(user):
    goals = {}
    for plan in DietUser.objects.filter(user=user):
        key = PLAN_KEYS.get(plan.type)
        if key:
            goals[key] = {
                "calories": float(plan.calories),
                "protein": float(plan.protein),
                "carbs": float(plan.carbo),
                "fat": float(plan.fat),
            }
    return goals


def current_water_goal(user_or_id):
    uid = getattr(user_or_id, 'pk', user_or_id)
    h = HydraUser.objects.filter(user_id=uid).first()
    return h.goal if h and h.is_active else None


def freeze_past_goals(user):
    """Chame ANTES de alterar qualquer meta. Grava as metas atuais nos dias
    passados que ainda não tinham foto, para que não sejam alterados."""
    t = today()
    goals = current_goals(user)
    if goals:
        DietDayUser.objects.filter(user=user, date__lt=t, goals__isnull=True).update(goals=goals)
    water = current_water_goal(user)
    if water:
        HydraDayUser.objects.filter(user=user, date__lt=t, goal__isnull=True).update(goal=water)
