
import argparse
import csv
import json
from pathlib import Path

import comprehend_pii
import replay_comprehend


BASE_DIR = Path(__file__).resolve().parent


def load_config():
    """Load the columns and PII types from config.json."""
    config_path = BASE_DIR / "config.json"

    with open(config_path, encoding="utf-8") as file:
        return json.load(file)


def redact_text(text, client, ignored_types):
    """Detect PII and replace it with placeholders."""
    if not text or not text.strip():
        return text

    # Prevent unrecorded text from silently bypassing Comprehend.
    if hasattr(client, "covers") and not client.covers(text):
        raise ValueError("Text not covered by the offline replay data")

    detectors = comprehend_pii._D

    # Combine pattern-based and Comprehend detections.
    spans = detectors.detect_patterns(text)
    spans += comprehend_pii.comprehend_spans(text, client)

    # Remove ignored types before merging overlapping detections.
    filtered_spans = [
        span for span in spans
        if span[2] not in ignored_types
    ]

    merged_spans = detectors.merge(filtered_spans)
    return detectors.redact(text, merged_spans)


def generalize_location(value):
    """Reduce location precision to one decimal place."""
    if not value or not value.strip():
        return value

    value = value.strip()

    if not value.startswith("POINT(") or not value.endswith(")"):
        raise ValueError(f"Unsupported location format: {value}")

    longitude, latitude = map(float, value[6:-1].split())

    return f"POINT({longitude:.1f} {latitude:.1f})"


def process_csv(input_path, output_path):
    """Read a CSV, redact configured columns, and save a new CSV."""
    config = load_config()
    text_columns = config["text_columns"]
    ignored_types = set(config["ignored_entity_types"])
    drop_columns = set(config.get("drop_columns", []))
    location_columns = config.get("location_columns", [])
    client = replay_comprehend.build()

    input_path = Path(input_path)
    output_path = Path(output_path)

    # Write to a temporary file until all rows are processed.
    temp_path = output_path.with_name(output_path.name + ".tmp")

    row_count = 0

    try:
        with open(input_path, newline="", encoding="utf-8") as source:
            reader = csv.DictReader(source)

            if not reader.fieldnames:
                raise ValueError("Input CSV has no header")

            missing = set(text_columns) - set(reader.fieldnames)
            if missing:
                raise ValueError(f"Missing CSV columns: {sorted(missing)}")

            with open(temp_path, "w", newline="", encoding="utf-8") as target:
                output_columns = [
                    column for column in reader.fieldnames
                    if column not in drop_columns
                ]

                writer = csv.DictWriter(target, fieldnames=output_columns)

                writer.writeheader()

                for row in reader:
                    for column in text_columns:
                        row[column] = redact_text(
                            row[column], client, ignored_types
                        )

                    for column in location_columns:
                        row[column] = generalize_location(row[column])

                    writer.writerow({
                        column: row[column]
                        for column in output_columns
                    })
                    row_count += 1

        temp_path.replace(output_path)

    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    print(f"Processed {row_count} rows.")
    print(f"Redacted CSV saved to: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stage 2 PII redaction")
    parser.add_argument("input_csv")
    parser.add_argument("output_csv")
    args = parser.parse_args()

    process_csv(args.input_csv, args.output_csv)
