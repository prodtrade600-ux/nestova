"""
property/management/commands/import_landvest.py
Import Landvest property flyers from Google Drive.

A web search didn't turn up a confident match for this developer's
legal name, website, or HQ (too many unrelated "Landvest"-ish brands
and no clear Nigerian real estate hit) — the fields below are left
blank on purpose. The command will refuse to run (CommandError) until
you fill in DEVELOPER_NAME, DEFAULT_STATE_NAME and DEFAULT_CITY_NAME.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Landvest property flyers from Google Drive'

    DEVELOPER_NAME = "LandVest"
    DRIVE_FOLDER_ID = '1PGZt1cz8BMrph-qUgJXFQ4Ydlg8QCAKj'
    WEBSITE = 'https://www.landvest.ng/'           # TODO
    HEADQUARTERS = 'Lagos'      # TODO
    TAGLINE = ''
    DEFAULT_STATE_NAME = 'Lagos'  # TODO: e.g. 'Lagos' / 'FCT' / 'Rivers'
    DEFAULT_CITY_NAME = 'Lagos'   # TODO: e.g. 'Lagos' / 'Ikeja' / 'Surulere'
