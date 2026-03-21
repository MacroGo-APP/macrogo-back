from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from dataclasses import asdict

from .keys import GEMINI_KEY, FATSECRET_CLIENT_ID, FATSECRET_CLIENT_SECRET

from .utils_ai import FatSecretClient, SmartFoodParser, NutritionCalculator

class CalculateMacrosView(APIView):
    def post(self, request):
        user_text = request.data.get('text')

        if not user_text:
            return Response({"error": "Texto não fornecido"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            fs_client = FatSecretClient(FATSECRET_CLIENT_ID, FATSECRET_CLIENT_SECRET)
            parser = SmartFoodParser(GEMINI_KEY)
            calculator = NutritionCalculator(fs_client)

            print(f"Processando IA para: {user_text}")
            items_data = parser.parse(user_text)
            
            if not items_data:
                return Response({
                    "message": "Não entendi o alimento. Tente ser mais específico.",
                    "foods": [],
                    "total_kcal": 0
                }, status=status.HTTP_200_OK)

            results = []
            total_meal_kcal = 0

            for raw_item in items_data:
                food = calculator.process_item(raw_item)
                
                food_dict = {
                    "name": food.name_br,
                    "amount": food.amount,
                    "unit": food.unit,
                    "is_regional": food.is_regional,
                    "macros": asdict(food.macros) if food.macros else None
                }
                
                if food.macros:
                    total_meal_kcal += food.macros.kcal

                results.append(food_dict)

            return Response({
                "foods": results,
                "total_kcal": total_meal_kcal
            }, status=status.HTTP_200_OK)

        except Exception as e:
            print(f"ERRO CRÍTICO NA VIEW: {e}")
            import traceback
            traceback.print_exc()
            return Response(
                {"error": "Erro interno no servidor ao processar alimentos."}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )