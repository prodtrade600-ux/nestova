"""
property/management/commands/_drive_base.py
=============================================
Shared base class for importing developer property flyers out of a
Google Drive folder into the Nestova Property model.

Prefixed with an underscore on purpose: Django's management-command
loader (django.core.management.find_commands) skips any file in
commands/ that starts with "_", so this is never runnable as its own
command — it's a library that import_<developer>.py files subclass.

────────────────────────────────────────────────────────────────────
WHY THIS LOOKS DIFFERENT FROM import_pineleaf.py
────────────────────────────────────────────────────────────────────
Pineleaf had a clean Apify-scraped JSON feed. These nine developers
only have a Google Drive folder full of WhatsApp-exported promo flyer
images — one flyer per unit/estate, e.g.:

    "ZYLUS OLUMO PRIDE … 550SQM … N5,580M … 3 MONTHS OUTRIGHT"

There's no structured feed, so this command:

    1. Walks the developer's Drive folder tree (recursively, in case
       flyers are organised into per-estate subfolders) and collects
       every image.
    2. Downloads each image and OCRs it (pytesseract) to recover the
       text baked into the flyer — estate name, size, price, bedroom
       count, promo terms.
    3. Regex-parses that OCR text into property fields.
    4. Optionally runs a Google Custom Search for
       "<developer> <estate name> Nigeria" to recover what the flyer
       doesn't show — mainly the city/area — and keeps the top result
       as backup description text.
    5. Creates/updates a Property (+ featured image) exactly the way
       import_pineleaf.py does, under the same Developer record.

────────────────────────────────────────────────────────────────────
REQUIRED SETUP
────────────────────────────────────────────────────────────────────
1. Python deps:
       pip install google-auth pytesseract Pillow requests

   (Older versions of this file also asked for google-api-python-client
   and google-auth-httplib2 — those went through httplib2 under the hood,
   which has a history of flaky/failing TLS handshakes on Windows,
   particularly behind antivirus "HTTPS scanning." This version talks to
   the Drive REST API directly over `requests` instead, so neither of
   those packages — nor httplib2 itself — is needed anymore. Safe to
   `pip uninstall google-api-python-client google-auth-httplib2 httplib2`
   if you already installed them and want to tidy up, though leaving
   them installed and unused won't hurt anything.)

2. System dep — pytesseract is just a wrapper, the OCR engine itself
   is a separate binary:
       Ubuntu/Debian:  sudo apt-get install tesseract-ocr
       macOS:          brew install tesseract

3. Google Drive access via a SERVICE ACCOUNT (no human OAuth dance —
   this needs to run unattended from a management command / cron):
       a. In Google Cloud Console: create/reuse a project, enable the
          "Google Drive API".
       b. Create a Service Account → generate a JSON key → download it.
       c. Share the Drive folder(s) with the service account's email
          (looks like xxx@yyy.iam.gserviceaccount.com) — Viewer access
          is enough. Do this for the parent folder and it cascades to
          every developer subfolder.
       d. Point the command at the key — two ways, pick based on where
          you're running this:

          LOCAL MACHINE (the key file actually sits on this disk):
              export GOOGLE_DRIVE_SERVICE_ACCOUNT_FILE=/path/to/key.json
          or  python manage.py import_zylus --service-account-file /path/to/key.json

          RAILWAY / RENDER / any host with an ephemeral filesystem (the
          key file does NOT live on that machine, and anything you put
          there by hand vanishes on the next redeploy anyway):
          paste the ENTIRE contents of the downloaded .json key file —
          the whole thing, braces included — as the value of an
          environment variable named GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON
          in that platform's dashboard (Railway: your service → Variables
          tab → New Variable). The code below checks this first, before
          falling back to the file-path method above.

4. OPTIONAL — Google Custom Search, for the "make a google search"
   enrichment step (fills in city/area and a short description from
   the web when the flyer alone doesn't say):
       a. Create a Programmable Search Engine at
          https://programmablesearchengine.google.com/ — set it to
          search the entire web.
       b. In Google Cloud Console, enable the "Custom Search API" and
          create an API key.
       c. export GOOGLE_SEARCH_API_KEY=xxxx
          export GOOGLE_SEARCH_CX=xxxx        (your search engine ID)
       Free tier is 100 queries/day — with 9 developers that can add
       up fast, so this step can be skipped per-run with --skip-search,
       and is skipped automatically if the two env vars aren't set.

5. OPTIONAL — an LLM API key, so each imported property gets an
   original, SEO-written description instead of the one-line fallback
   ("<title> — imported from developer flyer."). It uses the Google
   Custom Search results above (if available) as background context,
   but writes original wording — it does NOT copy search snippets into
   the description, which would hurt SEO via duplicate content rather
   than help it. Checked in this order, first one found wins:

       a. GROQ_API_KEY — free, no card required.
              Get one at https://console.groq.com/keys
              export GROQ_API_KEY=gsk_xxxx
              export GROQ_MODEL=openai/gpt-oss-120b   (optional, default — Groq's
                  hosted model catalog rotates; if this 404s later, check
                  https://api.groq.com/openai/v1/models for a current name)

       b. GEMINI_API_KEY — also free tier.
              Get one at https://aistudio.google.com/apikey
              export GEMINI_API_KEY=xxxx
              export GEMINI_MODEL=gemini-3.5-flash         (optional, default)

       c. ANTHROPIC_API_KEY — paid, small cost per call, higher quality.
              Get one at https://console.anthropic.com
              export ANTHROPIC_API_KEY=sk-ant-xxxx
              export ANTHROPIC_MODEL=claude-sonnet-5        (optional, default)

       Set none of these and this step is skipped automatically — same
       effect as passing --skip-description, which also works even if
       a key IS set, for a faster/cheaper run.

────────────────────────────────────────────────────────────────────
USAGE (run from a concrete subclass, e.g. import_zylus.py)
────────────────────────────────────────────────────────────────────
    python manage.py import_zylus --dry-run            # preview, no DB writes
    python manage.py import_zylus                        # real import
    python manage.py import_zylus --limit 20 --skip-search --skip-description
    python manage.py import_zylus --update-existing      # re-OCR + refresh price/desc

────────────────────────────────────────────────────────────────────
A NOTE ON ACCURACY — PLEASE READ
────────────────────────────────────────────────────────────────────
OCR on stylised marketing flyers is NOT perfectly reliable — fonts,
busy backgrounds and compression artefacts all trip it up. Two
safeguards are built in:

    • The full raw OCR text is always kept in
      additional_features['ocr_raw_text'], so nothing is permanently
      lost — if a price or name comes out wrong you can fix it by
      hand in Django admin without re-scanning the flyer.
    • Any parsed price over ₦1 billion is flagged with a warning in
      --dry-run output, since that's almost certainly a misread.

ALWAYS run --dry-run first and skim the output before importing for
real. Treat the parsed fields as a first draft, not ground truth.
"""

import base64
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Optional

import requests
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from property.models import (
    City,
    Developer,
    Property,
    PropertyStatus,
    PropertyType,
    State,
)

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

# Nigerian state name → 2-letter code (State.code must be unique).
NIGERIA_STATE_CODES = {
    'Abia': 'AB', 'Adamawa': 'AD', 'Akwa Ibom': 'AK', 'Anambra': 'AN',
    'Bauchi': 'BA', 'Bayelsa': 'BY', 'Benue': 'BE', 'Borno': 'BO',
    'Cross River': 'CR', 'Delta': 'DE', 'Ebonyi': 'EB', 'Edo': 'ED',
    'Ekiti': 'EK', 'Enugu': 'EN', 'Fct': 'FC', 'Gombe': 'GO', 'Imo': 'IM',
    'Jigawa': 'JI', 'Kaduna': 'KD', 'Kano': 'KN', 'Katsina': 'KT',
    'Kebbi': 'KE', 'Kogi': 'KO', 'Kwara': 'KW', 'Lagos': 'LA',
    'Nasarawa': 'NA', 'Niger': 'NI', 'Ogun': 'OG', 'Ondo': 'ON',
    'Osun': 'OS', 'Oyo': 'OY', 'Plateau': 'PL', 'Rivers': 'RV',
    'Sokoto': 'SO', 'Taraba': 'TA', 'Yobe': 'YO', 'Zamfara': 'ZA',
}

# Common Nigerian localities → (city, state). Used to sharpen location
# when a Google search snippet mentions one of these areas. Small on
# purpose — extend as you run into more.
NIGERIA_LOCALITY_MAP = {
    'ibeju-lekki': ('Ibeju-Lekki', 'Lagos'), 'ibeju lekki': ('Ibeju-Lekki', 'Lagos'),
    'lekki': ('Lekki', 'Lagos'), 'ajah': ('Ajah', 'Lagos'),
    'sangotedo': ('Sangotedo', 'Lagos'), 'epe': ('Epe', 'Lagos'),
    'ikoyi': ('Ikoyi', 'Lagos'), 'victoria island': ('Victoria Island', 'Lagos'),
    'ikeja': ('Ikeja', 'Lagos'), 'surulere': ('Surulere', 'Lagos'),
    'yaba': ('Yaba', 'Lagos'), 'abijo': ('Abijo', 'Lagos'),
    'ogombo': ('Ogombo', 'Lagos'), 'badore': ('Badore', 'Lagos'),
    'abuja': ('Abuja', 'FCT'), 'gwarinpa': ('Gwarinpa', 'FCT'),
    'lugbe': ('Lugbe', 'FCT'), 'guzape': ('Guzape', 'FCT'), 'jahi': ('Jahi', 'FCT'),
    'port harcourt': ('Port Harcourt', 'Rivers'),
    'ibadan': ('Ibadan', 'Oyo'),
    'benin city': ('Benin City', 'Edo'), 'benin': ('Benin City', 'Edo'),
    'enugu': ('Enugu', 'Enugu'), 'owerri': ('Owerri', 'Imo'),
    'asaba': ('Asaba', 'Delta'), 'kano': ('Kano', 'Kano'),
}

# Flyer keyword → TYPE_CHOICES code (checked in order — first match wins).
PROPERTY_TYPE_KEYWORDS = [
    ('DETACHED DUPLEX', 'duplex'), ('SEMI DETACHED', 'semi_detached'),
    ('SEMI-DETACHED', 'semi_detached'), ('DUPLEX', 'duplex'),
    ('TOWNHOUSE', 'terrace'), ('TERRACE', 'terrace'),
    ('BUNGALOW', 'bungalow'), ('MANSION', 'mansion'), ('VILLA', 'villa'),
    ('PENTHOUSE', 'penthouse'), ('MAISONETTE', 'maisonette'),
    ('SELF CONTAIN', 'self_contain'), ('MINI FLAT', 'mini_flat'),
    ('BOYS QUARTERS', 'boys_quarters'),
    ('SHOP', 'shop'), ('OFFICE', 'office'), ('WAREHOUSE', 'warehouse'),
    ('COMMERCIAL LAND', 'commercial_land'), ('AGRIC', 'agricultural_land'),
    ('LAND', 'residential_land'), ('PLOT', 'residential_land'),
]

TYPE_CATEGORY_MAP = {
    'detached_house': 'residential', 'semi_detached': 'residential',
    'terrace': 'residential', 'duplex': 'residential',
    'bungalow': 'residential', 'mansion': 'residential',
    'villa': 'residential', 'studio': 'residential',
    '1_bed_flat': 'residential', '2_bed_flat': 'residential',
    '3_bed_flat': 'residential', '4_bed_flat': 'residential',
    'penthouse': 'residential', 'maisonette': 'residential',
    'serviced_apt': 'residential', 'self_contain': 'residential',
    'mini_flat': 'residential', 'boys_quarters': 'residential',
    'estate_house': 'residential',
    'residential_land': 'land', 'commercial_land': 'land',
    'agricultural_land': 'land', 'industrial_land': 'land',
    'office': 'commercial', 'shop': 'commercial',
    'warehouse': 'commercial',
}

# Sentinel so a subclass that hasn't filled in a TODO field fails
# loudly and early instead of silently writing wrong data.
TODO = None


# ─────────────────────────────────────────────────────────────────────────────
class DriveDeveloperImportCommand(BaseCommand):
    """
    Subclass this and set the class attributes below. See any of
    import_zylus.py / import_dayclar.py / etc. for a filled-in example.
    """

    # ── Fill these in per developer ─────────────────────────────────────────
    DEVELOPER_NAME: str = TODO
    DRIVE_FOLDER_ID: str = TODO
    WEBSITE: str = ''
    HEADQUARTERS: str = ''
    TAGLINE: str = ''
    DEFAULT_STATE_NAME: str = TODO
    DEFAULT_CITY_NAME: str = TODO

    # ── CLI args ─────────────────────────────────────────────────────────────
    def add_arguments(self, parser):
        parser.add_argument(
            '--folder-id', default=None,
            help='Override the Drive folder ID baked into this command',
        )
        parser.add_argument(
            '--service-account-file', default=None,
            help='Path to the Google service-account JSON key '
                 '(or set GOOGLE_DRIVE_SERVICE_ACCOUNT_FILE)',
        )
        parser.add_argument(
            '--limit', type=int, default=None,
            help='Maximum number of flyers to import (default: all of them)',
        )
        parser.add_argument(
            '--dry-run', action='store_true',
            help='Preview parsed fields without touching the DB',
        )
        parser.add_argument(
            '--update-existing', action='store_true',
            help='Re-OCR already-imported flyers and refresh price/description',
        )
        parser.add_argument(
            '--skip-search', action='store_true',
            help='Skip the Google Custom Search enrichment step '
                 '(faster; also the default if no API key is configured)',
        )
        parser.add_argument(
            '--skip-description', action='store_true',
            help='Skip LLM-generated SEO descriptions, use the plain '
                 'fallback description instead (also the default if none '
                 'of GROQ_API_KEY / GEMINI_API_KEY / ANTHROPIC_API_KEY '
                 'are configured)',
        )

    # ── Entry point ──────────────────────────────────────────────────────────
    def handle(self, *args, **options):
        self._validate_config()

        self.dry_run = options['dry_run']
        self.update_existing = options['update_existing']
        self.skip_search = options['skip_search'] or not (
            os.environ.get('GOOGLE_SEARCH_API_KEY') and os.environ.get('GOOGLE_SEARCH_CX')
        )
        self.skip_description = options['skip_description'] or not (
            os.environ.get('GROQ_API_KEY')
            or os.environ.get('GEMINI_API_KEY')
            or os.environ.get('ANTHROPIC_API_KEY')
        )
        limit = options['limit']
        folder_id = options['folder_id'] or self.DRIVE_FOLDER_ID
        sa_file = options['service_account_file'] or os.environ.get(
            'GOOGLE_DRIVE_SERVICE_ACCOUNT_FILE', ''
        )

        if self.dry_run:
            self.stdout.write(self.style.WARNING('⚠  DRY RUN — nothing will be saved\n'))

        service = self._get_drive_service(sa_file)

        self.stdout.write(f'📂  Walking Drive folder {folder_id} for images …')
        files = self._list_drive_images(service, folder_id, limit)
        self.stdout.write(f'📦  Found {len(files)} flyer image(s)\n')
        if not files:
            raise CommandError(
                'No images found. Check the folder ID and make sure the '
                'service account has at least Viewer access to it.'
            )

        self.developer = None if self.dry_run else self._bootstrap_developer()

        imported = updated = skipped = errors = 0
        for idx, f in enumerate(files, 1):
            label = f.get('name', f['id'])[:60]
            self.stdout.write(f'[{idx:>3}/{len(files)}] {label}')
            try:
                result = self._import_one_image(service, f)
                if result == 'imported':
                    imported += 1
                    self.stdout.write(self.style.SUCCESS('    ↳ ✓ imported'))
                elif result == 'updated':
                    updated += 1
                    self.stdout.write(self.style.SUCCESS('    ↳ ↻ updated'))
                elif result == 'dry_run':
                    imported += 1
                else:  # 'exists'
                    skipped += 1
                    self.stdout.write('    ↳ already imported — skip')
            except Exception as exc:
                errors += 1
                self.stdout.write(self.style.ERROR(f'    ↳ ERROR: {exc}'))

        self.stdout.write('\n' + '─' * 60)
        self.stdout.write(self.style.SUCCESS(
            f'  Done! Imported: {imported}  Updated: {updated}  '
            f'Skipped: {skipped}  Errors: {errors}'
        ))

    # ──────────────────────────────────────────────────────────────────────────
    # CONFIG VALIDATION
    # ──────────────────────────────────────────────────────────────────────────

    def _validate_config(self):
        missing = [
            attr for attr in (
                'DEVELOPER_NAME', 'DRIVE_FOLDER_ID',
                'DEFAULT_STATE_NAME', 'DEFAULT_CITY_NAME',
            )
            if not getattr(self, attr, None)
        ]
        if missing:
            raise CommandError(
                f'{self.__class__.__module__}: please fill in '
                f'{", ".join(missing)} (see the TODO comments in that file) '
                f'before running this command.'
            )

    # ──────────────────────────────────────────────────────────────────────────
    # GOOGLE DRIVE
    # ──────────────────────────────────────────────────────────────────────────
    # Talks to the Drive v3 REST API directly over `requests`, rather than
    # via google-api-python-client (which goes through httplib2 under the
    # hood). httplib2 has a long history of flaky/failing TLS handshakes on
    # Windows — particularly behind antivirus "HTTPS scanning" — showing up
    # as ssl.SSLEOFError during the OAuth token refresh. Using `requests`
    # (which Django/pip already depend on and which reliably works in the
    # same environments) sidesteps that layer entirely. One side effect:
    # google-api-python-client / google-auth-httplib2 / httplib2 are no
    # longer actually required — only google-auth and requests are.

    DRIVE_API_BASE = 'https://www.googleapis.com/drive/v3'

    def _get_drive_service(self, service_account_file: str):
        """Returns an authenticated requests.Session (not a googleapiclient
        Resource) — every Drive call below hits the REST API with it directly.

        Two ways to supply credentials, checked in this order:
          1. GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON — the full JSON key content as
             a single env var value. Use this on Railway/Render/any host
             whose filesystem doesn't persist between deploys.
          2. A file path — GOOGLE_DRIVE_SERVICE_ACCOUNT_FILE env var or
             --service-account-file. Use this when the key actually sits on
             the disk the command runs on (e.g. your own machine).
        """
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import AuthorizedSession
        except ImportError as exc:
            raise CommandError(
                'Missing Google auth libraries. Install with:\n'
                '  pip install google-auth requests'
            ) from exc

        scopes = ['https://www.googleapis.com/auth/drive.readonly']

        raw_json = os.environ.get('GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON', '')
        if raw_json:
            try:
                info = json.loads(raw_json)
            except json.JSONDecodeError as exc:
                raise CommandError(
                    'GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON is set but is not '
                    f'valid JSON ({exc}). Paste the full, unmodified contents '
                    'of the key file as the variable value — braces included.'
                ) from exc
            creds = service_account.Credentials.from_service_account_info(info, scopes=scopes)
            return AuthorizedSession(creds)

        if not service_account_file or not os.path.exists(service_account_file):
            raise CommandError(
                'Google Drive credentials not found.\n'
                'On a host with an ephemeral filesystem (Railway, Render, etc.) '
                'set GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON to the full contents of '
                'your key file in that platform\'s dashboard.\n'
                'On a machine where the key file actually exists on disk, '
                'pass --service-account-file /path/to/key.json or set '
                'GOOGLE_DRIVE_SERVICE_ACCOUNT_FILE instead.\n'
                'See the setup instructions at the top of _drive_base.py.'
            )

        creds = service_account.Credentials.from_service_account_file(
            service_account_file, scopes=scopes,
        )
        return AuthorizedSession(creds)

    def _list_drive_images(self, service, folder_id: str, limit: Optional[int]) -> list:
        """
        Recursively walk the folder tree starting at folder_id and return
        every image file found, regardless of whether this developer's
        flyers sit flat in one folder or nested in per-estate subfolders.
        `service` here is the requests.Session from _get_drive_service().
        """
        images = []
        stack = [folder_id]
        while stack:
            current = stack.pop()
            page_token = None
            while True:
                params = {
                    'q': f"'{current}' in parents and trashed = false",
                    'fields': 'nextPageToken, files(id, name, mimeType)',
                    'pageSize': 100,
                    'supportsAllDrives': 'true',
                    'includeItemsFromAllDrives': 'true',
                }
                if page_token:
                    params['pageToken'] = page_token
                resp = service.get(f'{self.DRIVE_API_BASE}/files', params=params, timeout=30)
                if resp.status_code != 200:
                    raise CommandError(
                        f'Drive API error {resp.status_code} listing folder '
                        f'{current}: {resp.text[:300]}'
                    )
                data = resp.json()
                for f in data.get('files', []):
                    if f['mimeType'] == 'application/vnd.google-apps.folder':
                        stack.append(f['id'])
                    elif f['mimeType'].startswith('image/'):
                        images.append(f)
                        if limit and len(images) >= limit:
                            return images
                page_token = data.get('nextPageToken')
                if not page_token:
                    break
        return images

    def _download_drive_file(self, service, file_id: str) -> bytes:
        resp = service.get(
            f'{self.DRIVE_API_BASE}/files/{file_id}',
            params={'alt': 'media'},
            timeout=60,
        )
        if resp.status_code != 200:
            raise CommandError(
                f'Drive API error {resp.status_code} downloading file '
                f'{file_id}: {resp.text[:300]}'
            )
        return resp.content

    # ──────────────────────────────────────────────────────────────────────────
    # OCR
    # ──────────────────────────────────────────────────────────────────────────

    def _ocr_image(self, image_bytes: bytes) -> str:
        try:
            import pytesseract
            from PIL import Image
        except ImportError as exc:
            raise CommandError(
                'pytesseract and Pillow are required for OCR.\n'
                '  pip install pytesseract Pillow\n'
                'and make sure the tesseract-ocr binary is installed system-wide '
                '(sudo apt-get install tesseract-ocr / brew install tesseract / '
                'the UB Mannheim installer on Windows).'
            ) from exc

        # pytesseract is only a wrapper — it shells out to the actual
        # tesseract.exe binary. On Linux/Mac that binary ends up on PATH
        # automatically via apt/brew, so this is usually a no-op there.
        # On Windows there's no such PATH guarantee, so rather than ask
        # you to edit system PATH (easy to get wrong, needs a terminal
        # restart), this just points pytesseract straight at the .exe if
        # you tell it where one is:
        #     set TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
        # Leave it unset on Linux/Mac/Render and this does nothing.
        explicit_cmd = os.environ.get('TESSERACT_CMD')
        if explicit_cmd:
            pytesseract.pytesseract.tesseract_cmd = explicit_cmd

        try:
            img = Image.open(BytesIO(image_bytes))
            return pytesseract.image_to_string(img)
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'    ↳ ⚠ OCR failed: {exc}'))
            return ''

    # ──────────────────────────────────────────────────────────────────────────
    # FLYER TEXT PARSING
    # ──────────────────────────────────────────────────────────────────────────

    @staticmethod
    def _parse_money(digits: str, suffix: Optional[str]) -> Optional[Decimal]:
        """
        "20M" → 20,000,000. "18.6M" → 18,600,000. Straightforward.

        The tricky case is something like "11,160M" or "79,050M": OCR
        very often turns a decimal point into a comma ("11.160M" is
        meant), and a real flyer never means this as a literal
        thousands-grouped figure immediately followed by "M" — nobody
        writes a price that way. So: a short "D,DDD" pattern (exactly
        one comma, exactly 3 digits after it, no literal decimal point)
        directly followed by M/K is read as D.DDD, not D*1000. A fully
        grouped number with 2+ commas (e.g. "5,580,000") is already a
        complete value and any trailing M/K on it is ignored as noise.
        """
        raw = digits.strip()
        groups = raw.split(',')

        if suffix and len(groups) == 2 and len(groups[1]) == 3 and '.' not in raw:
            cleaned = f'{groups[0]}.{groups[1]}'
            suffix_to_apply = suffix
        else:
            cleaned = raw.replace(',', '')
            suffix_to_apply = suffix if len(groups) <= 2 else None

        try:
            value = Decimal(cleaned)
        except InvalidOperation:
            return None

        if suffix_to_apply == 'M':
            value *= Decimal('1000000')
        elif suffix_to_apply == 'K':
            value *= Decimal('1000')

        # Guard rails against OCR noise (phone numbers, dates, stray digits)
        if value < 10_000 or value > Decimal('20000000000'):
            return None
        return value

    def _parse_flyer_text(self, raw_text: str) -> dict:
        """
        Best-effort extraction of estate name / price / size / bedrooms
        from OCR'd flyer text. Real OCR on these promo flyers is noisy —
        every regex here is deliberately forgiving, and the full raw
        text is always preserved separately so nothing is permanently
        lost if a field comes out wrong.
        """
        text = raw_text or ''
        upper = re.sub(r'\s+', ' ', text).strip().upper()

        result = {
            'title': None, 'bedrooms': 0, 'bathrooms': 0,
            'square_meters': None, 'prices_ngn': [],
            'price': None, 'original_price': None, 'multi_unit': False,
        }

        sqm_matches = [int(x) for x in re.findall(r'(\d{2,5})\s*SQM', upper)]
        if sqm_matches:
            result['square_meters'] = sqm_matches[0]

        m = re.search(r'(\d)\s*[- ]?BED(?:ROOM)?S?', upper)
        if m:
            result['bedrooms'] = int(m.group(1))

        m = re.search(r'(\d)\s*[- ]?BATH(?:ROOM)?S?', upper)
        if m:
            result['bathrooms'] = int(m.group(1))

        # Money: "N5,580,000", "N20M", "₦85M", "N427.5M" …
        for mm in re.finditer(r'[₦N]\s?([\d][\d,\.]*)\s*(M|K)?\b', upper):
            value = DriveDeveloperImportCommand._parse_money(mm.group(1), mm.group(2))
            if value:
                result['prices_ngn'].append(value)

        # Some flyers advertise TWO+ separate units on one image (e.g.
        # a 500SQM plot AND a 300SQM plot, each with its own original/
        # discount price pair). With everything flattened into one
        # list there's no reliable way to tell which price belongs to
        # which size — more than one size mentioned, or more than 2
        # price figures, is the signal. Rather than risk pairing the
        # wrong price with this property, leave price blank and let a
        # human split it from the raw OCR text / image.
        if len(set(sqm_matches)) > 1 or len(result['prices_ngn']) > 2:
            result['multi_unit'] = True
        elif result['prices_ngn']:
            # Exactly one unit: flyers list the original price first,
            # discounted price second.
            result['price'] = min(result['prices_ngn'])
            if len(result['prices_ngn']) > 1:
                result['original_price'] = max(result['prices_ngn'])

        # Title: the first clean words before marketing boilerplate kicks in.
        noise = (
            'CLIENT', 'PROMO', 'ENJOY', 'DISCOUNT', 'BUY NOW', 'VALIDITY',
            'MONTHS', 'INTEREST FREE', 'OUTRIGHT', 'SQM', 'BED',
        )
        lines = [l.strip() for l in re.split(r'[\r\n]+', text) if l.strip()]
        title_parts = []
        for line in lines:
            if any(n in line.upper() for n in noise):
                break
            title_parts.append(line)
            if len(' '.join(title_parts)) > 40:
                break
        result['title'] = ' '.join(title_parts).strip().title() or None

        return result

    def _map_type(self, parsed: dict, title: str, raw_text: str) -> str:
        combined = f'{title} {raw_text}'.upper()
        for kw, code in PROPERTY_TYPE_KEYWORDS:
            if kw in combined:
                return code
        bedrooms = parsed.get('bedrooms') or 0
        if 'APARTMENT' in combined or 'FLAT' in combined:
            if 1 <= bedrooms <= 4:
                return f'{bedrooms}_bed_flat'
            return 'serviced_apt'
        if bedrooms >= 4:
            return 'duplex'
        if 1 <= bedrooms <= 3:
            return f'{bedrooms}_bed_flat'
        return 'estate_house'

    @staticmethod
    def _sqm_to_sqft(sqm: Optional[int]) -> Optional[int]:
        if not sqm:
            return None
        return int(round(sqm * 10.7639))

    # ──────────────────────────────────────────────────────────────────────────
    # WEB / GOOGLE SEARCH ENRICHMENT
    # ──────────────────────────────────────────────────────────────────────────

    def _web_search_enrich(self, query: str) -> Optional[dict]:
        api_key = os.environ.get('GOOGLE_SEARCH_API_KEY', '')
        cx = os.environ.get('GOOGLE_SEARCH_CX', '')
        if not api_key or not cx:
            return None
        try:
            resp = requests.get(
                'https://www.googleapis.com/customsearch/v1',
                params={'key': api_key, 'cx': cx, 'q': query, 'num': 5},
                timeout=15,
            )
            resp.raise_for_status()
            items = resp.json().get('items') or []
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'    ↳ ⚠ search skipped: {exc}'))
            return None
        if not items:
            return None

        top = items[0]
        snippet = top.get('snippet', '')
        combined = f"{top.get('title', '')} {snippet}".lower()
        city = state = None
        for key, (c, s) in NIGERIA_LOCALITY_MAP.items():
            if key in combined:
                city, state = c, s
                break

        # Grounding material for the SEO description step below — several
        # results, not just the top one, so Claude has enough real-world
        # detail to write from without inventing anything.
        all_snippets = []
        for it in items[:5]:
            t, s = it.get('title', ''), it.get('snippet', '')
            if t or s:
                all_snippets.append(f'{t}: {s}'.strip(': '))

        return {
            'snippet': snippet,
            'source_url': top.get('link', ''),
            'city': city,
            'state': state,
            'all_snippets': all_snippets,
        }

    # Dark-theme-safe inline text color for CKEditor description content —
    # matches your existing convention of inline styles so they survive
    # CKEditor's CSS stripping and stay readable on the dark background.
    # Swap this to your exact site color if it differs.
    CKEDITOR_TEXT_COLOR = '#f1f1f1'

    def _post_with_retry(self, url: str, **kwargs) -> requests.Response:
        """
        requests.post with one extra behavior: on a 429 (rate limited), wait
        and retry instead of giving up immediately. Honors the provider's
        own Retry-After header when it sends one (Groq/Gemini/Anthropic all
        sometimes do), otherwise backs off 5s, 10s, 20s. Up to 3 attempts
        total, then returns whatever the last response was (still a 429 if
        the provider kept refusing) — the caller's existing raise_for_status
        reports that as it already did before this helper existed.
        """
        wait = 5
        resp = requests.post(url, **kwargs)
        for attempt in range(2):
            if resp.status_code != 429:
                return resp
            retry_after = resp.headers.get('Retry-After')
            if retry_after:
                try:
                    wait = max(wait, float(retry_after))
                except ValueError:
                    pass
            self.stdout.write(self.style.WARNING(
                f'    ↳ ⚠ rate limited (429) — waiting {wait:.0f}s before retry {attempt + 1}/2…'
            ))
            time.sleep(wait)
            wait *= 2
            resp = requests.post(url, **kwargs)
        return resp

    def _call_groq(self, prompt: str) -> Optional[str]:
        """Free tier, no card required — https://console.groq.com/keys"""
        api_key = os.environ.get('GROQ_API_KEY', '')
        if not api_key:
            return None
        model = os.environ.get('GROQ_MODEL', 'openai/gpt-oss-120b')
        try:
            resp = self._post_with_retry(
                'https://api.groq.com/openai/v1/chat/completions',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json={
                    'model': model,
                    'messages': [{'role': 'user', 'content': prompt}],
                    'max_tokens': 700,
                },
                timeout=40,
            )
            resp.raise_for_status()
            return resp.json()['choices'][0]['message']['content'].strip()
        except Exception as exc:
            hint = ''
            if '404' in str(exc):
                hint = (
                    ' — Groq likely retired this model; set GROQ_MODEL to '
                    'one from https://api.groq.com/openai/v1/models '
                    '(curl -H "Authorization: Bearer $GROQ_API_KEY" that URL)'
                )
            self.stdout.write(self.style.WARNING(
                f'    ↳ ⚠ Groq description generation skipped: {exc}{hint}'
            ))
            return None

    def _call_gemini(self, prompt: str) -> Optional[str]:
        """Free tier — https://aistudio.google.com/apikey"""
        api_key = os.environ.get('GEMINI_API_KEY', '')
        if not api_key:
            return None
        model = os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash')
        try:
            resp = self._post_with_retry(
                f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                headers={'x-goog-api-key': api_key, 'Content-Type': 'application/json'},
                json={'contents': [{'parts': [{'text': prompt}]}]},
                timeout=40,
            )
            resp.raise_for_status()
            return resp.json()['candidates'][0]['content']['parts'][0]['text'].strip()
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'    ↳ ⚠ Gemini description generation skipped: {exc}'))
            return None

    def _call_anthropic(self, prompt: str) -> Optional[str]:
        """Paid, per-call — https://console.anthropic.com"""
        api_key = os.environ.get('ANTHROPIC_API_KEY', '')
        if not api_key:
            return None
        model = os.environ.get('ANTHROPIC_MODEL', 'claude-sonnet-5')
        try:
            resp = self._post_with_retry(
                'https://api.anthropic.com/v1/messages',
                headers={
                    'x-api-key': api_key,
                    'anthropic-version': '2023-06-01',
                    'content-type': 'application/json',
                },
                json={
                    'model': model,
                    'max_tokens': 700,
                    'messages': [{'role': 'user', 'content': prompt}],
                },
                timeout=40,
            )
            resp.raise_for_status()
            blocks = resp.json().get('content', [])
            return ''.join(b.get('text', '') for b in blocks if b.get('type') == 'text').strip()
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'    ↳ ⚠ Anthropic description generation skipped: {exc}'))
            return None

    def _call_llm(self, prompt: str) -> Optional[str]:
        """
        Tries whichever provider is configured, cheapest/free first: Groq
        (free, no card) → Gemini (free tier) → Anthropic (paid). Returns
        the first successful response, or None if nothing is configured
        or every configured provider failed.
        """
        for call in (self._call_groq, self._call_gemini, self._call_anthropic):
            text = call(prompt)
            if text:
                return text
        return None

    # A raw image this big (before base64, which inflates size ~33%) risks
    # tripping a provider's per-request payload limit — skip the vision call
    # rather than let it fail with a confusing error.
    MAX_VISION_IMAGE_BYTES = 10 * 1024 * 1024

    def _call_groq_vision(self, prompt: str, image_b64: str, mime_type: str) -> Optional[str]:
        """Same free Groq account as _call_groq, but their vision-capable
        model — check https://console.groq.com/docs/vision if this 404s,
        since Groq's vision model lineup also rotates."""
        api_key = os.environ.get('GROQ_API_KEY', '')
        if not api_key:
            return None
        model = os.environ.get('GROQ_VISION_MODEL', 'qwen/qwen3.8-27b')
        try:
            resp = self._post_with_retry(
                'https://api.groq.com/openai/v1/chat/completions',
                headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                json={
                    'model': model,
                    'messages': [{
                        'role': 'user',
                        'content': [
                            {'type': 'text', 'text': prompt},
                            {'type': 'image_url', 'image_url': {
                                'url': f'data:{mime_type};base64,{image_b64}'
                            }},
                        ],
                    }],
                    'max_tokens': 800,
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()['choices'][0]['message']['content'].strip()
        except Exception as exc:
            hint = ''
            if '404' in str(exc):
                hint = ' — check https://console.groq.com/docs/vision for the current vision model name'
            self.stdout.write(self.style.WARNING(
                f'    ↳ ⚠ Groq vision call skipped: {exc}{hint}'
            ))
            return None

    def _call_gemini_vision(self, prompt: str, image_b64: str, mime_type: str) -> Optional[str]:
        """Gemini models are natively multimodal — same model/key as _call_gemini."""
        api_key = os.environ.get('GEMINI_API_KEY', '')
        if not api_key:
            return None
        model = os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash')
        try:
            resp = self._post_with_retry(
                f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                headers={'x-goog-api-key': api_key, 'Content-Type': 'application/json'},
                json={'contents': [{'parts': [
                    {'text': prompt},
                    {'inline_data': {'mime_type': mime_type, 'data': image_b64}},
                ]}]},
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()['candidates'][0]['content']['parts'][0]['text'].strip()
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'    ↳ ⚠ Gemini vision call skipped: {exc}'))
            return None

    def _call_anthropic_vision(self, prompt: str, image_b64: str, mime_type: str) -> Optional[str]:
        """Claude models accept image content blocks — same key as _call_anthropic."""
        api_key = os.environ.get('ANTHROPIC_API_KEY', '')
        if not api_key:
            return None
        model = os.environ.get('ANTHROPIC_MODEL', 'claude-sonnet-5')
        try:
            resp = self._post_with_retry(
                'https://api.anthropic.com/v1/messages',
                headers={
                    'x-api-key': api_key,
                    'anthropic-version': '2023-06-01',
                    'content-type': 'application/json',
                },
                json={
                    'model': model,
                    'max_tokens': 800,
                    'messages': [{
                        'role': 'user',
                        'content': [
                            {'type': 'image', 'source': {
                                'type': 'base64', 'media_type': mime_type, 'data': image_b64,
                            }},
                            {'type': 'text', 'text': prompt},
                        ],
                    }],
                },
                timeout=60,
            )
            resp.raise_for_status()
            blocks = resp.json().get('content', [])
            return ''.join(b.get('text', '') for b in blocks if b.get('type') == 'text').strip()
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f'    ↳ ⚠ Anthropic vision call skipped: {exc}'))
            return None

    def _call_vision_llm(self, prompt: str, image_bytes: bytes, mime_type: str) -> Optional[str]:
        """Same free-first-then-paid order as _call_llm, but the image-capable versions."""
        if len(image_bytes) > self.MAX_VISION_IMAGE_BYTES:
            self.stdout.write(self.style.WARNING(
                f'    ↳ ⚠ image too large for vision call ({len(image_bytes):,} bytes) — skipped'
            ))
            return None
        image_b64 = base64.b64encode(image_bytes).decode('ascii')
        for call in (self._call_groq_vision, self._call_gemini_vision, self._call_anthropic_vision):
            text = call(prompt, image_b64, mime_type)
            if text:
                return text
        return None

    def _generate_title_and_description(
        self, image_bytes: bytes, mime_type: str, city_hint: str, state_hint: str,
        parsed: dict, search_snippets: list,
    ) -> tuple:
        """
        Has a vision-capable LLM look at the actual flyer image (not just
        OCR'd text) and return BOTH a clean, SEO-styled title and a detailed
        description in one call. This is what fixes titles that fell back to
        the raw Drive filename ("WhatsApp Image 2026-...jpeg") — the model
        reads the estate name directly off the image instead of relying on
        OCR+regex, which is far more failure-prone on stylised flyers.
        Returns (title_or_None, description_or_None); either half can come
        back None independently if the model's response didn't parse cleanly.
        """
        if parsed['multi_unit']:
            price_line = (
                f"Multiple unit sizes/prices advertised on this flyer: "
                f"{', '.join(f'₦{p:,.0f}' for p in parsed['prices_ngn'])} "
                f"(mention as available in multiple options/sizes, don't "
                f"state one single price as definitive)"
            )
        elif parsed['price'] and parsed['original_price']:
            price_line = f"₦{parsed['price']:,.0f} promo price (was ₦{parsed['original_price']:,.0f})"
        elif parsed['price']:
            price_line = f"₦{parsed['price']:,.0f}"
        else:
            price_line = 'not confidently detected yet — read it off the image if visible'

        size_bits = []
        if parsed['square_meters']:
            size_bits.append(f"{parsed['square_meters']} sqm plot")
        if parsed['bedrooms']:
            size_bits.append(f"{parsed['bedrooms']} bedroom(s)")
        if parsed['bathrooms']:
            size_bits.append(f"{parsed['bathrooms']} bathroom(s)")
        size_line = ', '.join(size_bits) or 'read it off the image if shown'

        context_block = '\n'.join(f'- {s}' for s in search_snippets) if search_snippets else '(none found)'

        prompt = f"""You are writing a property listing title and description for Nestova Property, a Nigerian real estate marketplace (nestovaproperty.com). Look carefully at the attached property flyer image and read the actual estate/property name, size, price and any other details directly off it.

KNOWN FACTS SO FAR (treat as reliable, but the image itself is the primary source — correct these if the image clearly shows something different):
- Developer: {self.DEVELOPER_NAME}
- Likely location: {city_hint}, {state_hint}, Nigeria
- Size/layout detected so far: {size_line}
- Price detected so far: {price_line}

BACKGROUND SEARCH CONTEXT — for flavor only, do not copy wording, do not treat as confirmed fact about this exact property:
{context_block}

TASKS:
1. TITLE — specific, SEO-styled, in this house format: "[Bedroom count/type if applicable] [Property Type] for Sale in [City], [State] – [Estate/Property Name]" (e.g. "Luxury 2 & 3 Bedroom Terrace Duplex + BQ for Sale in Ajah, Lagos – The Ambiance II"; drop the bedroom part for bare land/plots). Read the real estate/property name off the image — NEVER use a generic phrase, a filename, or the words "WhatsApp" or "Image".
2. DESCRIPTION — 150-250 words, plain HTML using only <p> tags (no markdown, no headings/lists). Work in SEO phrases naturally (e.g. "for sale in {city_hint}"). Persuasive, professional tone for a Nigerian real estate buyer/investor. End with a short call to action. Do not invent a street address or legal/amenity claims not shown on the flyer or given above.

Respond in EXACTLY this format and nothing else:
TITLE: <the title, one line, no quotes>
===DESCRIPTION===
<the HTML paragraphs>"""

        raw = self._call_vision_llm(prompt, image_bytes, mime_type)
        if not raw:
            return None, None

        raw = re.sub(r'^```(?:\w+)?\s*|\s*```\s*$', '', raw.strip())
        m = re.search(r'TITLE:\s*(.+?)\s*={3,}\s*DESCRIPTION\s*={3,}\s*(.*)', raw, re.DOTALL | re.IGNORECASE)
        if not m:
            # Model didn't follow the format — treat it all as description,
            # let the caller's own fallback logic handle the title.
            return None, (raw.strip() or None)

        title = m.group(1).strip().strip('"').strip()
        if not title or 'whatsapp' in title.lower() or 'image' in title.lower()[:20]:
            title = None  # safety net — never let the junk pattern through

        description = m.group(2).strip()
        description = re.sub(r'^```(?:html)?\s*|\s*```\s*$', '', description)
        description = re.sub(r'<p(?![^>]*style=)', f'<p style="color:{self.CKEDITOR_TEXT_COLOR};"', description)

        return title, (description or None)

    def _generate_seo_description(
        self, title: str, city_name: str, state_name: str,
        parsed: dict, search_snippets: list,
    ) -> Optional[str]:
        """
        Has an LLM write an original, SEO-oriented description from the
        known flyer facts plus web-search context — NOT by copying search
        result text (that would be duplicate content and hurts SEO, besides
        being someone else's wording). Returns None (caller falls back to
        the plain description) if no provider is configured or every call
        fails.
        """
        if parsed['multi_unit']:
            price_line = (
                f"Multiple unit sizes/prices advertised on this flyer: "
                f"{', '.join(f'₦{p:,.0f}' for p in parsed['prices_ngn'])} "
                f"(don't state one single price as definitive — mention it "
                f"as available in multiple options/sizes instead)"
            )
        elif parsed['price'] and parsed['original_price']:
            price_line = f"₦{parsed['price']:,.0f} promo price (was ₦{parsed['original_price']:,.0f})"
        elif parsed['price']:
            price_line = f"₦{parsed['price']:,.0f}"
        else:
            price_line = 'not stated — do not invent a figure, just omit price specifics'

        size_bits = []
        if parsed['square_meters']:
            size_bits.append(f"{parsed['square_meters']} sqm plot")
        if parsed['bedrooms']:
            size_bits.append(f"{parsed['bedrooms']} bedroom(s)")
        if parsed['bathrooms']:
            size_bits.append(f"{parsed['bathrooms']} bathroom(s)")
        size_line = ', '.join(size_bits) or 'not specified in the flyer'

        context_block = '\n'.join(f'- {s}' for s in search_snippets) if search_snippets else '(none found)'

        prompt = f"""You are writing a property listing description for Nestova Property, a Nigerian real estate marketplace (nestovaproperty.com).

CONFIRMED FACTS — use only these as facts about THIS property:
- Property/estate name: {title}
- Developer: {self.DEVELOPER_NAME}
- Location: {city_name}, {state_name}, Nigeria
- Size/layout: {size_line}
- Price: {price_line}

BACKGROUND SEARCH RESULTS — for tone/context only. Do not quote or copy wording. Do not present anything here as a confirmed fact about THIS specific property unless it matches the confirmed facts above:
{context_block}

Write a detailed, SEO-optimized property description, 150-250 words, as plain HTML using only <p> tags (no markdown, no headings, no lists). Naturally work in search-relevant phrases such as "{title} for sale", "property in {city_name}", "{self.DEVELOPER_NAME} {city_name}". Tone: persuasive and professional for a Nigerian real estate buyer/investor audience. End with a short call to action. Do NOT invent a specific street address, do NOT invent amenities or legal claims not implied above — general appeal (growth area, investment potential, estate living) is fine without specifics. Output ONLY the HTML paragraphs — nothing before or after them."""

        text = self._call_llm(prompt)
        if not text:
            return None

        # Strip stray code fences some models add despite instructions.
        text = re.sub(r'^```(?:html)?\s*|\s*```\s*$', '', text.strip())

        # Inject the dark-theme-safe inline color on every <p> that doesn't
        # already have a style attribute, so this survives CKEditor's CSS
        # stripping the same way your other listing content does.
        text = re.sub(r'<p(?![^>]*style=)', f'<p style="color:{self.CKEDITOR_TEXT_COLOR};"', text)

        return text or None

    # ──────────────────────────────────────────────────────────────────────────
    # BOOTSTRAP / LOOKUP HELPERS
    # ──────────────────────────────────────────────────────────────────────────

    def _bootstrap_developer(self) -> Developer:
        dev, created = Developer.objects.get_or_create(
            name=self.DEVELOPER_NAME,
            defaults={
                'tagline': self.TAGLINE,
                'website': self.WEBSITE,
                'headquarters': self.HEADQUARTERS,
                'is_active': True,
            },
        )
        if created:
            self.stdout.write(f'  🏢  Created developer: {dev.name}')
        return dev

    @staticmethod
    def _normalize_state_name(name: Optional[str]) -> Optional[str]:
        name = (name or '').strip()
        if not name:
            return None
        if name.upper() in ('FCT', 'ABUJA', 'FCT ABUJA', 'ABUJA FCT'):
            return 'Fct'
        return name.title()

    def _get_or_create_state(self, name: str) -> State:
        name = self._normalize_state_name(name) or self._normalize_state_name(
            self.DEFAULT_STATE_NAME
        )
        code = NIGERIA_STATE_CODES.get(name, name[:2].upper())
        state, _ = State.objects.get_or_create(
            name=name, defaults={'code': code, 'is_active': True},
        )
        return state

    def _get_or_create_city(self, city_name: str, state_name: str) -> City:
        state = self._get_or_create_state(state_name)
        city_name = (city_name or self.DEFAULT_CITY_NAME).strip().title()[:100]
        city, _ = City.objects.get_or_create(
            name=city_name, state=state, defaults={'is_active': True},
        )
        return city

    def _get_or_create_property_type(self, code: str) -> PropertyType:
        category = TYPE_CATEGORY_MAP.get(code, 'residential')
        pt, _ = PropertyType.objects.get_or_create(
            name=code,
            defaults={'category': category, 'is_active': True, 'display_order': 0},
        )
        return pt

    def _get_or_create_status(self, code: str) -> PropertyStatus:
        st, _ = PropertyStatus.objects.get_or_create(name=code)
        return st

    # ──────────────────────────────────────────────────────────────────────────
    # CORE IMPORT
    # ──────────────────────────────────────────────────────────────────────────

    def _import_one_image(self, service, file_meta: dict) -> str:
        file_id = file_meta['id']
        file_name = file_meta.get('name', file_id)

        # Dedup by Drive file ID — robust across re-runs even if OCR
        # parses a slightly different title next time.
        existing = None
        if not self.dry_run:
            existing = Property.objects.filter(
                developer=self.developer,
                additional_features__drive_file_id=file_id,
            ).first()
            if existing and not self.update_existing:
                return 'exists'

        image_bytes = self._download_drive_file(service, file_id)
        mime_type = file_meta.get('mimeType', 'image/jpeg')
        ocr_text = self._ocr_image(image_bytes)
        parsed = self._parse_flyer_text(ocr_text)

        brand = self.DEVELOPER_NAME.split()[0]
        fallback_title = parsed['title'] or file_name
        if brand.upper() not in fallback_title.upper():
            fallback_title = f'{brand} {fallback_title}'.strip()
        fallback_title = fallback_title[:200]

        # ── Vision pass: have the LLM look at the actual flyer image for a
        #    clean, SEO-styled title (this is what fixes titles falling back
        #    to the raw Drive filename, e.g. "WhatsApp Image 2026-...jpeg")
        #    plus a full description, in one call. Runs even in --dry-run so
        #    you can preview the fixed titles before committing anything. ──
        vision_title = vision_description = None
        if not self.skip_description:
            vision_title, vision_description = self._generate_title_and_description(
                image_bytes=image_bytes,
                mime_type=mime_type,
                city_hint=self.DEFAULT_CITY_NAME,
                state_hint=self.DEFAULT_STATE_NAME,
                parsed=parsed,
                search_snippets=[],  # web search runs later, real-import only — see below
            )
            time.sleep(0.3)

        title = (vision_title or fallback_title)[:200]

        if self.dry_run:
            price_display = f'₦{parsed["price"]:,.0f}' if parsed['price'] else 'Price TBD'
            self.stdout.write(
                f'    ↳ "{title[:50]}" | {price_display} | '
                f'{parsed["bedrooms"]}bd | {parsed["square_meters"] or "?"}sqm'
            )
            if vision_description:
                preview = re.sub('<[^>]+>', '', vision_description)[:100]
                self.stdout.write(f'       📝 AI description preview: {preview}...')
            if parsed['multi_unit']:
                self.stdout.write(self.style.WARNING(
                    f'       ⚠ looks like a multi-unit flyer (prices found: '
                    f'{[f"₦{p:,.0f}" for p in parsed["prices_ngn"]]}) — '
                    f'price left blank, split it manually'
                ))
            elif parsed['price'] and parsed['price'] > 1_000_000_000:
                self.stdout.write(self.style.WARNING(
                    '       ⚠ price looks unusually high — check OCR text manually'
                ))
            return 'dry_run'

        # ── Enrich with a web search (optional) ─────────────────────────────
        city_name = self.DEFAULT_CITY_NAME
        state_name = self.DEFAULT_STATE_NAME
        search_snippet = ''
        search_source = ''
        enrich = None
        if not self.skip_search:
            enrich = self._web_search_enrich(f'{self.DEVELOPER_NAME} {parsed["title"] or ""} Nigeria')
            if enrich:
                city_name = enrich['city'] or city_name
                state_name = enrich['state'] or state_name
                search_snippet = enrich['snippet']
                search_source = enrich['source_url']
            time.sleep(0.3)  # be polite to the free-tier quota

        type_code = self._map_type(parsed, title, ocr_text)
        city = self._get_or_create_city(city_name, state_name)
        prop_type = self._get_or_create_property_type(type_code)
        prop_status = self._get_or_create_status('for_sale')

        # ── Description: plain fallback first, upgraded to a Claude-written
        #    SEO description below if ANTHROPIC_API_KEY is configured ──────
        fallback_parts = []
        if search_snippet:
            fallback_parts.append(search_snippet)
        if parsed['multi_unit']:
            fallback_parts.append(
                'This flyer advertises more than one unit/size — price left '
                'blank on import. Check the flyer image and set the correct '
                'price manually.'
            )
        elif parsed['original_price'] and parsed['price']:
            fallback_parts.append(
                f'Promo price ₦{parsed["price"]:,.0f} '
                f'(was ₦{parsed["original_price"]:,.0f}).'
            )
        description = ' '.join(fallback_parts) or f'{title} — imported from developer flyer.'

        if vision_description:
            # Already generated above, from the actual flyer image — this is
            # the preferred path and needs no further API calls.
            description = vision_description
        elif not self.skip_description:
            # Vision call failed/unavailable but descriptions are still
            # wanted — fall back to the text-only (OCR facts + search
            # snippets) version rather than leaving the plain one-liner.
            generated = self._generate_seo_description(
                title=title,
                city_name=city.name,
                state_name=city.state.name,
                parsed=parsed,
                search_snippets=(enrich['all_snippets'] if enrich else []),
            )
            if generated:
                description = generated
            time.sleep(0.3)

        additional_features = {
            'drive_file_id': file_id,
            'drive_file_name': file_name,
            'ocr_raw_text': (ocr_text or '')[:4000],
            'ocr_prices_found_ngn': [str(p) for p in parsed['prices_ngn']],
            'multi_unit_flyer': parsed['multi_unit'],
            'search_source_url': search_source,
            'imported_via': 'drive_flyer_import',
        }

        with transaction.atomic():
            if existing and self.update_existing:
                update_fields = ['updated_at', 'additional_features']
                existing.additional_features = additional_features
                if description:
                    existing.description = description
                    update_fields.append('description')
                if parsed['price'] is not None:
                    existing.price = parsed['price']
                    existing.is_call_for_price = False
                    update_fields.append('price')
                    update_fields.append('is_call_for_price')
                existing.save(update_fields=update_fields)
                prop = existing
                action = 'updated'
            else:
                prop = Property(
                    title=title,
                    description=description,
                    state=city.state,
                    city=city,
                    address=search_snippet[:490] if search_snippet else f'{city.name}, {city.state.name}',
                    property_type=prop_type,
                    status=prop_status,
                    bedrooms=parsed['bedrooms'],
                    bathrooms=parsed['bathrooms'],
                    # Flyers quote the PLOT size in sqm, not building floor
                    # area — that maps to lot_size, not square_feet, which
                    # stays unknown (None) unless you have better data.
                    square_feet=None,
                    lot_size=self._sqm_to_sqft(parsed['square_meters']),
                    price=parsed['price'],
                    is_call_for_price=parsed['price'] is None,
                    developer=self.developer,
                    is_new=True,
                    is_active=True,
                    additional_features=additional_features,
                )
                prop.save()
                action = 'imported'

                # Single flyer image doubles as the featured image —
                # reuse the bytes already downloaded for OCR.
                fname = f'{slugify(self.DEVELOPER_NAME)[:20]}-{slugify(title)[:40]}.jpg'
                prop.featured_image.save(fname, ContentFile(image_bytes, name=fname), save=True)

        return action