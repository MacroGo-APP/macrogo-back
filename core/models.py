from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.db.models import Sum
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from decimal import Decimal

class UserManager(BaseUserManager):
    def create_user(self, email, name, birth_date, password=None, **extra_fields):
        if not email:
            raise ValueError('O email é obrigatório')
        email = self.normalize_email(email)
        user = self.model(email=email, name=name, birth_date=birth_date, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

class User(AbstractBaseUser):
    SEX_CHOICES = [('Masculino', 'Masculino'), ('Feminino', 'Feminino')]

    name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254, unique=True)
    date_joined = models.DateTimeField(auto_now_add=True) 
    birth_date = models.DateField() 
    sex = models.CharField(max_length=10, choices=SEX_CHOICES)
    height = models.IntegerField(help_text="Altura em cm")
    weight = models.DecimalField(max_digits=5, decimal_places=2, help_text="Peso em kg")
    
    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    class Meta:
        db_table = 'user'


class Macros(models.Model):
    class Objective(models.TextChoices):
        PERDER_PESO = 'Perder Peso', _('Perder Peso')
        MANTER_PESO = 'Manter Peso', _('Manter Peso')
        GANHAR_PESO = 'Ganhar Peso', _('Ganhar Peso')

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    protein = models.DecimalField(max_digits=10, decimal_places=2)
    fat = models.DecimalField(max_digits=10, decimal_places=2)
    deficit = models.IntegerField(null=True, blank=True)
    superavit = models.IntegerField(null=True, blank=True)
    objective = models.CharField(
        max_length=30,
        choices=Objective.choices,
        default=Objective.MANTER_PESO
    )

    class Meta:
        db_table = 'macros'

class DietUser(models.Model):
    TYPE_CHOICES = [
        ('Basal', 'Basal'),
        ('Adicional Musculação', 'Adicional Musculação'),
        ('Adicional Cardio', 'Adicional Cardio'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='diet_goals')
    type = models.CharField(max_length=30, choices=TYPE_CHOICES)
    calories = models.DecimalField(max_digits=10, decimal_places=2)
    carbo = models.DecimalField(max_digits=10, decimal_places=2)
    protein = models.DecimalField(max_digits=10, decimal_places=2)
    fat = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'diet_user'


class DietDayUser(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='diet_days')
    date = models.DateField(default=timezone.now)
    
    total_calories = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_protein = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_carbs = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_fat = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    workout_active = models.BooleanField(default=False) 
    cardio_active = models.BooleanField(default=False)

    # "Foto" das metas deste dia. Dias passados ficam congelados e não mudam
    # quando o usuário altera as metas (só vale de hoje em diante).
    goals = models.JSONField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'date')
        db_table = 'diet_day_user'

    def __str__(self):
        return f"Dia {self.date} - {self.user.name}"
    
    def update_totals(self):
        data = self.meals.aggregate(
            sum_kcal=Sum('total_kcal'),
            sum_prot=Sum('total_protein'),
            sum_carb=Sum('total_carbs'),
            sum_fat=Sum('total_fat')
        )
        self.total_calories = data['sum_kcal'] or 0
        self.total_protein = data['sum_prot'] or 0
        self.total_carbs = data['sum_carb'] or 0
        self.total_fat = data['sum_fat'] or 0
        self.save()

class Meal(models.Model):
    diet_day = models.ForeignKey(DietDayUser, on_delete=models.CASCADE, related_name='meals')
    name = models.CharField(max_length=50)
    time = models.TimeField(auto_now_add=True)
    
    total_kcal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_protein = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_carbs = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_fat = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = 'meal'

    def __str__(self):
        return f"{self.name} ({self.total_kcal} kcal)"

    def update_totals(self):
        data = self.items.aggregate(
            sum_kcal=Sum('kcal'),
            sum_prot=Sum('protein'),
            sum_carb=Sum('carbs'),
            sum_fat=Sum('fat')
        )
        self.total_kcal = data['sum_kcal'] or 0
        self.total_protein = data['sum_prot'] or 0
        self.total_carbs = data['sum_carb'] or 0
        self.total_fat = data['sum_fat'] or 0
        self.save()
        self.diet_day.update_totals()

class MealItem(models.Model):
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    unit = models.CharField(max_length=50)
    
    kcal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    protein = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    carbs = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fat = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = 'meal_item'

    def __str__(self):
        return self.name

class HydraUser(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)
    is_active = models.BooleanField(default=False)
    goal = models.IntegerField(null=True)
    person_cup = models.IntegerField(null=True)

    class Meta:
        db_table = 'hydra_user'

class HydraDayUser(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    date = models.DateField()
    ml = models.IntegerField(default=0) 
    goal = models.IntegerField(null=True, blank=True)  # meta de água congelada do dia

    class Meta:
        unique_together = ('user', 'date')
        db_table = 'hydra_day_user'
    
    def __str__(self):
        return f"{self.user.name} - {self.date}: {self.ml}ml"

class Muscle(models.Model):
    INTENSITY_CHOICES = [('Baixa', 'Baixa'), ('Média', 'Média'), ('Alta', 'Alta'), ('Falha', 'Falha')]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='muscle_setting')
    duration = models.IntegerField()
    intensity = models.CharField(max_length=10, choices=INTENSITY_CHOICES)

    class Meta:
        db_table = 'muscle'

class Cardio(models.Model):
    INTENSITY_CHOICES = [('Baixa', 'Baixa'), ('Média', 'Média'), ('Alta', 'Alta')]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cardio_setting')
    duration = models.IntegerField()
    intensity = models.CharField(max_length=10, choices=INTENSITY_CHOICES)

    class Meta:
        db_table = 'cardio'

class Training(models.Model):
    ACT_CHOICES = [
        ('Sedentário', 'Sedentário'), ('Levemente Ativo', 'Levemente Ativo'),
        ('Moderadamente Ativo', 'Moderadamente Ativo'), ('Muito Ativo', 'Muito Ativo'),
        ('Extremamente Ativo', 'Extremamente Ativo'),
    ]
    OBJ_CHOICES = [
        ('Emagrecimento', 'Emagrecimento'), ('Hipertrofia', 'Hipertrofia'),
        ('Manutenção', 'Manutenção'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    phisy_act = models.CharField(max_length=20, choices=ACT_CHOICES)
    objective = models.CharField(max_length=15, choices=OBJ_CHOICES)

    class Meta:
        db_table = 'training'

class Day(models.Model):
    name = models.CharField(max_length=45, null=True)

    class Meta:
        db_table = 'day'

class TrainingDays(models.Model):
    cardio = models.ForeignKey(Cardio, on_delete=models.SET_NULL, null=True)
    muscle = models.ForeignKey(Muscle, on_delete=models.SET_NULL, null=True)
    day = models.ForeignKey(Day, on_delete=models.CASCADE)

    class Meta:
        db_table = 'training_days'


@receiver(post_save, sender=MealItem)
@receiver(post_delete, sender=MealItem)
def update_meal_totals(sender, instance, **kwargs):
    instance.meal.update_totals()