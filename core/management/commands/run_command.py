from django.core.management.base import BaseCommand, CommandError
from django.core.management import call_command


class Command(BaseCommand):
    help = "Run specified management commands, or a default set if none are provided."

    DEFAULT_COMMANDS = [
        "update_site",
    ]

    def add_arguments(self, parser):
        parser.add_argument(
            "commands",
            nargs="*",
            help="List of management commands to run. If none provided, runs default set.",
        )

    def handle(self, *args, **kwargs):
        commands = kwargs.get("commands") or self.DEFAULT_COMMANDS

        for command in commands:
            try:
                self.stdout.write(self.style.WARNING(f"Executing command: {command}"))
                call_command(command)
                self.stdout.write(self.style.SUCCESS(f"✓ Successfully executed: {command}"))
            except CommandError as e:
                self.stderr.write(self.style.ERROR(f"CommandError executing {command}: {e}"))
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"Unexpected error executing {command}: {e}"))
