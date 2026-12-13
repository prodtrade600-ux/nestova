"""
property/management/commands/import_keysight.py
Import Keysight Properties property flyers from Google Drive.

Website/HQ confirmed via public listings (keysight.ng, zoominfo) as of
Dec 2026 — spot-check if it's been a while since this file was written.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Keysight Properties property flyers from Google Drive'

    DEVELOPER_NAME = 'Keysight Property Development Limited'
    DRIVE_FOLDER_ID = '1PZqXimFWYMiYOK2V19VzgCHuZwmpbpbj'
    WEBSITE = 'https://www.keysight.ng'
    HEADQUARTERS = 'Lagos, Nigeria'
    TAGLINE = ''
    DEFAULT_STATE_NAME = 'Lagos'
    DEFAULT_CITY_NAME = 'Lagos'
