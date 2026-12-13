"""
property/management/commands/import_veritasi.py
Import Veritasi Homes and Properties property flyers from Google Drive.

Website/HQ confirmed via company press material (newsfilecorp.com,
village.ai) as of Dec 2026 — spot-check if it's been a while since this
file was written.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Veritasi Homes property flyers from Google Drive'

    DEVELOPER_NAME = 'Veritasi Homes and Properties Plc'
    DRIVE_FOLDER_ID = '10_FSqIjPzPBiNugxa5z_vfOYXSC7bUZd'
    WEBSITE = 'https://veritasihomes.com'
    HEADQUARTERS = 'Ikoyi, Lagos'
    TAGLINE = ''
    DEFAULT_STATE_NAME = 'Lagos'
    DEFAULT_CITY_NAME = 'Ikoyi'
