import json
import uuid
import zipfile
from pathlib import Path

import pandas as pd
from flask import Blueprint, current_app, jsonify, request, session
from werkzeug.utils import secure_filename

from database.db import get_db


datasets_bp = Blueprint("datasets", __name__, url_prefix="/api/datasets")
ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}


def _read_dataset(path, extension):
    if extension == "csv":
        return pd.read_csv(path)
    return pd.read_excel(path)


@datasets_bp.post("/upload")
def upload():
    file = request.files.get("file")
    if file is None or not file.filename:
        return jsonify({"error": "A CSV or Excel file is required"}), 400
    extension = Path(file.filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Only CSV, XLS, and XLSX files are supported"}), 400
    filename = f"{uuid.uuid4().hex}_{secure_filename(file.filename)}"
    path = Path(current_app.config["UPLOAD_FOLDER"]) / filename
    file.save(path)
    try:
        frame = _read_dataset(path, extension)
        if frame.empty:
            raise ValueError("The dataset is empty")
        if len(frame) > 10000 or len(frame.columns) > 100:
            raise ValueError("Datasets are limited to 10,000 rows and 100 columns")
        numeric = frame.apply(pd.to_numeric, errors="coerce")
        missing = frame.isna().sum()
        invalid = (numeric.isna() & frame.notna()).sum()
        outliers = {}
        for column in numeric.columns:
            values = numeric[column].dropna()
            if len(values) >= 4:
                q1, q3 = values.quantile([0.25, 0.75])
                iqr = q3 - q1
                outliers[column] = int(((values < q1 - 1.5 * iqr) | (values > q3 + 1.5 * iqr)).sum())
        metadata = {
            "filename": secure_filename(file.filename),
            "stored_filename": filename,
            "rows": len(frame),
            "columns": list(frame.columns),
            "missing_values": {key: int(value) for key, value in missing.items()},
            "invalid_numeric_values": {key: int(value) for key, value in invalid.items()},
            "outlier_counts": outliers,
        }
        get_db().execute(
            "INSERT INTO datasets (user_id, name, source_type, metadata_json) VALUES (?, ?, ?, ?)",
            (session.get("user_id"), secure_filename(file.filename), extension, json.dumps(metadata)),
        )
        get_db().commit()
        preview = frame.head(10).where(frame.notna(), None).to_dict(orient="records")
        return jsonify({"metadata": metadata, "preview": preview})
    except (ValueError, pd.errors.ParserError, OSError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        path.unlink(missing_ok=True)
        return jsonify({"error": f"Could not process dataset: {exc}"}), 400
