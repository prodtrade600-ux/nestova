"""
property/management/commands/import_harmony.py
Import Harmony Gardens property flyers from Google Drive.

No confident public information found for this developer — the fields
below are left blank on purpose. The command will refuse to run
(CommandError) until you fill in DEVELOPER_NAME, DEFAULT_STATE_NAME and
DEFAULT_CITY_NAME.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Harmony Gardens property flyers from Google Drive'

    DEVELOPER_NAME = 'Harmony Gardens' # TODO: confirm full legal/trading name
    DRIVE_FOLDER_ID = '1OBQrpEB5BWAK9034iogpvE6ueUuE7KJG'
    WEBSITE = 'https://www.landbookbyharmony.com/'           # TODO
    HEADQUARTERS = 'Lagos'      # TODO
    TAGLINE = 'The Seven Citadels of Joy'
    DEFAULT_STATE_NAME = 'Lagos'  # TODO: e.g. 'Lagos' / 'FCT' / 'Rivers'
    DEFAULT_CITY_NAME = 'Lagos'   # TODO: e.g. 'Lagos' / 'Ikeja' / 'Surulere'
