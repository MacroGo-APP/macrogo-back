from django.core.management.base import BaseCommand
from core.models import Day

class Command(BaseCommand):
    help = 'Popula a tabela Day com os dias da semana'

    def handle(self, *args, **kwargs):
        dias = [
            'Segunda-feira', 'Terça-feira', 'Quarta-feira',
            'Quinta-feira', 'Sexta-feira', 'Sábado', 'Domingo'
        ]
        
        self.stdout.write("Iniciando verificação dos dias...")

        for nome_dia in dias:
            obj, created = Day.objects.get_or_create(name=nome_dia)
            
            if created:
                self.stdout.write(self.style.SUCCESS(f'Dia "{nome_dia}" criado.'))
            else:
                self.stdout.write(f'Dia "{nome_dia}" já existe.')