-- 챗봇이 publishable(anon) 키로 mateat_mock 스키마를 읽기만 할 수 있게 합니다.
-- mateat_mock_db.sql을 실행한 뒤 Supabase SQL Editor에서 한 번 실행합니다.
-- 다시 실행해도 안전합니다. 쓰기 권한은 주지 않습니다.
-- 별도로 Dashboard의 Data API 설정에서 Exposed schemas에 mateat_mock을 추가해야 합니다.

GRANT USAGE ON SCHEMA mateat_mock TO anon, authenticated;
GRANT SELECT ON ALL TABLES IN SCHEMA mateat_mock TO anon, authenticated;

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'source_posts', 'recipes', 'ingredients', 'recipe_ingredients',
        'recipe_tools', 'recipe_steps', 'substitutions'
    ] LOOP
        EXECUTE format('ALTER TABLE mateat_mock.%I ENABLE ROW LEVEL SECURITY', table_name);
        EXECUTE format('DROP POLICY IF EXISTS public_read ON mateat_mock.%I', table_name);
        EXECUTE format(
            'CREATE POLICY public_read ON mateat_mock.%I FOR SELECT TO anon, authenticated USING (true)',
            table_name
        );
    END LOOP;
END $$;
