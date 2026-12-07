from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from .models import HydraUser, User, HydraDayUser
from .goals import today as local_today, current_water_goal, freeze_past_goals
from datetime import datetime


class HydraStatusView(APIView):
    def get(self, request, user_id):
        h = HydraUser.objects.filter(user_id=user_id).first()
        return Response({"is_active": h.is_active if h else False})

class HydraSetupView(APIView):
    def get(self, request, user_id):
        h = HydraUser.objects.filter(user_id=user_id).first()
        return Response({"is_active": h.is_active, "goal": h.goal, "person_cup": h.person_cup} if h else {"is_active": False})

    def put(self, request, user_id):
        try:
            u = User.objects.get(id=user_id)
            freeze_past_goals(u)  # dias passados mantêm a meta antiga
            meta = float(u.weight) * 35
            if request.data.get('clima') in ['quente', 'muito_quente']: meta += 500 if request.data['clima'] == 'quente' else 1000
            if request.data.get('sede') == 'sim': meta += 350
            
            h, _ = HydraUser.objects.update_or_create(user=u, defaults={'is_active': True, 'goal': int(meta)})
            if not h.person_cup: h.person_cup = 250; h.save()
            return Response({"message": "Hidratação atualizada", "goal": int(meta)})
        except Exception as e: return Response({"error": str(e)}, status=400)

class HydraIntakeView(APIView):
    def get(self, request):
        user_id = request.query_params.get('user_id')
        date_str = request.query_params.get('date')
        
        if not user_id or not date_str:
            return Response({"amount": 0, "goal": None}, status=200)

        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            log = HydraDayUser.objects.filter(user_id=user_id, date=target_date).first()

            # Dias passados usam a meta daquele dia; hoje/futuro usam a meta atual.
            goal = None
            if target_date < local_today() and log is not None and log.goal is not None:
                goal = log.goal
            else:
                goal = current_water_goal(user_id)
                if target_date < local_today() and log is not None and goal:
                    log.goal = goal
                    log.save(update_fields=['goal'])

            return Response({"amount": log.ml if log else 0, "goal": goal}, status=200)
        except Exception as e:
            return Response({"amount": 0, "goal": None}, status=200)

    def post(self, request):
        """amount > 0 adiciona; amount < 0 remove (nunca fica abaixo de 0)."""
        try:
            user_id = request.data.get('user_id')
            date_str = request.data.get('date')
            delta = int(request.data.get('amount'))

            if delta == 0 or abs(delta) > 10000:
                return Response({"error": "Quantidade inválida"}, status=400)

            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            user = User.objects.get(id=user_id)

            with transaction.atomic():
                log, created = HydraDayUser.objects.select_for_update().get_or_create(
                    user=user, date=target_date, defaults={'ml': 0}
                )
                if created and target_date < local_today():
                    log.goal = current_water_goal(user)
                log.ml = max(0, log.ml + delta)
                log.save()

            return Response({"message": "Água atualizada", "total": log.ml}, status=200)

        except Exception as e:
            return Response({"error": str(e)}, status=400)
