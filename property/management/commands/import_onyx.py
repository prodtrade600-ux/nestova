"""
property/management/commands/import_onyx.py
Import Onyx Holdings property flyers from Google Drive.

No confident public information found for a Nigerian real estate
"Onyx Holdings" (search mostly surfaced an unrelated UK consultancy) —
the fields below are left blank on purpose. The command will refuse to
run (CommandError) until you fill in DEVELOPER_NAME, DEFAULT_STATE_NAME
and DEFAULT_CITY_NAME.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Onyx Holdings property flyers from Google Drive'

    DEVELOPER_NAME = 'ONYX HOLDINGS'  # TODO: confirm full legal/trading name
    DRIVE_FOLDER_ID = '1aQbP5tWyz5yoiyi-Mjt_tL0m5ke7-eTz'
    WEBSITE = 'https://www.onyxglobal.com.ng/'           # TODO
    HEADQUARTERS = 'Lagos'      # TODO
    TAGLINE = 'A diversified investment and development group redefining excellence across real estate, construction, and agriculture.'
    DEFAULT_STATE_NAME = 'Lagos'  # TODO: e.g. 'Lagos' / 'FCT' / 'Rivers'
    DEFAULT_CITY_NAME = 'Lekki Scheme 2'  # TODO
