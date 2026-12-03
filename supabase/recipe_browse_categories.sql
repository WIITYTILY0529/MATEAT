-- Public browse facets only; private classification reasoning/model history stays private.
BEGIN;
CREATE SCHEMA IF NOT EXISTS mateat_browse_private;
REVOKE ALL ON SCHEMA mateat_browse_private FROM PUBLIC,anon,authenticated;
CREATE TABLE IF NOT EXISTS mateat_mock.recipe_browse_categories (
 recipe_id text PRIMARY KEY REFERENCES mateat_mock.recipes(recipe_id) ON DELETE CASCADE,
 cuisine_code text NOT NULL, dish_type_code text NOT NULL, record_hash text NOT NULL
);
ALTER TABLE mateat_mock.recipe_browse_categories ADD COLUMN IF NOT EXISTS estimated_cooking_min integer CHECK(estimated_cooking_min BETWEEN 1 AND 43200);
ALTER TABLE mateat_mock.recipe_browse_categories ADD COLUMN IF NOT EXISTS estimated_cooking_max integer CHECK(estimated_cooking_max BETWEEN 1 AND 43200 AND estimated_cooking_max>=estimated_cooking_min);
ALTER TABLE mateat_mock.recipe_browse_categories ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.recipe_browse_categories FROM PUBLIC,anon,authenticated;
GRANT SELECT ON mateat_mock.recipe_browse_categories TO anon,authenticated;
DROP POLICY IF EXISTS visible_recipe_category ON mateat_mock.recipe_browse_categories;
CREATE POLICY visible_recipe_category ON mateat_mock.recipe_browse_categories FOR SELECT TO anon,authenticated USING(
 EXISTS(SELECT 1 FROM mateat_mock.recipes r WHERE r.recipe_id=recipe_browse_categories.recipe_id)
);
CREATE OR REPLACE FUNCTION mateat_browse_private.sync_category() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF TG_OP='DELETE' THEN DELETE FROM mateat_mock.recipe_browse_categories WHERE recipe_id=OLD.recipe_id;RETURN OLD;END IF;
 IF NEW.status='classified' THEN
  INSERT INTO mateat_mock.recipe_browse_categories(recipe_id,cuisine_code,dish_type_code,record_hash)
  SELECT NEW.recipe_id,NEW.cuisine_code,NEW.dish_type_code,md5(r.original_record::text) FROM mateat_mock.recipes r WHERE r.recipe_id=NEW.recipe_id
  ON CONFLICT(recipe_id) DO UPDATE SET cuisine_code=EXCLUDED.cuisine_code,dish_type_code=EXCLUDED.dish_type_code,record_hash=EXCLUDED.record_hash;
 UPDATE mateat_mock.recipe_browse_categories b SET estimated_cooking_min=(d.estimate->>'cooking_minutes_min')::integer,estimated_cooking_max=(d.estimate->>'cooking_minutes_max')::integer
 FROM mateat_mock.recipe_time_display d WHERE d.recipe_id=NEW.recipe_id AND b.recipe_id=NEW.recipe_id AND d.recipe_record_hash=b.record_hash;
 ELSE DELETE FROM mateat_mock.recipe_browse_categories WHERE recipe_id=NEW.recipe_id;END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION mateat_browse_private.sync_category() FROM PUBLIC,anon,authenticated;
DROP TRIGGER IF EXISTS sync_browse_category ON mateat_mock.recipe_classifications;
CREATE TRIGGER sync_browse_category AFTER INSERT OR UPDATE OR DELETE ON mateat_mock.recipe_classifications FOR EACH ROW EXECUTE FUNCTION mateat_browse_private.sync_category();
CREATE OR REPLACE FUNCTION mateat_browse_private.invalidate_category() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 DELETE FROM mateat_mock.recipe_browse_categories WHERE recipe_id=NEW.recipe_id;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION mateat_browse_private.invalidate_category() FROM PUBLIC,anon,authenticated;
DROP TRIGGER IF EXISTS invalidate_browse_category ON mateat_mock.recipes;
CREATE TRIGGER invalidate_browse_category AFTER UPDATE OF original_record ON mateat_mock.recipes FOR EACH ROW WHEN (OLD.original_record IS DISTINCT FROM NEW.original_record) EXECUTE FUNCTION mateat_browse_private.invalidate_category();
INSERT INTO mateat_mock.recipe_browse_categories(recipe_id,cuisine_code,dish_type_code,record_hash)
 SELECT c.recipe_id,c.cuisine_code,c.dish_type_code,md5(r.original_record::text)
 FROM mateat_mock.recipe_classifications c JOIN mateat_mock.recipes r USING(recipe_id) WHERE c.status='classified'
 ON CONFLICT(recipe_id) DO UPDATE SET cuisine_code=EXCLUDED.cuisine_code,dish_type_code=EXCLUDED.dish_type_code,record_hash=EXCLUDED.record_hash;
CREATE OR REPLACE FUNCTION mateat_browse_private.sync_time_range() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF TG_OP='DELETE' THEN UPDATE mateat_mock.recipe_browse_categories SET estimated_cooking_min=NULL,estimated_cooking_max=NULL WHERE recipe_id=OLD.recipe_id;RETURN OLD;END IF;
 UPDATE mateat_mock.recipe_browse_categories SET
 estimated_cooking_min=CASE WHEN record_hash=NEW.recipe_record_hash THEN (NEW.estimate->>'cooking_minutes_min')::integer ELSE NULL END,
 estimated_cooking_max=CASE WHEN record_hash=NEW.recipe_record_hash THEN (NEW.estimate->>'cooking_minutes_max')::integer ELSE NULL END
 WHERE recipe_id=NEW.recipe_id;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION mateat_browse_private.sync_time_range() FROM PUBLIC,anon,authenticated;
DROP TRIGGER IF EXISTS sync_browse_time_range ON mateat_mock.recipe_time_display;
CREATE TRIGGER sync_browse_time_range AFTER INSERT OR UPDATE OR DELETE ON mateat_mock.recipe_time_display FOR EACH ROW EXECUTE FUNCTION mateat_browse_private.sync_time_range();
UPDATE mateat_mock.recipe_browse_categories SET estimated_cooking_min=NULL,estimated_cooking_max=NULL;
UPDATE mateat_mock.recipe_browse_categories b SET estimated_cooking_min=(d.estimate->>'cooking_minutes_min')::integer,estimated_cooking_max=(d.estimate->>'cooking_minutes_max')::integer
 FROM mateat_mock.recipe_time_display d WHERE d.recipe_id=b.recipe_id AND d.recipe_record_hash=b.record_hash;
COMMIT;
NOTIFY pgrst,'reload schema';
