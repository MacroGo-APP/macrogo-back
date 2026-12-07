import json
import requests
from dataclasses import dataclass
from typing import Optional, List, Dict
from google import genai
from .keys import GEMINI_KEY, USDA_API_KEY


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


class USDAClient:
    """Cliente do USDA FoodData Central (gratuito, sem restrição de IP)."""
    BASE_URL = "https://api.nal.usda.gov/fdc/v1"

    def __init__(self, api_key):
        self.api_key = api_key

    def search_food(self, query: str) -> Optional[int]:
        """Busca o alimento e retorna o fdcId do primeiro resultado."""
        params = {"api_key": self.api_key}
        body = {
            "query": query,
            "pageSize": 1,
            "dataType": ["Foundation", "SR Legacy"],
        }
        try:
            r = requests.post(f"{self.BASE_URL}/foods/search", params=params, json=body, timeout=8)
            r.raise_for_status()
            foods = r.json().get("foods", [])
            return foods[0]["fdcId"] if foods else None
        except Exception as e:
            print(f"❌ Erro na busca USDA: {e}")
            return None

    def get_food_details(self, fdc_id: int) -> Optional[Dict]:
        """Busca nutrientes (por 100g) e porções caseiras."""
        try:
            r = requests.get(f"{self.BASE_URL}/food/{fdc_id}", params={"api_key": self.api_key}, timeout=8)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            print(f"❌ Erro nos detalhes USDA: {e}")
            return None


class SmartFoodParser:
    PROMPT = """
    Você é um parser nutricional técnico.
    
    TAREFA:
    Analise o texto, corrija o português, traduza para inglês e padronize unidades.
    
    REGRAS DE UNIDADES (IMPORTANTE):
    1. Se for unidade de peso, OBRIGATORIAMENTE use "unit_en": "g".
    2. Se for unidade de volume (ml, litros, copo americano cheio), OBRIGATORIAMENTE use "unit_en": "ml".
    3. Se for unidade caseira (não métrica), converta para o padrão inglês (USDA):
       - "fatia" -> "slice"
       - "xícara" -> "cup"
       - "porção" -> "serving"
       - "Copo" -> "100ml" x2 = 200ml.
       - "colher de sopa ou só colher" -> "tablespoon"
       - "colher de chá" -> "teaspoon"
       - "lata" -> "can"
       - "unidade" -> "medium" (padrão) ou "large", "small", etc se especificado.
    
    4. Se for comida regional (cuscuz, tapioca), "is_regional": true e ignore unidades em inglês.

    NOME EM INGLÊS ("name_en"):
    - Use o nome genérico simples, como no banco USDA. Ex: "rice, white, cooked", "chicken breast, cooked", "banana", "egg, whole, cooked".

    ESTIMATIVA DE PESO ("grams_estimate"):
    - SEMPRE preencha "grams_estimate" com o peso total em gramas da porção (para ml, assuma ~1 g/ml; para unidades caseiras, estime o peso real).
    - SEMPRE preencha "fallback_macros_per_100g" (também para alimentos não regionais).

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
          "grams_estimate": 150,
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
    def __init__(self, client: USDAClient):
        self.client = client

    def process_item(self, item_data: dict) -> FoodItem:
        food = FoodItem(
            name_br=item_data["name_br"],
            name_en=item_data["name_en"],
            amount=item_data["portion"]["amount"],
            unit=item_data["portion"]["unit_en"],
            is_regional=item_data["is_regional"]
        )

        if food.is_regional:
            food.macros = self._calculate_fallback(item_data)
        else:
            food.macros = self._calculate_usda(food)
            if not food.macros and item_data.get("fallback_macros_per_100g"):
                food.macros = self._calculate_fallback(item_data)

        return food

    def _calculate_fallback(self, data) -> MacroNutrients:
        """Usa a estimativa do Gemini (por 100g) quando o USDA não resolve."""
        fallback = data.get("fallback_macros_per_100g")
        if not fallback:
            return MacroNutrients(0, 0, 0, 0)

        grams = data.get("grams_estimate") or data["portion"]["amount"]
        factor = float(grams) / 100.0
        return MacroNutrients(
            kcal=fallback["kcal"] * factor,
            protein=fallback["prot"] * factor,
            carbs=fallback["carb"] * factor,
            fat=fallback["fat"] * factor
        )

    @staticmethod
    def _nutrient(details: dict, numbers: List[str]) -> float:
        """Lê um nutriente (por 100g) pelo número USDA; tenta números alternativos."""
        for number in numbers:
            for fn in details.get("foodNutrients", []):
                nut = fn.get("nutrient") or {}
                if str(nut.get("number")) == number and fn.get("amount") is not None:
                    return float(fn["amount"])
        return 0.0

    @staticmethod
    def _grams_per_unit(details: dict, target_unit: str) -> Optional[float]:
        """Gramas de 1 unidade caseira (slice, cup, medium...), a partir de foodPortions."""
        portions = details.get("foodPortions", []) or []
        fallback = None
        for p in portions:
            weight = p.get("gramWeight")
            if not weight:
                continue
            amount = float(p.get("amount") or 1) or 1.0
            per_unit = float(weight) / amount
            text = " ".join([
                str(p.get("portionDescription", "")),
                str(p.get("modifier", "")),
                str((p.get("measureUnit") or {}).get("name", "")),
            ]).lower()
            if fallback is None:
                fallback = per_unit
            if target_unit in text:
                return per_unit
        # Só aceita a primeira porção como "unidade" para tamanhos genéricos
        if target_unit in ("medium", "large", "small", "unit", "serving"):
            return fallback
        return None

    def _calculate_usda(self, food: FoodItem) -> Optional[MacroNutrients]:
        fdc_id = self.client.search_food(food.name_en)
        if not fdc_id:
            print(f"❌ Alimento não encontrado na API: {food.name_en}")
            return None

        details = self.client.get_food_details(fdc_id)
        if not details:
            return None

        target_unit = food.unit.lower()

        if target_unit in ("g", "ml"):
            grams = food.amount  # ml ~ g (aproximação)
        else:
            per_unit = self._grams_per_unit(details, target_unit)
            if per_unit is None:
                return None  # sem porção conhecida: cai no fallback do Gemini
            grams = food.amount * per_unit

        factor = grams / 100.0
        kcal = self._nutrient(details, ["208", "957", "958"])
        protein = self._nutrient(details, ["203"])
        fat = self._nutrient(details, ["204"])
        carbs = self._nutrient(details, ["205"])

        if kcal == 0 and protein == 0 and fat == 0 and carbs == 0:
            return None

        print(f"   ℹ️  USDA '{details.get('description')}' | {grams:.0f} g")
        return MacroNutrients(kcal=kcal*factor, protein=protein*factor, carbs=carbs*factor, fat=fat*factor)
