-- =====================================================================
-- Food in Movies — demo queries for the business questions Q1–Q7.
-- Visual queries keep only the current detector version (is_current).
-- =====================================================================

-- The star schema is built by dbt in the gold schema.
SET search_path TO gold;

-- Q1. Which food categories are shown on screen most often?
SELECT c.food_category, SUM(r.occurrence_count) AS appearances
FROM fact_food_reference r
JOIN dim_food_category c    ON c.food_category_key = r.food_category_key
JOIN dim_detection_method d ON d.method_key        = r.method_key
WHERE r.reference_type = 'VISUAL' AND d.is_current
GROUP BY c.food_category
ORDER BY appearances DESC;

-- Q2. Which foods are mentioned most often in dialogue?
SELECT f.canonical_food_name, SUM(r.occurrence_count) AS mentions
FROM fact_food_reference r
JOIN dim_food f ON f.food_key = r.food_key
WHERE r.reference_type = 'MENTION'
GROUP BY f.canonical_food_name
ORDER BY mentions DESC
LIMIT 20;

-- Q3. In which scenes is the same food both mentioned and shown?
-- Compared by category: "beer" in the dialogue and an alcoholic drink on screen match.
SELECT m.movie_title, s.clip_title, c.food_category,
       STRING_AGG(DISTINCT f.canonical_food_name, ', ') AS foods_mentioned
FROM fact_food_reference r
JOIN dim_movie m            ON m.movie_key         = r.movie_key
JOIN dim_scene s            ON s.scene_key         = r.scene_key
JOIN dim_food_category c    ON c.food_category_key = r.food_category_key
LEFT JOIN dim_food f        ON f.food_key          = r.food_key
JOIN dim_detection_method d ON d.method_key        = r.method_key
WHERE r.reference_type IN ('MENTION', 'VISUAL') AND d.is_current
GROUP BY m.movie_title, s.clip_title, c.food_category
HAVING COUNT(DISTINCT r.reference_type) = 2;

-- Q4. Which genres have the highest food reference rate per 100 scenes?
WITH scenes AS (
    SELECT m.genre, COUNT(*) AS n_scenes
    FROM dim_scene s
    JOIN dim_movie m ON m.movie_key = s.movie_key
    GROUP BY m.genre
),
refs AS (
    SELECT m.genre, COUNT(*) AS n_refs
    FROM fact_food_reference r
    JOIN dim_movie m            ON m.movie_key  = r.movie_key
    JOIN dim_detection_method d ON d.method_key = r.method_key
    WHERE d.is_current
    GROUP BY m.genre
)
-- A few CinePile movies have no genre in the source; they are shown as 'Unknown'.
SELECT COALESCE(s.genre, 'Unknown') AS genre,
       ROUND(100.0 * COALESCE(r.n_refs, 0) / s.n_scenes, 1) AS refs_per_100_scenes
FROM scenes s
LEFT JOIN refs r ON r.genre IS NOT DISTINCT FROM s.genre
ORDER BY refs_per_100_scenes DESC;

-- Q5. Which food categories appear across the widest range of genres?
SELECT c.food_category, COUNT(DISTINCT m.genre) AS n_genres
FROM fact_food_reference r
JOIN dim_food_category c ON c.food_category_key = r.food_category_key
JOIN dim_movie m         ON m.movie_key         = r.movie_key
GROUP BY c.food_category
ORDER BY n_genres DESC, c.food_category;

-- Q6. Which movies feature the highest number of food references?
-- distinct_categories also counts VISUAL facts; distinct_foods does not.
SELECT m.movie_title,
       m.release_year,
       m.genre,
       SUM(r.occurrence_count)                       AS food_references,
       COUNT(DISTINCT r.food_key)                    AS distinct_foods,
       COUNT(DISTINCT r.food_category_key)           AS distinct_categories,
       COUNT(DISTINCT r.scene_key)                   AS scenes_with_food
FROM fact_food_reference r
JOIN dim_movie m            ON m.movie_key  = r.movie_key
JOIN dim_detection_method d ON d.method_key = r.method_key
WHERE d.is_current
GROUP BY m.movie_key, m.movie_title, m.release_year, m.genre
ORDER BY food_references DESC
LIMIT 10;

-- Q7. Are beverages shown more often than solid food?
SELECT CASE WHEN c.is_beverage THEN 'beverage' ELSE 'solid food' END AS kind,
       SUM(r.occurrence_count) AS appearances
FROM fact_food_reference r
JOIN dim_food_category c    ON c.food_category_key = r.food_category_key
JOIN dim_detection_method d ON d.method_key        = r.method_key
WHERE r.reference_type = 'VISUAL' AND d.is_current
GROUP BY 1
ORDER BY appearances DESC;
