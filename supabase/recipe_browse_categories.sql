-- Public browse facets only; private classification reasoning/model history stays private.
BEGIN;
CREATE SCHEMA IF NOT EXISTS mateat_browse_private;
REVOKE ALL ON SCHEMA mateat_browse_private FROM PUBLIC,anon,authenticated;
CREATE TABLE IF NOT EXISTS mateat_mock.recipe_browse_categories (
 recipe_id text PRIMARY KEY REFERENCES mateat_mock.recipes(recipe_id) ON DELETE CASCADE,
 cuisine_code text NOT NULL, dish_type_code text NOT NULL, record_hash text NOT NULL
);
ALTER TABLE mateat_mock.recipe_browse_categories ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.recipe_browse_categories FROM PUBLIC,anon,authenticated;
GRANT SELECT ON mateat_mock.recipe_browse_categories TO anon,authenticated;
DROP POLICY IF EXISTS visible_recipe_category ON mateat_mock.recipe_browse_categories;
CREATE POLICY visible_recipe_category ON mateat_mock.recipe_browse_categories FOR SELECT TO anon,authenticated USING(
 EXISTS(SELECT 1 FROM mateat_mock.recipes r WHERE r.recipe_id=recipe_browse_categories.recipe_id AND md5(r.original_record::text)=recipe_browse_categories.record_hash)
);
CREATE OR REPLACE FUNCTION mateat_browse_private.sync_category() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF TG_OP='DELETE' THEN DELETE FROM mateat_mock.recipe_browse_categories WHERE recipe_id=OLD.recipe_id;RETURN OLD;END IF;
 IF NEW.status='classified' THEN
  INSERT INTO mateat_mock.recipe_browse_categories(recipe_id,cuisine_code,dish_type_code,record_hash)
  SELECT NEW.recipe_id,NEW.cuisine_code,NEW.dish_type_code,md5(r.original_record::text) FROM mateat_mock.recipes r WHERE r.recipe_id=NEW.recipe_id
  ON CONFLICT(recipe_id) DO UPDATE SET cuisine_code=EXCLUDED.cuisine_code,dish_type_code=EXCLUDED.dish_type_code,record_hash=EXCLUDED.record_hash;
 ELSE DELETE FROM mateat_mock.recipe_browse_categories WHERE recipe_id=NEW.recipe_id;END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION mateat_browse_private.sync_category() FROM PUBLIC,anon,authenticated;
DROP TRIGGER IF EXISTS sync_browse_category ON mateat_mock.recipe_classifications;
CREATE TRIGGER sync_browse_category AFTER INSERT OR UPDATE OR DELETE ON mateat_mock.recipe_classifications FOR EACH ROW EXECUTE FUNCTION mateat_browse_private.sync_category();
INSERT INTO mateat_mock.recipe_browse_categories(recipe_id,cuisine_code,dish_type_code,record_hash)
 SELECT c.recipe_id,c.cuisine_code,c.dish_type_code,md5(r.original_record::text)
 FROM mateat_mock.recipe_classifications c JOIN mateat_mock.recipes r USING(recipe_id) WHERE c.status='classified'
 ON CONFLICT(recipe_id) DO UPDATE SET cuisine_code=EXCLUDED.cuisine_code,dish_type_code=EXCLUDED.dish_type_code,record_hash=EXCLUDED.record_hash;
COMMIT;
NOTIFY pgrst,'reload schema';
