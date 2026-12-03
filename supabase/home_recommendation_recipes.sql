-- Run as one transaction. The trigger and initial rows become visible together.
CREATE SCHEMA IF NOT EXISTS mateat_recommendation_private;
REVOKE ALL ON SCHEMA mateat_recommendation_private FROM PUBLIC, anon, authenticated;

CREATE TABLE mateat_mock.home_recommendation_recipes (
    recipe_id text PRIMARY KEY REFERENCES mateat_mock.recipes(recipe_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    recipe jsonb NOT NULL
);

ALTER TABLE mateat_mock.home_recommendation_recipes ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE mateat_mock.home_recommendation_recipes FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE mateat_mock.home_recommendation_recipes TO anon, authenticated;
CREATE POLICY read_visible_recipes ON mateat_mock.home_recommendation_recipes
    FOR SELECT TO anon, authenticated USING (
        EXISTS (SELECT 1 FROM mateat_mock.recipes AS original
                WHERE original.recipe_id = home_recommendation_recipes.recipe_id)
    );

CREATE FUNCTION mateat_recommendation_private.home_recipe(original jsonb)
RETURNS jsonb LANGUAGE sql IMMUTABLE STRICT SET search_path = '' AS $$
    SELECT jsonb_build_object(
        'recipe_name', original->'recipe_name',
        'aliases', original->'aliases',
        'recipe_summary', original->'recipe_summary',
        'category', original->'category',
        'cuisine', original->'cuisine',
        'time', original->'time',
        'servings', original->'servings',
        'difficulty', jsonb_build_object('raw', original->'difficulty'->'raw',
                                        'normalized', original->'difficulty'->'normalized',
                                        'explicit', original->'difficulty'->'explicit'),
        'engagement', jsonb_build_object('likes', original->'engagement'->'likes'),
        'ingredients', ingredients.compact,
        'source', original->'source'
    )
    FROM (
        SELECT coalesce(jsonb_agg(jsonb_strip_nulls(jsonb_build_object(
            'name', item->'name', 'normalized_name', item->'normalized_name',
            'product_name', item->'product_name', 'optional', item->'optional',
            'amount_value', item->'amount_value', 'unit', item->'unit'
        )) ORDER BY position), '[]'::jsonb) AS compact
        FROM jsonb_array_elements(CASE WHEN jsonb_typeof(original->'ingredients') = 'array'
            THEN original->'ingredients' ELSE '[]'::jsonb END) WITH ORDINALITY AS rows(item, position)
    ) AS ingredients;
$$;

REVOKE ALL ON FUNCTION mateat_recommendation_private.home_recipe(jsonb) FROM PUBLIC, anon, authenticated;

CREATE FUNCTION mateat_recommendation_private.sync_home_recipe()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND NEW.original_record IS NOT DISTINCT FROM OLD.original_record THEN
        RETURN NEW;
    END IF;

    INSERT INTO mateat_mock.home_recommendation_recipes (recipe_id, recipe)
    VALUES (NEW.recipe_id, mateat_recommendation_private.home_recipe(NEW.original_record))
    ON CONFLICT (recipe_id) DO UPDATE SET recipe = EXCLUDED.recipe;
    RETURN NEW;
END;
$$;

CREATE TRIGGER sync_home_recipe AFTER INSERT OR UPDATE OF original_record ON mateat_mock.recipes
    FOR EACH ROW EXECUTE FUNCTION mateat_recommendation_private.sync_home_recipe();
REVOKE ALL ON FUNCTION mateat_recommendation_private.sync_home_recipe() FROM PUBLIC, anon, authenticated;

INSERT INTO mateat_mock.home_recommendation_recipes (recipe_id, recipe)
SELECT recipe_id, mateat_recommendation_private.home_recipe(original_record) FROM mateat_mock.recipes;

NOTIFY pgrst, 'reload schema';
