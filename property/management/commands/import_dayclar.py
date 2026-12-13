"""
property/management/commands/import_dayclar.py
Import Dayclar Global Ventures property flyers from Google Drive.

HQ confirmed via public listing (finelib.com) as of Dec 2026 — website
not confidently found, left blank; fill in if you have it.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Dayclar Global Ventures property flyers from Google Drive'

    DEVELOPER_NAME = 'Dayclar Global Ventures'
    DRIVE_FOLDER_ID = '1gVVoehMmS9QhtexlAJqxV3DBcNpvEr5r'
    WEBSITE = ''  # TODO: confirm — not found via public search
    HEADQUARTERS = 'Plot 16B, Adebisi Oyenola Street, Idado Estate, Lekki, Lagos'
    TAGLINE = ''
    DEFAULT_STATE_NAME = 'Lagos'
    DEFAULT_CITY_NAME = 'Lekki'
