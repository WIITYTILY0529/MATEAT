-- Read-only UI projection. Private estimation jobs, diagnostics and permissions stay private.
CREATE SCHEMA IF NOT EXISTS mateat_time_private;
REVOKE ALL ON SCHEMA mateat_time_private FROM PUBLIC, anon, authenticated;

CREATE TABLE IF NOT EXISTS mateat_mock.recipe_time_display (
    recipe_id text PRIMARY KEY REFERENCES mateat_mock.recipes(recipe_id) ON DELETE CASCADE,
    estimate jsonb NOT NULL,
    recipe_record_hash text NOT NULL
);
ALTER TABLE mateat_mock.recipe_time_display ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.recipe_time_display FROM PUBLIC, anon, authenticated;
GRANT SELECT ON mateat_mock.recipe_time_display TO anon, authenticated;
DROP POLICY IF EXISTS read_visible_time_estimates ON mateat_mock.recipe_time_display;
CREATE POLICY read_visible_time_estimates ON mateat_mock.recipe_time_display
    FOR SELECT TO anon, authenticated USING (
        EXISTS (SELECT 1 FROM mateat_mock.recipes r
                WHERE r.recipe_id = recipe_time_display.recipe_id
                  AND r.total_time_min IS NULL
                  AND r.original_record->'time'->>'total_minutes' IS NULL
                  AND md5(r.original_record::text) = recipe_time_display.recipe_record_hash)
    );

CREATE OR REPLACE FUNCTION mateat_time_private.time_display(e mateat_mock.recipe_time_estimates)
RETURNS jsonb LANGUAGE sql IMMUTABLE STRICT SET search_path = '' AS $$
    SELECT jsonb_build_object(
        'status', e.status,
        'cooking_minutes_min', e.cooking_minutes_min, 'cooking_minutes_max', e.cooking_minutes_max,
        'waiting_minutes_min', e.waiting_minutes_min, 'waiting_minutes_max', e.waiting_minutes_max,
        'elapsed_minutes_min', e.elapsed_minutes_min, 'elapsed_minutes_max', e.elapsed_minutes_max,
        'waiting_details', e.waiting_details, 'time_basis', e.time_basis,
        'assumptions', e.assumptions, 'evidence', e.evidence, 'reason', e.reason,
        'estimated_at', e.estimated_at
    );
$$;
REVOKE ALL ON FUNCTION mateat_time_private.time_display(mateat_mock.recipe_time_estimates) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION mateat_time_private.sync_time_display()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        DELETE FROM mateat_mock.recipe_time_display WHERE recipe_id = OLD.recipe_id;
        RETURN OLD;
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.recipe_id IS DISTINCT FROM NEW.recipe_id THEN
        DELETE FROM mateat_mock.recipe_time_display WHERE recipe_id = OLD.recipe_id;
    END IF;
    IF NEW.status = 'estimated' AND NEW.rule_version = 'planning-time-v2'
       AND NEW.time_basis->>'rule_version' = 'time-basis-v1' THEN
        INSERT INTO mateat_mock.recipe_time_display(recipe_id, estimate, recipe_record_hash)
        SELECT NEW.recipe_id, mateat_time_private.time_display(NEW), md5(r.original_record::text)
        FROM mateat_mock.recipes r WHERE r.recipe_id = NEW.recipe_id
        ON CONFLICT(recipe_id) DO UPDATE SET estimate=EXCLUDED.estimate,
                                            recipe_record_hash=EXCLUDED.recipe_record_hash;
    ELSE
        DELETE FROM mateat_mock.recipe_time_display WHERE recipe_id = NEW.recipe_id;
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION mateat_time_private.sync_time_display() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS sync_time_display ON mateat_mock.recipe_time_estimates;
CREATE TRIGGER sync_time_display AFTER INSERT OR UPDATE OR DELETE ON mateat_mock.recipe_time_estimates
    FOR EACH ROW EXECUTE FUNCTION mateat_time_private.sync_time_display();

INSERT INTO mateat_mock.recipe_time_display(recipe_id, estimate, recipe_record_hash)
SELECT e.recipe_id, mateat_time_private.time_display(e), md5(r.original_record::text)
FROM mateat_mock.recipe_time_estimates e JOIN mateat_mock.recipes r USING(recipe_id)
WHERE e.status='estimated' AND e.rule_version='planning-time-v2'
  AND e.time_basis->>'rule_version'='time-basis-v1'
ON CONFLICT(recipe_id) DO UPDATE SET estimate=EXCLUDED.estimate, recipe_record_hash=EXCLUDED.recipe_record_hash;
NOTIFY pgrst, 'reload schema';
