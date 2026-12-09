"""
Excel (.xlsx) bulk import & export utilities for DesignNest Materials & Supplier Offers.

Supports importing material images from:
  1. Image URLs (http:// or https://) in the `image_url` / `image` column
  2. Local file paths or filenames in the `image_path` / `image_file` / `image` column
  3. An optional uploaded ZIP archive of product images matched by filename
  4. Floating images embedded directly in rows of the Excel worksheet
"""

from io import BytesIO
from pathlib import Path, PurePosixPath
from decimal import Decimal, InvalidOperation
import os
import re
import zipfile

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction

from mainapp.models import Material, Supplier, SupplierOffer, SupplierPriceHistory


HEADER_ALIASES = {
    'name': 'name',
    'material_name': 'name',
    'product_name': 'name',
    'title': 'name',
    'category': 'category',
    'material_category': 'category',
    'type': 'category',
    'brand': 'brand',
    'manufacturer': 'brand',
    'product_code': 'product_code',
    'sku': 'product_code',
    'code': 'product_code',
    'dimensions': 'dimensions',
    'size': 'dimensions',
    'finish': 'finish',
    'surface_finish': 'finish',
    'unit': 'unit',
    'uom': 'unit',
    'unit_price': 'unit_price',
    'price': 'unit_price',
    'rate': 'unit_price',
    'benchmark_price': 'unit_price',
    'description': 'description',
    'desc': 'description',
    'details': 'description',
    'is_active': 'is_active',
    'active': 'is_active',
    'image': 'image',
    'image_url': 'image_url',
    'image_path': 'image_path',
    'image_file': 'image_file',
    'image_filename': 'image_file',
    'image_url_or_file': 'image',
    'photo': 'image',
    'supplier': 'supplier_name',
    'supplier_name': 'supplier_name',
    'store_type': 'store_type',
    'supplier_type': 'store_type',
    'offer_price': 'offer_price',
    'moq': 'moq',
    'gst_included': 'gst_included',
    'delivery_charge': 'delivery_charge',
    'availability': 'availability',
    'serviceable_pincodes': 'serviceable_pincodes',
    'pincodes': 'serviceable_pincodes',
    'product_url': 'product_url',
}

CATEGORY_KEYWORDS = [
    ('moroccan', 'tiles_moroccan'),
    ('marble', 'tiles_marble'),
    ('wood', 'tiles_wooden'),
    ('plank', 'tiles_wooden'),
    ('ceramic', 'tiles_ceramic'),
    ('vitrified', 'tiles_vitrified'),
    ('granite', 'stone_granite'),
    ('stone', 'stone_granite'),
    ('paint', 'wall_paint'),
    ('emulsion', 'wall_paint'),
    ('light', 'lighting'),
    ('sanitary', 'sanitaryware'),
    ('bath', 'sanitaryware'),
    ('cabinet', 'cabinetry'),
    ('fluted', 'cabinetry'),
    ('panel', 'cabinetry'),
]

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def _normalize_header(raw_header) -> str:
    if raw_header is None:
        return ''
    cleaned = re.sub(r'[^a-z0-9]+', '_', str(raw_header).strip().lower()).strip('_')
    return HEADER_ALIASES.get(cleaned, cleaned)


def _parse_decimal(value, default=Decimal('0.00')) -> Decimal:
    if value is None or str(value).strip() == '':
        return default
    cleaned = re.sub(r'[₹,\s]|rs\.?', '', str(value).strip(), flags=re.IGNORECASE)
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return default


def _parse_int(value, default=1) -> int:
    if value is None or str(value).strip() == '':
        return default
    try:
        return max(1, int(float(str(value).strip())))
    except (ValueError, TypeError):
        return default


def _parse_bool(value, default=True) -> bool:
    if value is None or str(value).strip() == '':
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ('true', '1', 'yes', 'y', 'active'):
        return True
    if text in ('false', '0', 'no', 'n', 'inactive'):
        return False
    return default


def _resolve_category(raw_category) -> str:
    if not raw_category:
        return 'tiles_vitrified'
    text = str(raw_category).strip()
    lowered = text.lower()
    for key, label in Material.CATEGORY_CHOICES:
        if lowered == key.lower() or lowered == label.lower():
            return key
    for keyword, key in CATEGORY_KEYWORDS:
        if keyword in lowered:
            return key
    return 'tiles_vitrified'


def _sanitize_filename(name: str, fallback_ext: str = '.jpg') -> str:
    base = re.sub(r'[^a-zA-Z0-9._-]+', '_', Path(name).name).strip('._')
    if not base:
        base = 'material_image'
    stem, ext = os.path.splitext(base)
    if ext.lower() not in ('.jpg', '.jpeg', '.png', '.webp', '.gif'):
        ext = fallback_ext
    return f"{stem}{ext.lower()}"


def _validate_image_bytes(raw_bytes: bytes) -> str | None:
    """Validate image bytes using Pillow and return normalized extension if valid."""
    if not raw_bytes or len(raw_bytes) > MAX_IMAGE_BYTES:
        return None
    from PIL import Image
    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            img.verify()
            fmt = (img.format or 'JPEG').lower()
        return '.jpg' if fmt == 'jpeg' else f'.{fmt}'
    except Exception:
        return None


def _build_zip_index(images_zip_file) -> dict[str, tuple[zipfile.ZipFile, str]]:
    """Index images inside an uploaded ZIP file by relative path and lowercase basename."""
    index = {}
    if not images_zip_file:
        return index
    images_zip_file.seek(0)
    zf = zipfile.ZipFile(images_zip_file)
    for member in zf.namelist():
        if member.endswith('/') or '__MACOSX' in member:
            continue
        posix_path = PurePosixPath(member)
        if posix_path.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp', '.gif'):
            continue
        index[member.lower()] = (zf, member)
        index[posix_path.name.lower()] = (zf, member)
    return index


def _extract_embedded_images(worksheet) -> dict[int, tuple[bytes, str]]:
    """Map 1-based Excel row numbers to (bytes, ext) for images anchored over cells."""
    row_images = {}
    for img in getattr(worksheet, '_images', []):
        anchor = getattr(img, 'anchor', None)
        from_cell = getattr(anchor, '_from', None)
        if from_cell is None:
            continue
        row_num = from_cell.row + 1
        try:
            raw_bytes = img._data()
            ext = f".{(getattr(img, 'format', None) or 'png').lower()}"
            row_images[row_num] = (raw_bytes, ext)
        except Exception:
            continue
    return row_images


def _fetch_image_for_row(row_data: dict, row_num: int, embedded_images: dict, images_dir: Path | None, zip_index: dict):
    """Return (filename, raw_bytes) for a row if an image source exists, else (None, None)."""
    raw_ref = (
        row_data.get('image_url')
        or row_data.get('image_path')
        or row_data.get('image_file')
        or row_data.get('image')
        or ''
    )
    ref = str(raw_ref).strip()

    if ref.lower().startswith(('http://', 'https://')):
        import requests
        resp = requests.get(
            ref,
            timeout=15,
            headers={'User-Agent': 'DesignNest-MaterialImporter/1.0'}
        )
        resp.raise_for_status()
        ext = _validate_image_bytes(resp.content)
        if not ext:
            raise ValueError(f"Downloaded URL is not a valid image (max 10 MB): {ref}")
        url_name = ref.split('?')[0].rstrip('/').split('/')[-1] or f"row_{row_num}{ext}"
        return _sanitize_filename(url_name, ext), resp.content

    if ref:
        # 1. Match inside uploaded ZIP archive if provided
        zip_key = ref.replace('\\', '/').lower()
        base_key = Path(ref).name.lower()
        if zip_key in zip_index or base_key in zip_index:
            zf, member = zip_index.get(zip_key) or zip_index[base_key]
            raw_bytes = zf.read(member)
            ext = _validate_image_bytes(raw_bytes)
            if not ext:
                raise ValueError(f"ZIP entry '{member}' is not a valid image.")
            return _sanitize_filename(member, ext), raw_bytes

        # 2. Match local disk path or filename inside images_dir / media/materials
        candidate_paths = []
        ref_path = Path(ref)
        if ref_path.is_absolute():
            candidate_paths.append(ref_path)
        if images_dir:
            candidate_paths.append(images_dir / ref_path)
            candidate_paths.append(images_dir / ref_path.name)
        media_materials = Path(settings.MEDIA_ROOT) / 'materials'
        candidate_paths.append(media_materials / ref_path.name)
        candidate_paths.append(Path(settings.MEDIA_ROOT) / ref_path)

        for candidate in candidate_paths:
            if candidate.is_file():
                raw_bytes = candidate.read_bytes()
                ext = _validate_image_bytes(raw_bytes)
                if not ext:
                    raise ValueError(f"Local file '{candidate}' is not a valid image.")
                return _sanitize_filename(candidate.name, ext), raw_bytes

        raise FileNotFoundError(f"Image file '{ref}' not found in uploaded ZIP, images folder, or media/materials.")

    # 3. Fallback to image anchored directly inside the Excel worksheet row
    if row_num in embedded_images:
        raw_bytes, hint_ext = embedded_images[row_num]
        ext = _validate_image_bytes(raw_bytes) or hint_ext
        return _sanitize_filename(f"excel_row_{row_num}{ext}", ext), raw_bytes

    return None, None


def _has_value(row_data: dict, key: str) -> bool:
    val = row_data.get(key)
    return val is not None and str(val).strip() != ''


def _save_material_row(row_data: dict, row_num: int, embedded_images: dict, images_dir: Path | None, zip_index: dict) -> tuple[bool, bool, bool]:
    """Create or update one Material (and optional SupplierOffer). Returns (created, image_attached, offer_saved)."""
    name = str(row_data.get('name') or '').strip()
    if not name:
        raise ValueError("Missing required 'name' column value.")

    raw_code = row_data.get('product_code')
    product_code = str(raw_code).strip() if raw_code not in (None, '') else None

    with transaction.atomic():
        existing = Material.objects.filter(product_code=product_code).first() if product_code else None
        if not existing:
            existing = Material.objects.filter(name__iexact=name).first()

        if existing:
            existing.name = name
            if product_code and not existing.product_code:
                existing.product_code = product_code
            if _has_value(row_data, 'category'):
                existing.category = _resolve_category(row_data.get('category'))
            if _has_value(row_data, 'brand'):
                existing.brand = str(row_data.get('brand')).strip()
            if _has_value(row_data, 'dimensions'):
                existing.dimensions = str(row_data.get('dimensions')).strip()
            if _has_value(row_data, 'finish'):
                existing.finish = str(row_data.get('finish')).strip()
            if _has_value(row_data, 'unit'):
                existing.unit = str(row_data.get('unit')).strip()
            if _has_value(row_data, 'unit_price'):
                existing.unit_price = _parse_decimal(row_data.get('unit_price'), existing.unit_price)
            if _has_value(row_data, 'description'):
                existing.description = str(row_data.get('description')).strip()
            if _has_value(row_data, 'is_active'):
                existing.is_active = _parse_bool(row_data.get('is_active'), existing.is_active)
            existing.save()
            material, created = existing, False
        else:
            material = Material.objects.create(
                product_code=product_code,
                name=name,
                category=_resolve_category(row_data.get('category')),
                brand=str(row_data.get('brand') or '').strip(),
                dimensions=str(row_data.get('dimensions') or '').strip(),
                finish=str(row_data.get('finish') or '').strip(),
                unit=str(row_data.get('unit') or 'sq.ft').strip() or 'sq.ft',
                unit_price=_parse_decimal(row_data.get('unit_price'), Decimal('0.00')),
                description=str(row_data.get('description') or '').strip(),
                is_active=_parse_bool(row_data.get('is_active'), True),
            )
            created = True

        img_name, img_bytes = _fetch_image_for_row(row_data, row_num, embedded_images, images_dir, zip_index)
        image_attached = False
        if img_name and img_bytes:
            material.image.save(img_name, ContentFile(img_bytes), save=True)
            image_attached = True

        offer_saved = False
        supplier_name = str(row_data.get('supplier_name') or '').strip()
        if supplier_name:
            raw_store = str(row_data.get('store_type') or 'specialist').strip().lower()
            store_type = 'marketplace' if 'market' in raw_store else 'specialist'
            supplier, _ = Supplier.objects.get_or_create(
                name=supplier_name,
                defaults={'store_type': store_type}
            )
            offer_price = _parse_decimal(row_data.get('offer_price'), material.unit_price)
            existing_offer = SupplierOffer.objects.filter(material=material, supplier=supplier).first()
            if existing_offer and existing_offer.price != offer_price:
                SupplierPriceHistory.objects.create(
                    offer=existing_offer,
                    old_price=existing_offer.price,
                    new_price=offer_price
                )
            SupplierOffer.objects.update_or_create(
                material=material,
                supplier=supplier,
                defaults={
                    'price': offer_price,
                    'unit': material.unit,
                    'moq': _parse_int(row_data.get('moq'), 1),
                    'gst_included': _parse_bool(row_data.get('gst_included'), True),
                    'delivery_charge': _parse_decimal(row_data.get('delivery_charge'), Decimal('0.00')),
                    'availability': str(row_data.get('availability') or 'In Stock').strip() or 'In Stock',
                    'serviceable_pincodes': str(row_data.get('serviceable_pincodes') or '*').strip() or '*',
                    'product_url': str(row_data.get('product_url') or '').strip(),
                    'price_source': 'Excel Bulk Import',
                    'is_active': True,
                }
            )
            offer_saved = True

    return created, image_attached, offer_saved


def import_materials_from_excel(excel_file, images_dir: str | Path | None = None, images_zip_file=None) -> dict:
    """
    Parse an .xlsx file and import/update Material records, images, and optional SupplierOffers.
    Returns summary dict with counts and per-row error details.
    """
    try:
        import openpyxl
    except ImportError as exc:
        raise ImportError("openpyxl is required for Excel import. Install it with: python -m pip install openpyxl") from exc

    wb = openpyxl.load_workbook(excel_file, data_only=True)
    ws = wb.active

    rows_iter = ws.iter_rows(values_only=True)
    header_row = next(rows_iter, None)
    if not header_row:
        return {'created': 0, 'updated': 0, 'images_attached': 0, 'offers_saved': 0, 'errors': ['The Excel sheet is empty.']}

    headers = [_normalize_header(h) for h in header_row]
    if 'name' not in headers:
        return {
            'created': 0,
            'updated': 0,
            'images_attached': 0,
            'offers_saved': 0,
            'errors': ["Missing required column header 'name' (or 'material_name') in row 1."]
        }

    embedded_images = _extract_embedded_images(ws)
    images_dir_path = Path(images_dir) if images_dir else None
    zip_index = _build_zip_index(images_zip_file)

    summary = {'created': 0, 'updated': 0, 'images_attached': 0, 'offers_saved': 0, 'errors': []}

    try:
        for row_num, values in enumerate(rows_iter, start=2):
            if not values or all(v is None or str(v).strip() == '' for v in values):
                if row_num not in embedded_images:
                    continue
            row_data = {headers[i]: values[i] for i in range(min(len(headers), len(values))) if headers[i]}
            try:
                created, img_ok, offer_ok = _save_material_row(row_data, row_num, embedded_images, images_dir_path, zip_index)
                if created:
                    summary['created'] += 1
                else:
                    summary['updated'] += 1
                if img_ok:
                    summary['images_attached'] += 1
                if offer_ok:
                    summary['offers_saved'] += 1
            except Exception as row_exc:
                summary['errors'].append(f"Row {row_num}: {row_exc}")
    finally:
        for zf in {id(z): z for z, _ in zip_index.values()}.values():
            zf.close()

    return summary


def build_materials_excel_workbook() -> BytesIO:
    """Generate a ready-to-edit .xlsx template containing current materials (or sample rows) and category reference."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Materials"

    columns = [
        'product_code', 'name', 'category', 'brand', 'dimensions',
        'finish', 'unit', 'unit_price', 'description',
        'image_url_or_file', 'supplier_name', 'store_type', 'offer_price', 'moq'
    ]
    ws.append(columns)

    header_fill = PatternFill(start_color="A9684D", end_color="A9684D", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    existing = Material.objects.prefetch_related('offers__supplier').order_by('id')
    if existing.exists():
        for mat in existing:
            first_offer = next(iter(mat.offers.all()), None)
            ws.append([
                mat.product_code or '',
                mat.name,
                mat.category,
                mat.brand,
                mat.dimensions,
                mat.finish,
                mat.unit,
                float(mat.unit_price),
                mat.description,
                Path(mat.image.name).name if mat.image else '',
                first_offer.supplier.name if first_offer else '',
                first_offer.supplier.store_type if first_offer else '',
                float(first_offer.price) if first_offer else '',
                first_offer.moq if first_offer else '',
            ])
    else:
        ws.append([
            'KJ-STAT-8016',
            'Statuario Gold Glazed Vitrified Tile',
            'tiles_vitrified',
            'Kajaria Eternity',
            '800x1600 mm',
            'Polished Glossy',
            'sq.ft',
            125.00,
            'Luxurious Italian white marble veins with champagne gold accents.',
            'statuario_gold.jpg',
            'Kajaria Studio Elite',
            'specialist',
            120.00,
            50,
        ])

    for col in ws.columns:
        max_len = max(len(str(c.value or '')) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 14), 42)

    ref_ws = wb.create_sheet(title="Valid Categories")
    ref_ws.append(['category_key', 'display_name'])
    for cell in ref_ws[1]:
        cell.fill = header_fill
        cell.font = header_font
    for key, label in Material.CATEGORY_CHOICES:
        ref_ws.append([key, label])
    ref_ws.column_dimensions['A'].width = 22
    ref_ws.column_dimensions['B'].width = 36

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output
