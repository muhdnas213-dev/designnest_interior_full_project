from django.core.management.base import BaseCommand, CommandError
from mainapp.services.material_import_service import import_materials_from_excel


class Command(BaseCommand):
    help = 'Import or update materials and their images from an Excel (.xlsx) spreadsheet.'

    def add_arguments(self, parser):
        parser.add_argument('excel_path', type=str, help='Path to the .xlsx spreadsheet')
        parser.add_argument('--images-dir', type=str, default=None, help='Optional directory containing product image files')

    def handle(self, *args, **options):
        excel_path = options['excel_path']
        images_dir = options['images_dir']

        try:
            with open(excel_path, 'rb') as fh:
                summary = import_materials_from_excel(fh, images_dir=images_dir)
        except FileNotFoundError as exc:
            raise CommandError(f"Excel file not found: {excel_path}") from exc
        except Exception as exc:
            raise CommandError(f"Failed to import Excel file: {exc}") from exc

        self.stdout.write(self.style.SUCCESS(
            f"Import complete: {summary['created']} created, {summary['updated']} updated, "
            f"{summary['images_attached']} images attached, {summary['offers_saved']} supplier offers saved."
        ))
        for err in summary['errors']:
            self.stdout.write(self.style.WARNING(err))
