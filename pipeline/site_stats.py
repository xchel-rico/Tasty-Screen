"""Answers to the business questions Q1-Q7, read from gold, for stats.json.

The queries are the ones in sql/03_business_queries.sql. Only the column names
change, to match what the /research page of the website reads.
"""

STATS = {
    'food_categories': 'SELECT COUNT(*) FROM gold.dim_food_category',
    'scenes_analysed': 'SELECT COUNT(*) FROM gold.dim_scene',
    'movies_analysed': 'SELECT COUNT(*) FROM gold.dim_movie',
    'frames_analysed': 'SELECT COUNT(*) FROM gold.frame',
    # frames with at least one box of the current detector, the ones on the website
    'annotated_frames': 'SELECT COUNT(DISTINCT frame_id) FROM gold.web_category_frames',
    'mentions_found': """SELECT COALESCE(SUM(occurrence_count), 0) FROM gold.fact_food_reference
                         WHERE reference_type = 'MENTION'""",
    'described_found': """SELECT COALESCE(SUM(occurrence_count), 0) FROM gold.fact_food_reference
                          WHERE reference_type = 'DESCRIBED'""",
}

ANSWERS = {
    # Q1. Which food categories are shown on screen most often?
    'q1': """
        SELECT c.food_category AS category, SUM(r.occurrence_count)::int AS appearances
        FROM gold.fact_food_reference r
        JOIN gold.dim_food_category c    ON c.food_category_key = r.food_category_key
        JOIN gold.dim_detection_method d ON d.method_key        = r.method_key
        WHERE r.reference_type = 'VISUAL' AND d.is_current
        GROUP BY c.food_category
        ORDER BY appearances DESC, category""",
    # Q2. Which foods are mentioned most often in dialogue?
    'q2': """
        SELECT f.canonical_food_name AS food, SUM(r.occurrence_count)::int AS mentions
        FROM gold.fact_food_reference r
        JOIN gold.dim_food f ON f.food_key = r.food_key
        WHERE r.reference_type = 'MENTION'
        GROUP BY f.canonical_food_name
        ORDER BY mentions DESC, food
        LIMIT 20""",
    # Q3. In which scenes is the same food both mentioned and shown? (by category)
    'q3': """
        SELECT m.movie_title AS movie, s.clip_title, c.food_category AS category,
               ARRAY_REMOVE(ARRAY_AGG(DISTINCT f.canonical_food_name), NULL) AS foods_mentioned
        FROM gold.fact_food_reference r
        JOIN gold.dim_movie m            ON m.movie_key         = r.movie_key
        JOIN gold.dim_scene s            ON s.scene_key         = r.scene_key
        JOIN gold.dim_food_category c    ON c.food_category_key = r.food_category_key
        LEFT JOIN gold.dim_food f        ON f.food_key          = r.food_key
        JOIN gold.dim_detection_method d ON d.method_key        = r.method_key
        WHERE r.reference_type IN ('MENTION', 'VISUAL') AND d.is_current
        GROUP BY m.movie_title, s.clip_title, c.food_category
        HAVING COUNT(DISTINCT r.reference_type) = 2
        ORDER BY movie, s.clip_title, category""",
    # Q4. Which genres have the highest food reference rate per 100 scenes?
    'q4': """
        WITH scenes AS (
            SELECT m.genre, COUNT(*) AS n_scenes
            FROM gold.dim_scene s
            JOIN gold.dim_movie m ON m.movie_key = s.movie_key
            GROUP BY m.genre
        ),
        refs AS (
            SELECT m.genre, COUNT(*) AS n_refs
            FROM gold.fact_food_reference r
            JOIN gold.dim_movie m            ON m.movie_key  = r.movie_key
            JOIN gold.dim_detection_method d ON d.method_key = r.method_key
            WHERE d.is_current
            GROUP BY m.genre
        )
        SELECT COALESCE(s.genre, 'Unknown') AS genre,
               s.n_scenes::int AS scenes,
               COALESCE(r.n_refs, 0)::int AS "references",
               ROUND(100.0 * COALESCE(r.n_refs, 0) / s.n_scenes, 1)::float AS refs_per_100_scenes
        FROM scenes s
        LEFT JOIN refs r ON r.genre IS NOT DISTINCT FROM s.genre
        ORDER BY refs_per_100_scenes DESC, genre""",
    # Q5. Which food categories appear across the widest range of genres?
    'q5': """
        SELECT c.food_category AS category,
               COALESCE(ARRAY_AGG(DISTINCT m.genre ORDER BY m.genre)
                        FILTER (WHERE m.genre IS NOT NULL), '{}') AS genres
        FROM gold.fact_food_reference r
        JOIN gold.dim_food_category c ON c.food_category_key = r.food_category_key
        JOIN gold.dim_movie m         ON m.movie_key         = r.movie_key
        GROUP BY c.food_category
        ORDER BY COUNT(DISTINCT m.genre) DESC, category""",
    # Q6. Which movies feature the highest number of food references?
    'q6': """
        SELECT m.movie_title AS movie, m.release_year AS year, m.genre,
               SUM(r.occurrence_count)::int             AS "references",
               COUNT(DISTINCT r.food_key)::int          AS foods,
               COUNT(DISTINCT r.food_category_key)::int AS categories,
               COUNT(DISTINCT r.scene_key)::int         AS scenes
        FROM gold.fact_food_reference r
        JOIN gold.dim_movie m            ON m.movie_key  = r.movie_key
        JOIN gold.dim_detection_method d ON d.method_key = r.method_key
        WHERE d.is_current
        GROUP BY m.movie_key, m.movie_title, m.release_year, m.genre
        ORDER BY "references" DESC, movie
        LIMIT 10""",
    # Q7. Are beverages shown more often than solid food?
    'q7': """
        SELECT CASE WHEN c.is_beverage THEN 'beverage' ELSE 'solid food' END AS kind,
               SUM(r.occurrence_count)::int AS appearances
        FROM gold.fact_food_reference r
        JOIN gold.dim_food_category c    ON c.food_category_key = r.food_category_key
        JOIN gold.dim_detection_method d ON d.method_key        = r.method_key
        WHERE r.reference_type = 'VISUAL' AND d.is_current
        GROUP BY 1
        ORDER BY appearances DESC""",
}


def load_stats(conn):
    """Returns the 'stats' and 'answers' parts of stats.json."""
    stats = {name: int(conn.execute(sql).fetchone()[0]) for name, sql in STATS.items()}
    answers = {}
    for name, sql in ANSWERS.items():
        cur = conn.execute(sql)
        columns = [c.name for c in cur.description]
        answers[name] = [dict(zip(columns, row)) for row in cur.fetchall()]
    return stats, answers
