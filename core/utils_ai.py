import json
import requests
from dataclasses import dataclass
from typing import Optional, List, Dict
from google import genai
from .keys import GEMINI_KEY, FATSECRET_CLIENT_ID, FATSECRET_CLIENT_SECRET


@dataclass
class MacroNutrients:
    kcal: float
    protein: float
    carbs: float
    fat: float

@dataclass
class FoodItem:
    name_br: str
    name_en: str
    amount: float
    unit: str
    is_regional: bool
    macros: Optional[MacroNutrients] = None


class FatSecretClient:
    BASE_URL = "https://platform.fatsecret.com/rest/server.api"
    TOKEN_URL = "https://oauth.fatsecret.com/connect/token"

    def __init__(self, client_id, client_secret):
        self.client_id = client_id
        self.client_secret = client_secret
        self.token = self._authenticate()

    def _authenticate(self) -> str:
        """Obtém o token OAuth 2.0"""
        data = {"grant_type": "client_credentials", "scope": "basic"}
        try:
            resp = requests.post(
                self.TOKEN_URL, 
                data=data, 
                auth=(self.client_id, self.client_secret),
                timeout=10
            )
            resp.raise_for_status()
            return resp.json()["access_token"]
        except requests.RequestException as e:
            print(f"❌ Erro na autenticação FatSecret: {e}")
            raise

    def search_food(self, query: str) -> Optional[str]:
        """Busca o alimento e retorna o ID do primeiro resultado."""
        params = {
            "method": "foods.search",
            "search_expression": query,
            "format": "json"
        }
        headers = {"Authorization": f"Bearer {self.token}"}
        
        try:
            r = requests.get(self.BASE_URL, params=params, headers=headers, timeout=5)
            data = r.json()
            foods = data.get("foods", {}).get("food", [])
            if not foods:
                return None
            return foods[0]["food_id"] if isinstance(foods, list) else foods["food_id"]
        except Exception:
            return None

    def get_food_details(self, food_id: str) -> Optional[Dict]:
        """Busca os detalhes nutricionais pelo ID."""
        params = {
            "method": "food.get.v3",
            "food_id": food_id,
            "format": "json"
        }
        headers = {"Authorization": f"Bearer {self.token}"}
        
        try:
            r = requests.get(self.BASE_URL, params=params, headers=headers, timeout=5)
            data = r.json()
            return data.get("food")
        except Exception:
            return None


class SmartFoodParser:
    PROMPT = """
    Você é um parser nutricional técnico.
    
    TAREFA:
    Analise o texto, corrija o português, traduza para inglês e padronize unidades.
    
    REGRAS DE UNIDADES (IMPORTANTE):
    1. Se for unidade de peso, OBRIGATORIAMENTE use "unit_en": "g".
    2. Se for unidade de volume (ml, litros, copo americano cheio), OBRIGATORIAMENTE use "unit_en": "ml".
    3. Se for unidade caseira (não métrica), converta para o padrão inglês (FatSecret/USDA):
       - "fatia" -> "slice"
       - "xícara" -> "cup"
       - "porção" -> "serving"
       - "Copo" -> "100ml" x2 = 200ml.
       - "colher de sopa ou só colher" -> "tablespoon"
       - "colher de chá" -> "teaspoon"
       - "lata" -> "can"
       - "unidade" -> "medium" (padrão) ou "large", "small", etc se especificado.
    
    4. Se for comida regional (cuscuz, tapioca), "is_regional": true e ignore unidades em inglês.

    CRITÉRIO PARA "is_regional":
    - Se o alimento for típico brasileiro ou receita caseira, "is_regional": true.
    
    REGRA CRUCIAL (FALLBACK):
    - Se "is_regional": true, PREENCHA "fallback_macros_per_100g" com a estimativa para 100g.
    - NÃO USE ZEROS. Use valores médios nutricionais reais.

    Saída estrita JSON (Exemplo):
    {
      "items": [
        {
          "name_br": "Cuscuz de milho",
          "name_en": "Corn couscous",
          "is_regional": true,
          "portion": { 
             "amount": 150, 
             "unit_br": "g", 
             "unit_en": "g" 
          },
          "fallback_macros_per_100g": { "kcal": 112, "prot": 3.8, "carb": 23, "fat": 0.5 }
        }
      ]
    }
    """

    def __init__(self, api_key):
        self.client = genai.Client(api_key=api_key)

    def parse(self, user_text: str) -> List[dict]:
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash", 
                contents=f"{self.PROMPT}\nINPUT: {user_text}"
            )
            
            clean_json = response.text.replace("```json", "").replace("```", "")
            data = json.loads(clean_json)
            return data.get("items", [])
        except Exception as e:
            print(f"❌ Erro no Gemini: {e}")
            return []


class NutritionCalculator:
    def __init__(self, fs_client: FatSecretClient):
        self.fs = fs_client

    def process_item(self, item_data: dict) -> FoodItem:
        food = FoodItem(
            name_br=item_data["name_br"],
            name_en=item_data["name_en"],
            amount=item_data["portion"]["amount"],
            unit=item_data["portion"]["unit_en"],
            is_regional=item_data["is_regional"]
        )

        if food.is_regional:
            food.macros = self._calculate_regional(item_data)
        else:
            food.macros = self._calculate_fatsecret(food)
            if not food.macros and item_data.get("fallback_macros_per_100g"):
                 food.macros = self._calculate_regional(item_data)

        return food

    def _calculate_regional(self, data) -> MacroNutrients:
        fallback = data["fallback_macros_per_100g"]
        if not fallback: return MacroNutrients(0,0,0,0)
        
        factor = data["portion"]["amount"] / 100.0
        return MacroNutrients(
            kcal=fallback["kcal"] * factor,
            protein=fallback["prot"] * factor,
            carbs=fallback["carb"] * factor,
            fat=fallback["fat"] * factor
        )

    def _calculate_fatsecret(self, food: FoodItem) -> Optional[MacroNutrients]:
        fid = self.fs.search_food(food.name_en)
        if not fid: 
            print(f"❌ Alimento não encontrado na API: {food.name_en}")
            return None

        details = self.fs.get_food_details(fid)
        if not details: return None

        servings_data = details.get("servings", {}).get("serving", [])
        if isinstance(servings_data, dict): servings_data = [servings_data]

        selected_serving = None
        target_unit = food.unit.lower()

        if target_unit == "ml":
            for s in servings_data:
                desc = s.get("serving_description", "").lower()
                if "100 ml" in desc or "100ml" in desc: 
                    selected_serving = s; break
            if not selected_serving:
                for s in servings_data:
                    if s.get("metric_serving_unit") == "ml": selected_serving = s; break
            if not selected_serving:
                for s in servings_data:
                    if s.get("metric_serving_amount") == "100.000": selected_serving = s; break
        
        elif target_unit == "g":
            for s in servings_data:
                if s.get("metric_serving_amount") == "100.000" and s.get("metric_serving_unit") == "g":
                    selected_serving = s; break
        
        else:
            for s in servings_data:
                full_desc = (s.get("serving_description", "") + " " + s.get("measurement_description", "")).lower()
                if target_unit in full_desc: selected_serving = s; break
            if not selected_serving and target_unit in ["medium", "large", "unit"]:
                for s in servings_data:
                    if s.get("serving_description", "").startswith("1 "): selected_serving = s; break

        if not selected_serving: selected_serving = servings_data[0]
        
        print(f"   ℹ️  [Busca: {target_unit}]")
        print(f"   ℹ️  API Descrição: '{selected_serving['serving_description']}'")

        try:
            fs_kcal = float(selected_serving.get("calories", 0))
            fs_prot = float(selected_serving.get("protein", 0))
            fs_carb = float(selected_serving.get("carbohydrate", 0))
            fs_fat  = float(selected_serving.get("fat", 0))
            
            factor = 1.0

            if target_unit == "ml":
                ref = 100.0
                if selected_serving.get("metric_serving_unit") == "ml":
                    ref = float(selected_serving.get("metric_serving_amount", 100))
                factor = food.amount / ref
            elif target_unit == "g":
                ref = float(selected_serving.get("metric_serving_amount", 100))
                factor = food.amount / ref
            else:
                factor = food.amount

            return MacroNutrients(kcal=fs_kcal*factor, protein=fs_prot*factor, carbs=fs_carb*factor, fat=fs_fat*factor)
        except Exception as e:
            print(f"Erro matemático: {e}")
            return None