BEGIN;

CREATE TABLE IF NOT EXISTS mateat_mock.recipe_english_titles (
    recipe_id text PRIMARY KEY REFERENCES mateat_mock.recipes(recipe_id) ON DELETE CASCADE,
    source_title text NOT NULL CHECK (length(trim(source_title)) > 0),
    english_title text NOT NULL CHECK (
        length(trim(english_title)) BETWEEN 1 AND 400 AND english_title !~ '[가-힣]'
    )
);

ALTER TABLE mateat_mock.recipe_english_titles ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.recipe_english_titles FROM PUBLIC, anon, authenticated;
GRANT SELECT ON mateat_mock.recipe_english_titles TO anon;
DROP POLICY IF EXISTS readable_recipe_titles ON mateat_mock.recipe_english_titles;
CREATE POLICY readable_recipe_titles ON mateat_mock.recipe_english_titles
    FOR SELECT TO anon
    USING (EXISTS (
        SELECT 1 FROM mateat_mock.recipes r
        WHERE r.recipe_id = recipe_english_titles.recipe_id
    ));

COMMIT;
