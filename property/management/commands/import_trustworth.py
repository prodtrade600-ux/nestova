"""
property/management/commands/import_trustworth.py
Import Trustworth Homes property flyers from Google Drive.

A web search didn't turn up a confident, distinct match for this
developer (name is close to several unrelated "trusted/Trust..." real
estate brands) — the fields below are left blank on purpose. The
command will refuse to run (CommandError) until you fill in
DEVELOPER_NAME, DEFAULT_STATE_NAME and DEFAULT_CITY_NAME.

See _drive_base.py for full setup instructions (service account, OCR,
optional Google Custom Search key) and usage examples.
"""
from ._drive_base import DriveDeveloperImportCommand


class Command(DriveDeveloperImportCommand):
    help = 'Import Trustworth Homes property flyers from Google Drive'

    DEVELOPER_NAME = "TrustWorth Homes And Property"  # TODO: confirm full legal/trading name
    DRIVE_FOLDER_ID = '1cPch7XYggEBvzlQSNZ94A4mcU97ChI7q'
    WEBSITE = 'https://trustworthhomes.com/'           # TODO
    HEADQUARTERS = 'Lagos'      # TODO
    TAGLINE = 'Trustworthy Property Solutions'
    DEFAULT_STATE_NAME = 'Lagos'  # TODO: e.g. 'Lagos' / 'FCT' / 'Rivers'
    DEFAULT_CITY_NAME = 'Lagos'   # TODO
