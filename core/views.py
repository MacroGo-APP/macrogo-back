from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.shortcuts import get_object_or_404
from datetime import datetime, date
from .models import (
    User, Macros, Muscle, Cardio, DietUser, TrainingDays, 
    Day, Training, DietDayUser
)
from .goals import today as local_today, current_goals, freeze_past_goals


WEEKDAY_MAP = {
    0: "Segunda-feira", 1: "Terça-feira", 2: "Quarta-feira",
    3: "Quinta-feira", 4: "Sexta-feira", 5: "Sábado", 6: "Domingo"
}

INPUT_DAY_MAP = {
    "mon": "Segunda-feira", "tue": "Terça-feira", "wed": "Quarta-feira",
    "thu": "Quinta-feira", "fri": "Sexta-feira", "sat": "Sábado", "sun": "Domingo"
}

ACTIVITY_FACTOR_MAP = {
    'Sedentário': 1.2, 'Levemente Ativo': 1.3, 'Moderadamente Ativo': 1.4,
    'Muito Ativo': 1.5, 'Extremamente Ativo': 1.6,
    'sedentario': 1.2, 'levemente_ativo': 1.3, 
    'moderadamente_ativo': 1.4, 'bastante_ativo': 1.5, 'extremamente_ativo': 1.6
}


def _recalculate_basal_diet(user):
    try:
        macros = Macros.objects.get(user=user)
        training = Training.objects.get_or_create(user=user)[0]
    except Macros.DoesNotExist: return

    today = local_today()
    age = today.year - user.birth_date.year - ((today.month, today.day) < (user.birth_date.month, user.birth_date.day))
    weight, height = float(user.weight), float(user.height)

    tmb = ((10 * weight) + (6.25 * height) - (5 * age) + 5) if user.sex == 'Masculino' else \
          ((10 * weight) + (6.25 * height) - (5 * age) - 161)

    factor = ACTIVITY_FACTOR_MAP.get(training.phisy_act, 1.2)
    meta = (tmb * factor) - (macros.deficit or 0) + (macros.superavit or 0)

    prot_g = weight * float(macros.protein)
    fat_g = weight * float(macros.fat)
    carb_g = max(0, (meta - ((prot_g * 4) + (fat_g * 9))) / 4)

    DietUser.objects.update_or_create(
        user=user, type='Basal',
        defaults={'calories': int(meta), 'protein': int(prot_g), 'fat': int(fat_g), 'carbo': int(carb_g)}
    )


def _sync_future_toggles(user, has_muscle, has_cardio):
    """Desativa treinos em dias futuros se o plano for removido."""
    future_days = DietDayUser.objects.filter(user=user, date__gte=local_today())
    updates = {}
    if not has_muscle: updates['workout_active'] = False
    if not has_cardio: updates['cardio_active'] = False
    if updates: future_days.update(**updates)

class HomeDataView(APIView):
    def get(self, request):
        user_id, date_str = request.query_params.get('user_id'), request.query_params.get('date')
        if not user_id or not date_str: return Response({"error": "Parâmetros inválidos"}, status=400)

        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            user = User.objects.get(id=user_id)
            day_name = WEEKDAY_MAP[target_date.weekday()]

            has_muscle = TrainingDays.objects.filter(day__name=day_name, muscle__user=user).exists()
            has_cardio = TrainingDays.objects.filter(day__name=day_name, cardio__user=user).exists()

            diet_day, _ = DietDayUser.objects.get_or_create(
                user=user, date=target_date,
                defaults={'workout_active': has_muscle, 'cardio_active': has_cardio}
            )

            # Dias passados usam a foto das metas daquele dia (não mudam mais).
            if target_date < local_today():
                if diet_day.goals is None:
                    diet_day.goals = current_goals(user)
                    diet_day.save(update_fields=['goals'])
                goals = diet_day.goals or {}
            else:
                goals = current_goals(user)

            return Response({
                "consumed": {
                    "calories": diet_day.total_calories, "protein": diet_day.total_protein,
                    "carbs": diet_day.total_carbs, "fat": diet_day.total_fat
                },
                "goals": goals,
                "toggles": {"muscle": diet_day.workout_active, "cardio": diet_day.cardio_active},
                "is_past": target_date < local_today()
            })
        except User.DoesNotExist: return Response({"error": "Usuário não encontrado"}, status=404)
        except Exception as e: return Response({"error": str(e)}, status=500)

class ToggleDayStatusView(APIView):
    def post(self, request):
        try:
            user = User.objects.get(id=request.data.get('user_id'))
            date_obj = datetime.strptime(request.data.get('date'), '%Y-%m-%d').date()
            if date_obj < local_today():
                return Response({"error": "Não é possível alterar as metas de um dia que já passou."}, status=400)
            day, _ = DietDayUser.objects.get_or_create(user=user, date=date_obj)
            
            if request.data.get('type') == 'muscle': day.workout_active = request.data.get('status')
            elif request.data.get('type') == 'cardio': day.cardio_active = request.data.get('status')
            day.save()
            return Response({"message": "Atualizado", "active": request.data.get('status')})
        except Exception as e: return Response({"error": str(e)}, status=400)

class WorkoutInfoView(APIView):
    def get(self, request, user_id):
        user = get_object_or_404(User, id=user_id)
        tr = Training.objects.filter(user=user).first()
        mc = Macros.objects.filter(user=user).first()
        mu = Muscle.objects.filter(user=user).first()
        ca = Cardio.objects.filter(user=user).first()

        def get_days(obj, type_str):
            if not obj: return []
            kwargs = {'muscle': obj} if type_str == 'muscle' else {'cardio': obj}
            return [td.day.name for td in TrainingDays.objects.filter(**kwargs)]

        return Response({
            "phisy_act": tr.phisy_act if tr else None,
            "obj_treino": tr.objective if tr else None,
            "obj_macro": mc.objective if mc else None,
            "deficit": mc.deficit if mc else 0,
            "superavit": mc.superavit if mc else 0,
            "macros": {"protein_ratio": mc.protein if mc else 0, "fat_ratio": mc.fat if mc else 0},
            "muscle": {"does_musculation": "S" if mu else "N", "duration": mu.duration if mu else None, 
                       "intensity": mu.intensity if mu else None, "days": get_days(mu, 'muscle')},
            "cardio": {"duration": ca.duration if ca else None, "intensity": ca.intensity if ca else None, 
                       "days": get_days(ca, 'cardio')}
        })

    def put(self, request, user_id):
        data, user = request.data, get_object_or_404(User, id=user_id)
        try:
            with transaction.atomic():
                freeze_past_goals(user)  # dias passados não mudam
                map_obj = {'perder_gordura': 'Perder Peso', 'manter_peso': 'Manter Peso', 'ganhar_massa': 'Ganhar Peso'}
                Macros.objects.update_or_create(user=user, defaults={
                    'objective': map_obj.get(data.get('objective'), 'Manter Peso'),
                    'deficit': data.get('Deficit', 0), 'superavit': data.get('Superavit', 0)
                })
                Training.objects.update_or_create(user=user, defaults={
                    'objective': data.get('objective'),
                    'phisy_act': data.get('exerciseLevel', 'Sedentário').replace('_', ' ').title()
                })

                def update_plan(is_active, model, d_type, prefix, days_key):
                    model.objects.filter(user=user).delete()
                    DietUser.objects.filter(user=user, type=d_type).delete()
                    if not is_active: return
                    
                    dur, intensity = int(data.get(f'{prefix}Duration', 0)), data.get(f'{prefix}Intensity', 'Média')
                    obj = model.objects.create(user=user, duration=dur, intensity=intensity)
                    
                    for dc in data.get(days_key, []):
                        if dn := INPUT_DAY_MAP.get(dc):
                            TrainingDays.objects.create(**{prefix.lower(): obj, 'day': Day.objects.get(name=dn)})
                    
                    met = (6 if intensity == 'Alta' else 4) if prefix == 'Muscle' else (8 if intensity == 'Alta' else 5)
                    cal = dur * met
                    DietUser.objects.create(user=user, type=d_type, calories=cal, protein=0, fat=0, carbo=int(cal/4))

                update_plan(data.get('DoesMusculation'), Muscle, 'Adicional Musculação', 'Muscle', 'MuscleDays')
                update_plan(data.get('DoesCardio'), Cardio, 'Adicional Cardio', 'Cardio', 'CardioDays')

                _recalculate_basal_diet(user)
                _sync_future_toggles(user, data.get('DoesMusculation'), data.get('DoesCardio'))

            return Response({"message": "Dados atualizados com sucesso!"})
        except Exception as e: return Response({"error": str(e)}, status=400)

class MacroUpdateView(APIView):
    def put(self, request, user_id):
        try:
            user = User.objects.get(id=user_id)
            macros = Macros.objects.get(user=user)
            freeze_past_goals(user)  # dias passados não mudam
            if 'ProteinRatio' in request.data: macros.protein = request.data['ProteinRatio']
            if 'FatRatio' in request.data: macros.fat = request.data['FatRatio']
            macros.save()
            _recalculate_basal_diet(user)
            return Response({"message": "Rácios atualizados."})
        except Exception as e: return Response({"error": str(e)}, status=400)
