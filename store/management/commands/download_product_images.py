import csv
import re
import time
from pathlib import Path
from io import BytesIO

import requests
from PIL import Image, UnidentifiedImageError

from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile

from store.models import Product


class Command(BaseCommand):
    help = "Download product images from Openverse"

    def handle(self, *args, **options):
        products = Product.objects.filter(
            is_active=True,
            image=''
        )

        total = products.count()

        self.stdout.write(
            self.style.SUCCESS(
                f"Found {total} products without images."
            )
        )

        downloaded = 0
        failed = 0

        attribution_file = Path(
            "product_image_attributions_remaining.csv"
        )

        session = requests.Session()
        session.headers.update({
            "User-Agent": "JayanthisStore/1.0"
        })

        with attribution_file.open(
            "w", newline="", encoding="utf-8"
        ) as csvfile:

            writer = csv.writer(csvfile)

            writer.writerow([
                "Product",
                "Image Title",
                "Creator",
                "License",
                "License URL",
                "Original Source"
            ])

            for product in products:
                self.stdout.write(
                    f"\nSearching: {product.name}"
                )

                try:
                    response = None

                    for attempt in range(3):
                        try:
                            response = session.get(
                                "https://api.openverse.org/v1/images/",
                                params={
                                    "q": product.name,
                                    "page_size": 10,
                                    "license": "cc0,pdm,by,by-sa"
                                },
                                timeout=30
                            )

                            if response.status_code == 429:
                                wait_time = int(
                                    response.headers.get(
                                        "Retry-After", 10
                                    )
                                )
                                self.stdout.write(
                                    self.style.WARNING(
                                        f"Rate limited. Waiting {wait_time} seconds..."
                                    )
                                )
                                time.sleep(wait_time)
                                continue

                            response.raise_for_status()
                            break

                        except requests.RequestException:
                            if attempt == 2:
                                raise

                            time.sleep(5 * (attempt + 1))

                    if response is None:
                        failed += 1
                        continue

                    results = response.json().get("results", [])

                    if not results:
                        self.stdout.write(
                            self.style.WARNING(
                                "No image results found."
                            )
                        )
                        failed += 1
                        time.sleep(3)
                        continue

                    saved = False

                    for result in results:
                        image_url = (
                            result.get("thumbnail")
                            or result.get("url")
                        )

                        if not image_url:
                            continue

                        try:
                            image_response = session.get(
                                image_url,
                                timeout=30
                            )
                            image_response.raise_for_status()

                            if len(image_response.content) > 8 * 1024 * 1024:
                                continue

                            image = Image.open(
                                BytesIO(image_response.content)
                            )
                            image.verify()

                            image = Image.open(
                                BytesIO(image_response.content)
                            )

                            extension = image.format.lower()

                            if extension not in [
                                "jpeg", "png", "webp"
                            ]:
                                continue

                            extension = (
                                "jpg"
                                if extension == "jpeg"
                                else extension
                            )

                            filename = (
                                re.sub(
                                    r"[^a-zA-Z0-9_-]",
                                    "_",
                                    product.slug
                                )
                                + "."
                                + extension
                            )

                            product.image.save(
                                filename,
                                ContentFile(image_response.content),
                                save=True
                            )

                            writer.writerow([
                                product.name,
                                result.get("title", ""),
                                result.get("creator", ""),
                                result.get("license", ""),
                                result.get("license_url", ""),
                                result.get("foreign_landing_url", "")
                            ])

                            csvfile.flush()

                            downloaded += 1
                            saved = True

                            self.stdout.write(
                                self.style.SUCCESS(
                                    f"Downloaded image for: {product.name}"
                                )
                            )

                            break

                        except (
                            requests.RequestException,
                            UnidentifiedImageError,
                            OSError,
                            ValueError
                        ):
                            continue

                    if not saved:
                        failed += 1
                        self.stdout.write(
                            self.style.WARNING(
                                f"No suitable image found: {product.name}"
                            )
                        )

                except Exception as error:
                    failed += 1
                    self.stdout.write(
                        self.style.ERROR(
                            f"Failed: {product.name} - {error}"
                        )
                    )

                time.sleep(3)

        session.close()

        self.stdout.write("")
        self.stdout.write(
            self.style.SUCCESS(
                f"Completed! Downloaded: {downloaded}, Failed: {failed}"
            )
        )

        self.stdout.write(
            f"Attribution saved in: {attribution_file.resolve()}"
        )