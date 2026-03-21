from rest_framework.views import APIView
from rest_framework.response import Response
from .models import HydraUser, User, HydraDayUser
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
            return Response({"amount": 0}, status=200)

        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            log = HydraDayUser.objects.filter(user_id=user_id, date=target_date).first()
            return Response({"amount": log.ml if log else 0}, status=200) # Campo 'ml'
        except Exception as e:
            return Response({"amount": 0}, status=200)

    def post(self, request):
        try:
            user_id = request.data.get('user_id')
            date_str = request.data.get('date')
            add_amount = int(request.data.get('amount'))

            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            user = User.objects.get(id=user_id)
            log, created = HydraDayUser.objects.get_or_create(
                user=user, 
                date=target_date, 
                defaults={'ml': 0}
            )

            log.ml += add_amount
            log.save()

            return Response({"message": "Água adicionada", "total": log.ml}, status=200)

        except Exception as e:
            return Response({"error": str(e)}, status=400)