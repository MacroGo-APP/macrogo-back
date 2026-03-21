from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from datetime import datetime
from decimal import Decimal
from .models import User, DietDayUser, Meal, MealItem 

class AddMealView(APIView):
    
    def post(self, request):
        try:
            data = request.data
            
            user_id = data.get('user_id')
            meal_name = data.get('meal_type')
            foods_list = data.get('foods', [])
            date_str = data.get('date') 
            
            ALLOWED_MEALS = [
                "Café da Manhã", "Lanche da Manhã", "Almoço", 
                "Lanche da Tarde", "Jantar", "Ceia"
            ]
            
            if meal_name not in ALLOWED_MEALS:
                 pass 

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                return Response({"error": "Usuário não encontrado."}, status=status.HTTP_404_NOT_FOUND)

            if date_str:
                target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            else:
                target_date = timezone.localtime(timezone.now()).date()
            
            diet_day, created = DietDayUser.objects.get_or_create(
                user=user, 
                date=target_date, 
                defaults={
                    'total_calories': 0, 'total_protein': 0, 
                    'total_carbs': 0, 'total_fat': 0
                }
            )

            meal, meal_created = Meal.objects.get_or_create(
                diet_day=diet_day,
                name=meal_name,
                defaults={'total_kcal': 0}
            )

            for item in foods_list:
                macros = item.get('macros', {})
                if not macros: macros = {}

                kcal = Decimal(str(macros.get('kcal', 0) or 0))
                prot = Decimal(str(macros.get('protein', 0) or 0))
                carb = Decimal(str(macros.get('carbs', 0) or 0))
                fat = Decimal(str(macros.get('fat', 0) or 0))
                
                amount = Decimal(str(item.get('amount', item.get('portion', {}).get('amount', 0)) or 0))
                
                unit = item.get('unit', item.get('portion', {}).get('unit', 'g'))
                name = item.get('name', item.get('name_br', 'Alimento'))

                MealItem.objects.create(
                    meal=meal,
                    name=name,
                    amount=amount,
                    unit=unit,
                    kcal=kcal,
                    protein=prot,
                    carbs=carb,
                    fat=fat
                )

            status_code = status.HTTP_201_CREATED if meal_created else status.HTTP_200_OK
            msg = "Refeição criada!" if meal_created else "Alimentos adicionados à refeição existente!"

            return Response({"message": msg, "meal_id": meal.id}, status=status_code)

        except Exception as e:
            print(f"❌ Erro Backend: {e}")
            import traceback
            traceback.print_exc()
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
class MealsListView(APIView):
    def get(self, request):
        user_id = request.query_params.get('user_id')
        date_str = request.query_params.get('date')

        if not user_id or not date_str:
            return Response({}, status=200)

        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            try:
                diet_day = DietDayUser.objects.get(user_id=user_id, date=target_date)
            except DietDayUser.DoesNotExist:
                return Response({}, status=200)
            meals = diet_day.meals.all().order_by('time', 'id') 
            
            grouped_data = {}

            for meal in meals:
                meal_title = meal.name 
                items = meal.items.all()
                food_names = [item.name for item in items]
                grouped_data[meal_title] = food_names
            return Response(grouped_data, status=200)

        except Exception as e:
            return Response({"error": str(e)}, status=400)

class MealDetailView(APIView):
    def get(self, request):
        user_id = request.query_params.get('user_id')
        date_str = request.query_params.get('date')
        meal_name = request.query_params.get('meal_name') 

        if not all([user_id, date_str, meal_name]):
            return Response({"error": "Faltam parâmetros"}, status=400)

        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            diet_day = DietDayUser.objects.get(user_id=user_id, date=target_date)
            meal = Meal.objects.get(diet_day=diet_day, name=meal_name)
            
            items_data = []
            for item in meal.items.all():
                items_data.append({
                    "id": item.id,
                    "name": item.name,
                    "amount": item.amount,
                    "unit": item.unit,
                    "kcal": item.kcal,
                    "protein": item.protein,
                    "carbs": item.carbs,
                    "fat": item.fat
                })

            response_data = {
                "id": meal.id,
                "name": meal.name,
                "total_kcal": meal.total_kcal,
                "total_protein": meal.total_protein,
                "total_carbs": meal.total_carbs,
                "total_fat": meal.total_fat,
                "items": items_data
            }
            
            return Response(response_data, status=200)

        except (DietDayUser.DoesNotExist, Meal.DoesNotExist):
            return Response({"error": "Refeição não encontrada"}, status=404)
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    def delete(self, request):
        user_id = request.query_params.get('user_id')
        date_str = request.query_params.get('date')
        meal_name = request.query_params.get('meal_name')

        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            diet_day = DietDayUser.objects.get(user_id=user_id, date=target_date)
            meal = Meal.objects.get(diet_day=diet_day, name=meal_name)
            
            meal.delete()
            
            diet_day.update_totals()
            
            return Response({"message": "Refeição excluída com sucesso"}, status=200)

        except Exception as e:
            return Response({"error": str(e)}, status=400)
        
class MealItemsDeleteView(APIView):
    def post(self, request):
        item_ids = request.data.get('item_ids', [])
        
        if not item_ids:
            return Response({"message": "Nenhum item para excluir."}, status=200)

        try:
            items_to_delete = MealItem.objects.filter(id__in=item_ids)
            
            if not items_to_delete.exists():
                return Response({"error": "Itens não encontrados"}, status=404)

            meal = items_to_delete.first().meal
            items_to_delete.delete()
            meal.update_totals()

            return Response({"message": "Itens excluídos e totais atualizados!"}, status=200)

        except Exception as e:
            return Response({"error": str(e)}, status=400)