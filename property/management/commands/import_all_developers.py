"""
property/management/commands/import_all_developers.py
Runs every import_<developer> command in sequence — handy for a single
cron entry instead of nine, or for a first full pass across all nine
Drive folders.

Any developer whose TODO fields haven't been filled in yet (see
import_landvest.py, import_trustworth.py, import_nedcomoaks.py,
import_onyx.py, import_harmony.py) will raise CommandError and get
logged as a failure here — it won't stop the rest of the run.
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand

DEVELOPER_COMMANDS = [
    'import_zylus',
    'import_dayclar',
    'import_keysight',
    'import_landvest',
    'import_trustworth',
    'import_nedcomoaks',
    'import_veritasi',
    'import_onyx',
    'import_harmony',
]


class Command(BaseCommand):
    help = 'Run every developer Drive-flyer import command in sequence'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--skip-search', action='store_true')
        parser.add_argument('--update-existing', action='store_true')
        parser.add_argument(
            '--limit', type=int, default=None,
            help='Max flyers to import PER developer',
        )

    def handle(self, *args, **options):
        passthrough = {
            k: v for k, v in options.items()
            if k in ('dry_run', 'skip_search', 'update_existing', 'limit') and v
        }

        succeeded, failed = [], []
        for name in DEVELOPER_COMMANDS:
            self.stdout.write(self.style.MIGRATE_HEADING(f'\n=== {name} ==='))
            try:
                call_command(name, **passthrough)
                succeeded.append(name)
            except Exception as exc:
                failed.append(name)
                self.stdout.write(self.style.ERROR(f'{name} failed: {exc}'))

        self.stdout.write('\n' + '═' * 60)
        self.stdout.write(self.style.SUCCESS(f'Completed: {", ".join(succeeded) or "none"}'))
        if failed:
            self.stdout.write(self.style.ERROR(f'Failed: {", ".join(failed)}'))
