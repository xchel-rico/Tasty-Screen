-- dim_detection_method, SCD Type 2 (W2): one row per method version, kept in the
-- seed detection_methods.csv. A new dictionary or detector version is a new row;
-- the old row gets is_current = false and a valid_to date.
select
    md5(method_name || '|' || model_version)   as method_key,
    method_name,
    model_name,
    model_version,
    confidence_threshold,
    valid_from,
    valid_to,
    is_current
from {{ ref('detection_methods') }}
