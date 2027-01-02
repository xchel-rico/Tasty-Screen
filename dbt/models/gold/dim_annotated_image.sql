-- A dataset image, including images with no annotations.
select image_id, dataset_id, split, filename, image_sha256, width, height
from {{ source('bronze', 'annotated_images') }}
