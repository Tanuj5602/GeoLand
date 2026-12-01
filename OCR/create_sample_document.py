
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

# =====================================
# 1. CREATE PROJECT PATH
# =====================================

PROJECT_ROOT = Path(__file__).resolve().parent

OUTPUT_FOLDER = PROJECT_ROOT / "sample_documents"
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_FOLDER / "sample_land_document.png"

# =====================================
# 2. CREATE DOCUMENT IMAGE
# =====================================

image = Image.new(
    "RGB",
    (1400, 1000),
    "white"
)

draw = ImageDraw.Draw(image)

# Load readable Windows font
font_path = "C:/Windows/Fonts/arial.ttf"
bold_font_path = "C:/Windows/Fonts/arialbd.ttf"

try:
    title_font = ImageFont.truetype(bold_font_path, 38)
    heading_font = ImageFont.truetype(bold_font_path, 27)
    body_font = ImageFont.truetype(font_path, 25)
except OSError:
    title_font = ImageFont.load_default()
    heading_font = ImageFont.load_default()
    body_font = ImageFont.load_default()

# =====================================
# 3. DOCUMENT CONTENT
# =====================================

draw.rectangle(
    (35, 35, 1365, 965),
    outline="black",
    width=4
)

draw.text(
    (300, 65),
    "LAND REGISTRATION RECORD",
    fill="black",
    font=title_font
)

draw.line(
    (80, 135, 1320, 135),
    fill="black",
    width=3
)

draw.text(
    (90, 175),
    "SAMPLE DOCUMENT - FOR GEOLAND TESTING ONLY",
    fill="red",
    font=heading_font
)

document_fields = [
    ("Registration Number:", "REG20261001"),
    ("Owner Name:", "Sample Test Owner"),
    ("Survey Number:", "SURVEY_1001"),
    ("Village Name:", "Pune Sample Village"),
    ("Land Area:", "1500.00 square metres"),
    ("Registration Date:", "19 November 2026"),
    ("Parcel ID:", "PARCEL_001"),
    ("Document Type:", "Land Ownership Record"),
]

y_position = 270

for label, value in document_fields:

    draw.text(
        (110, y_position),
        label,
        fill="black",
        font=heading_font
    )

    draw.text(
        (520, y_position),
        value,
        fill="black",
        font=body_font
    )

    y_position += 75

draw.line(
    (90, 850, 1310, 850),
    fill="black",
    width=2
)

draw.text(
    (110, 875),
    "This is a fictional sample document.",
    fill="black",
    font=body_font
)

# =====================================
# 4. SAVE IMAGE
# =====================================

image.save(OUTPUT_FILE)

print("Sample land document created successfully!")
print("Saved at:", OUTPUT_FILE)
