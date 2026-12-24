from django.core.management.base import BaseCommand

from bd_models.models import Ball


class Command(BaseCommand):
    help = "Set the credits field of every brainrot to the given text."

    def add_arguments(self, parser):
        parser.add_argument("credits", help="Text to put in the credits of every brainrot (max 64 characters)")

    def handle(self, *args, credits: str, **options):
        credits = credits[:64]
        updated = Ball.objects.update(credits=credits)
        self.stdout.write(f"Credits set to '{credits}' on {updated} brainrot(s).")
