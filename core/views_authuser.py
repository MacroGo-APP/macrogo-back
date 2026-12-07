from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.contrib.auth import authenticate
from datetime import datetime
from decimal import Decimal
from datetime import datetime
from core.views import _recalculate_basal_diet
from .goals import freeze_past_goals
from .models import (
    User, Macros, Training, HydraUser
)


class UserUpdateView(APIView):
    def get(self, request, user_id):
        u = get_object_or_404(User, id=user_id)
        return Response({"name": u.name, "email": u.email, "birth_date": u.birth_date, "sex": u.sex, "height": u.height, "weight": u.weight})

    def put(self, request, user_id):
        data, user = request.data, get_object_or_404(User, id=user_id)
        try:
            recalc = False
            freeze_past_goals(user)  # dias passados não mudam
            if 'name' in data: user.name = data['name']
            if 'email' in data: user.email = data['email']
            if 'password' in data: user.set_password(data['password'])
            
            if 'height' in data and int(data['height']) != user.height:
                user.height = int(data['height'])
                recalc = True
            
            if 'weight' in data and Decimal(str(data['weight'])) != user.weight:
                user.weight = Decimal(str(data['weight']))
                recalc = True
                HydraUser.objects.filter(user=user).update(goal=int(user.weight * 35))

            if 'birth_date' in data:
                try: new_d = datetime.strptime(data['birth_date'], '%Y-%m-%d').date()
                except: new_d = datetime.strptime(data['birth_date'], '%d/%m/%Y').date()
                if user.birth_date != new_d:
                    user.birth_date = new_d
                    recalc = True

            user.save()
            if recalc: _recalculate_basal_diet(user)
            return Response({"message": "Perfil atualizado."})
        except Exception as e: return Response({"error": str(e)}, status=400)

class RegisterUserView(APIView):
    def post(self, request):
        d = request.data
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=d['Email'], name=d['Name'], password=d['Password'],
                    birth_date=datetime.strptime(d['Date'], '%Y-%m-%d').date(),
                    sex=d['Sex'], height=d['Height'], weight=d['Weight']
                )
                
                map_obj = {"Perda de Peso": "Perder Peso", "Ganho de Massa": "Ganhar Peso", "Manutenção": "Manter Peso"}
                Macros.objects.create(
                    user=user, objective=map_obj.get(d.get('Objective'), "Manter Peso"),
                    protein=d['ProteinRatio'], fat=d['FatRatio'],
                    deficit=d.get('Deficit', 0), superavit=d.get('Superavit', 0)
                )

                Training.objects.create(user=user, phisy_act=d.get('ActivityLevel', 'Sedentário'), objective="Manutenção")
                HydraUser.objects.create(user=user, is_active=False)
                
                _recalculate_basal_diet(user)
                return Response({"message": "Cadastrado!", "user_id": user.id}, status=201)
        except Exception as e: return Response({"error": str(e)}, status=400)

class LoginView(APIView):
    permission_classes = []
    def post(self, request):
        u = authenticate(request, username=request.data.get('email'), password=request.data.get('password'))
        return Response({'user_id': u.id, 'name': u.name}) if u else Response({'error': 'Credenciais inválidas'}, status=401)