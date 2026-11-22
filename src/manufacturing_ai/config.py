"""Dataset contracts and pipeline configuration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


OEE_COLUMNS = (
    "shiftDate",
    "OEE",
    "Availability",
    "Performance",
    "Quality",
    "Sumof goodProductionTimeSec",
    "Sum of slowProductionTimeSec",
    "Sumof plannedTime",
    "Sumof idealProductionQuantity",
    "Sum of plannedStopsTimeSec",
    "Sum of unplannedStopsTimeSec",
    "Sum of goodQty",
    "Sum of totalQty",
)

OEE_AFTER_COLUMNS = (
    "shiftDate",
    "OEE",
    "Availability",
    "Performance",
    "Quality",
    "Sum of goodProdction",
    "Sum of slowProduction",
    "Sum of plannedTime",
    "Sum of idealQty",
    "Sum of plannedStopsTimeSec",
    "Sum of unplannedStopsTimeSec",
    "Sum of goodQty",
    "Sum of totalQty",
)

DOWNTIME_COLUMNS = (
    "Date",
    "Productcode",
    "StopGroup",
    "Stop",
    "StopType",
    "StopLocation",
    "ExtraText",
    "StopStartTime",
    "StopEndTime",
    "StopDuration(min)",
)

DOWNTIME_AFTER_COLUMNS = (
    "Date",
    "Product code",
    "Stop group",
    "Stop",
    "Stop type",
    "Stop Location",
    "Extra text",
    "Stop start time",
    "Stop end time",
    "Stop duration (min) (TTR)",
)

OEE_RENAME = {
    "shiftDate": "shift_date",
    "OEE": "oee",
    "Availability": "availability",
    "Performance": "performance",
    "Quality": "quality",
    "Sumof goodProductionTimeSec": "good_production_time_seconds",
    "Sum of slowProductionTimeSec": "slow_production_time_seconds",
    "Sumof plannedTime": "planned_time_seconds",
    "Sumof idealProductionQuantity": "ideal_production_quantity",
    "Sum of plannedStopsTimeSec": "planned_stop_seconds",
    "Sum of unplannedStopsTimeSec": "unplanned_stop_seconds",
    "Sum of goodQty": "good_quantity",
    "Sum of totalQty": "total_quantity",
    "Sum of goodProdction": "good_production_time_seconds",
    "Sum of slowProduction": "slow_production_time_seconds",
    "Sum of plannedTime": "planned_time_seconds",
    "Sum of idealQty": "ideal_production_quantity",
}

DOWNTIME_RENAME = {
    "Date": "event_date",
    "Productcode": "product_code",
    "StopGroup": "stop_group",
    "Stop": "stop_reason",
    "StopType": "stop_type",
    "StopLocation": "stop_location",
    "ExtraText": "operator_comment",
    "StopStartTime": "stop_start_time",
    "StopEndTime": "stop_end_time",
    "StopDuration(min)": "stop_duration_minutes",
    "Product code": "product_code",
    "Stop group": "stop_group",
    "Stop type": "stop_type",
    "Stop Location": "stop_location",
    "Extra text": "operator_comment",
    "Stop start time": "stop_start_time",
    "Stop end time": "stop_end_time",
    "Stop duration (min) (TTR)": "stop_duration_minutes",
}


@dataclass(frozen=True)
class DatasetSpec:
    filename: str
    kind: str
    period: str
    expected_columns: tuple[str, ...]


DATASETS = (
    DatasetSpec("OEEdataset.csv", "oee", "before_lss", OEE_COLUMNS),
    DatasetSpec("OEEdataset_afterLSS.csv", "oee", "after_lss", OEE_AFTER_COLUMNS),
    DatasetSpec("DowntimeDataset.csv", "downtime", "before_lss", DOWNTIME_COLUMNS),
    DatasetSpec(
        "DowntimeDataset_afterLSS.csv",
        "downtime",
        "after_lss",
        DOWNTIME_AFTER_COLUMNS,
    ),
)


@dataclass(frozen=True)
class PipelinePaths:
    raw_dir: Path
    database_path: Path
    report_path: Path

