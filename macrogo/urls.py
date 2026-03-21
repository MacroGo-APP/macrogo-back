from django.urls import path
from core.views_authuser import LoginView, RegisterUserView, UserUpdateView
from core.views_water import HydraSetupView, HydraStatusView, HydraIntakeView 
from core.views import HomeDataView, ToggleDayStatusView, WorkoutInfoView, MacroUpdateView
from core.views_ai import CalculateMacrosView 
from core.views_meals import AddMealView, MealsListView, MealDetailView, MealItemsDeleteView

urlpatterns = [
    path('api/register/', RegisterUserView.as_view(), name='register'),
    path('api/login/', LoginView.as_view(), name='login'),
    path('api/user/<int:user_id>/', UserUpdateView.as_view(), name='user_detail'),
    path('api/user/<int:user_id>/update/', UserUpdateView.as_view(), name='user_update'),
    path('api/hydra/setup/<int:user_id>/', HydraSetupView.as_view(), name='hydra_setup'),
    path('api/hydra/status/<int:user_id>/', HydraStatusView.as_view()),
    path('api/hydra/intake/', HydraIntakeView.as_view(), name='hydra_intake'),
    path('api/calculate_macros/', CalculateMacrosView.as_view(), name='calculate_macros'),
    path('api/meals/add/', AddMealView.as_view(), name='add_meal'),
    path('api/workout/info/<int:user_id>/', WorkoutInfoView.as_view(), name='workout_info'),
    path('api/macros/update/<int:user_id>/', MacroUpdateView.as_view(), name='macro_update'),
    path('api/home-data/', HomeDataView.as_view(), name='home-data'),
    path('api/day/toggle/', ToggleDayStatusView.as_view(), name='toggle_day_status'),
    path('api/meals/list/', MealsListView.as_view(), name='meals_list'),
    path('api/meal/detail/', MealDetailView.as_view(), name='meal-detail'),
    path('api/meal/items/delete/', MealItemsDeleteView.as_view(), name='meal-items-delete'),
]