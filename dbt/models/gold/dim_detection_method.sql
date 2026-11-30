with visual as (
    select distinct silver_output->'model'->>'version' as model_version,
           silver_output->'model'->>'name' as model_name,
           (silver_output->'model'->>'confidence_threshold')::numeric(4,3) as confidence_threshold,
           processed_at
    from {{ source('bronze', 'visual_batches') }}
    where batch_id like '{{ var("mode") }}\_%'
), grouped as (
    select model_version, model_name, confidence_threshold, min(processed_at) as first_at,
           max(processed_at) as last_at from visual group by 1,2,3
), ordered as (
    select *, row_number() over (order by last_at desc, model_version desc) as rn from grouped
)
select md5(method_name || '|' || model_version) as method_key, method_name, model_name,
       model_version, confidence_threshold, valid_from, valid_to, is_current
from {{ ref('detection_methods') }}
union all
select md5('visual_rfdetr|' || model_version || '-presence3s-v1'), 'visual_rfdetr', model_name,
       model_version || '-presence3s-v1',
       confidence_threshold, first_at::date, null::date, rn = 1
from ordered
