"""
property/management/commands/import_zylus.py
Import Zylus Homes property flyers from Google Drive.

HQ/website confirmed via public listings (finelib.com) as of Dec 2026 —
spot-check if it's been a while since this file was written.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Zylus Homes property flyers from Google Drive'

    DEVELOPER_NAME = 'Zylus Homes and Property Limited'
    DRIVE_FOLDER_ID = '13IXEn_zBi5p21J_bYtQuqPg1TYW6uOcQ'
    WEBSITE = 'https://zylushomes.com'
    HEADQUARTERS = '31 Theophilus Oji Street, Lekki Phase 1, Lagos'
    TAGLINE = 'Project 2000 Homes in 5 Years'
    DEFAULT_STATE_NAME = 'Lagos'
    DEFAULT_CITY_NAME = 'Lekki'
