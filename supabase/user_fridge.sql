-- 사용자별 냉장고와 선호 음식. 계정(아이디·비밀번호)은 Supabase Auth(auth.users)가 관리하고
-- 비밀번호는 이 테이블들에 저장하지 않습니다.
-- setup_read_access.sql 다음에 Supabase SQL Editor에서 한 번 실행합니다. 다시 실행해도 안전합니다.
-- 앱은 publishable 키 + 로그인한 사용자의 토큰으로 접근하고, RLS로 본인 행만 읽고 씁니다.

BEGIN;

CREATE TABLE IF NOT EXISTS mateat_mock.user_profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users (id) ON DELETE CASCADE,
    username text NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9_]{3,20}$'),
    preferred_foods text[] NOT NULL DEFAULT '{}' CHECK (cardinality(preferred_foods) <= 20),
    disliked_ingredients text[] NOT NULL DEFAULT '{}' CHECK (cardinality(disliked_ingredients) <= 20),
    fridge_revision integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- 요리 유형 선호도: {"한식": 5, "양식": 2}처럼 1~5점. 점수가 없는 유형은 추천에서 3점으로 봅니다.
ALTER TABLE mateat_mock.user_profiles ADD COLUMN IF NOT EXISTS cuisine_preferences jsonb NOT NULL DEFAULT '{}'
    CHECK (jsonb_typeof(cuisine_preferences) = 'object');

CREATE TABLE IF NOT EXISTS mateat_mock.user_fridge_items (
    user_id uuid NOT NULL REFERENCES mateat_mock.user_profiles (user_id) ON DELETE CASCADE,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
    amount numeric NOT NULL CHECK (amount > 0),
    unit text NOT NULL CHECK (length(btrim(unit)) BETWEEN 1 AND 20),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, name)
);

-- 레시피북: 요리한 횟수, 저장(saved_at), 별점·메모, 즐겨찾기. 저장하지 않은 레시피도 횟수를 셉니다.
CREATE TABLE IF NOT EXISTS mateat_mock.user_recipes (
    user_id uuid NOT NULL REFERENCES mateat_mock.user_profiles (user_id) ON DELETE CASCADE,
    recipe_id text NOT NULL CHECK (length(recipe_id) BETWEEN 1 AND 40),
    cook_count integer NOT NULL DEFAULT 0,
    last_cooked_at timestamptz,
    saved_at timestamptz,
    rating integer CHECK (rating BETWEEN 1 AND 5),
    note text CHECK (length(note) <= 200),
    favorite boolean NOT NULL DEFAULT false,
    favorite_asked boolean NOT NULL DEFAULT false,
    PRIMARY KEY (user_id, recipe_id)
);

-- 프로필(이름, 경험, 식단, 알레르기 등)과 냉장고 꾸미기, 재료를 놓은 선반과 순서.
ALTER TABLE mateat_mock.user_profiles ADD COLUMN IF NOT EXISTS profile jsonb NOT NULL DEFAULT '{}'
    CHECK (jsonb_typeof(profile) = 'object' AND length(profile::text) <= 4000);
ALTER TABLE mateat_mock.user_profiles ADD COLUMN IF NOT EXISTS fridge_design jsonb NOT NULL DEFAULT '{}'
    CHECK (jsonb_typeof(fridge_design) = 'object' AND length(fridge_design::text) <= 500);
-- 화면 언어. 고른 적이 없으면 NULL이고 기기에서 쓰던 언어를 따릅니다.
ALTER TABLE mateat_mock.user_profiles ADD COLUMN IF NOT EXISTS language text CHECK (language IN ('ko', 'en'));
ALTER TABLE mateat_mock.user_fridge_items ADD COLUMN IF NOT EXISTS shelf integer CHECK (shelf BETWEEN 0 AND 3);
ALTER TABLE mateat_mock.user_fridge_items ADD COLUMN IF NOT EXISTS position integer;
ALTER TABLE mateat_mock.user_fridge_items
    ADD COLUMN IF NOT EXISTS storage_location text CHECK (storage_location IN ('fridge', 'freezer', 'pantry')),
    ADD COLUMN IF NOT EXISTS use_by date;

ALTER TABLE mateat_mock.user_recipes ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.user_recipes FROM anon, PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON mateat_mock.user_recipes TO authenticated;
DROP POLICY IF EXISTS own_rows ON mateat_mock.user_recipes;
CREATE POLICY own_rows ON mateat_mock.user_recipes FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

ALTER TABLE mateat_mock.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE mateat_mock.user_fridge_items ENABLE ROW LEVEL SECURITY;

-- 로그인하지 않은 요청(anon)은 사용자 테이블에 접근할 수 없습니다.
REVOKE ALL ON mateat_mock.user_profiles, mateat_mock.user_fridge_items FROM anon, PUBLIC;
GRANT USAGE ON SCHEMA mateat_mock TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON mateat_mock.user_profiles, mateat_mock.user_fridge_items TO authenticated;

DROP POLICY IF EXISTS own_rows ON mateat_mock.user_profiles;
CREATE POLICY own_rows ON mateat_mock.user_profiles FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));
DROP POLICY IF EXISTS own_rows ON mateat_mock.user_fridge_items;
CREATE POLICY own_rows ON mateat_mock.user_fridge_items FOR ALL TO authenticated
    USING (user_id = (SELECT auth.uid())) WITH CHECK (user_id = (SELECT auth.uid()));

-- 로그인한 사용자의 프로필(처음이면 만듦), 선호, 냉장고, 냉장고 버전을 돌려줍니다.
CREATE OR REPLACE FUNCTION mateat_mock.my_state() RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
DECLARE
    uid uuid := auth.uid();
    profile mateat_mock.user_profiles;
BEGIN
    IF uid IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    -- 아이디는 앱이 만든 '아이디@users.mateat.app' 이메일의 앞부분입니다.
    INSERT INTO mateat_mock.user_profiles (user_id, username)
    VALUES (uid, split_part(auth.jwt() ->> 'email', '@', 1))
    ON CONFLICT (user_id) DO NOTHING;
    SELECT * INTO profile FROM mateat_mock.user_profiles WHERE user_id = uid;
    RETURN jsonb_build_object(
        'username', profile.username,
        'preferred_foods', to_jsonb(profile.preferred_foods),
        'disliked_ingredients', to_jsonb(profile.disliked_ingredients),
        'cuisine_preferences', profile.cuisine_preferences,
        'profile', profile.profile,
        'fridge_design', profile.fridge_design,
        'language', profile.language,
        'recipes', COALESCE((
            SELECT jsonb_agg(to_jsonb(r) - 'user_id' ORDER BY r.favorite DESC, r.cook_count DESC, r.saved_at DESC)
            FROM mateat_mock.user_recipes r WHERE r.user_id = uid
        ), '[]'::jsonb),
        'revision', profile.fridge_revision,
        'fridge', COALESCE((
            SELECT jsonb_agg(jsonb_build_object('name', i.name, 'amount', i.amount, 'unit', i.unit,
                                                'shelf', i.shelf, 'position', i.position,
                                                'created_at', i.created_at, 'storage_location', i.storage_location,
                                                'use_by', i.use_by)
                             ORDER BY i.created_at, i.name)
            FROM mateat_mock.user_fridge_items i WHERE i.user_id = uid
        ), '[]'::jsonb)
    );
END $$;

-- 냉장고 변경(추가·수정·삭제, 요리 완료 후 다 쓴 재료 삭제)을 한 번에 반영합니다.
-- p_revision이 현재 버전과 다르면(다른 화면에서 바뀜) 아무것도 바꾸지 않고 409로 거절합니다.
CREATE OR REPLACE FUNCTION mateat_mock.fridge_apply(p_revision integer, p_upserts jsonb, p_deletes text[])
RETURNS integer
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
DECLARE
    uid uuid := auth.uid();
    new_revision integer;
BEGIN
    IF uid IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_profiles
    SET fridge_revision = fridge_revision + 1, updated_at = now()
    WHERE user_id = uid AND fridge_revision = p_revision
    RETURNING fridge_revision INTO new_revision;
    IF new_revision IS NULL THEN
        RAISE EXCEPTION '냉장고가 변경됐어요. 목록을 다시 불러와 확인해 주세요.' USING ERRCODE = 'PT409';
    END IF;
    DELETE FROM mateat_mock.user_fridge_items
    WHERE user_id = uid AND name = ANY (COALESCE(p_deletes, '{}'));
    INSERT INTO mateat_mock.user_fridge_items (user_id, name, amount, unit, storage_location, use_by)
    SELECT uid, btrim(e ->> 'name'), (e ->> 'amount')::numeric, btrim(e ->> 'unit'),
           CASE WHEN e ? 'storage_location' THEN e ->> 'storage_location' ELSE existing.storage_location END,
           CASE WHEN e ? 'use_by' THEN (e ->> 'use_by')::date ELSE existing.use_by END
    FROM jsonb_array_elements(COALESCE(p_upserts, '[]'::jsonb)) AS e
    LEFT JOIN mateat_mock.user_fridge_items existing ON existing.user_id = uid AND existing.name = btrim(e ->> 'name')
    ON CONFLICT (user_id, name) DO UPDATE
        SET amount = EXCLUDED.amount, unit = EXCLUDED.unit, storage_location = EXCLUDED.storage_location,
            use_by = EXCLUDED.use_by, updated_at = now();
    IF (SELECT count(*) FROM mateat_mock.user_fridge_items WHERE user_id = uid) > 200 THEN
        RAISE EXCEPTION '냉장고에는 재료를 200개까지 저장할 수 있어요.' USING ERRCODE = 'PT400';
    END IF;
    RETURN new_revision;
END $$;

CREATE OR REPLACE FUNCTION mateat_mock.set_preferences(p_preferred_foods text[], p_disliked_ingredients text[])
RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_profiles
    SET preferred_foods = COALESCE(p_preferred_foods, '{}'),
        disliked_ingredients = COALESCE(p_disliked_ingredients, '{}'),
        updated_at = now()
    WHERE user_id = auth.uid();
END $$;

CREATE OR REPLACE FUNCTION mateat_mock.set_cuisine_preferences(p_preferences jsonb)
RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_profiles SET cuisine_preferences = p_preferences, updated_at = now()
    WHERE user_id = auth.uid();
END $$;

-- 요리 완료: 다 쓴 재료 삭제, 쓰고 남은 수량(p_upserts) 저장과 요리 횟수 기록을 한 번에 합니다. 항상 냉장고 버전을 올려서
-- 같은 완료 요청이 두 번 와도 두 번째는 409로 거절됩니다.
-- 3번째부터, 즐겨찾기가 아니고 아직 묻지 않은 레시피면 ask_favorite = true를 한 번만 돌려줍니다.
-- p_upserts는 생략할 수 있어 이전 앱의 호출도 그대로 동작합니다.
DROP FUNCTION IF EXISTS mateat_mock.cook_complete(integer, text[], text, boolean, integer, text);
CREATE OR REPLACE FUNCTION mateat_mock.cook_complete(
    p_revision integer, p_deletes text[], p_recipe_id text, p_save boolean, p_rating integer, p_note text,
    p_upserts jsonb DEFAULT '[]')
RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
DECLARE
    uid uuid := auth.uid();
    ask boolean;
BEGIN
    PERFORM mateat_mock.fridge_apply(p_revision, p_upserts, p_deletes);
    INSERT INTO mateat_mock.user_recipes AS r (user_id, recipe_id, cook_count, last_cooked_at)
    VALUES (uid, p_recipe_id, 1, now())
    ON CONFLICT (user_id, recipe_id) DO UPDATE SET cook_count = r.cook_count + 1, last_cooked_at = now();
    IF p_save THEN
        UPDATE mateat_mock.user_recipes
        SET saved_at = COALESCE(saved_at, now()), rating = p_rating, note = p_note
        WHERE user_id = uid AND recipe_id = p_recipe_id;
    END IF;
    UPDATE mateat_mock.user_recipes SET favorite_asked = true
    WHERE user_id = uid AND recipe_id = p_recipe_id
      AND cook_count >= 3 AND NOT favorite AND NOT favorite_asked;
    ask := FOUND;
    RETURN mateat_mock.my_state() || jsonb_build_object('ask_favorite', ask);
END $$;

-- 즐겨찾기 추가·해제, 레시피북에서 지우기(요리 횟수는 남김).
CREATE OR REPLACE FUNCTION mateat_mock.recipe_mark(p_recipe_id text, p_action text)
RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_recipes SET
        favorite = (p_action = 'favorite'),
        -- 직접 해제한 레시피는 다시 묻지 않습니다.
        favorite_asked = true,
        saved_at = CASE WHEN p_action = 'remove' THEN NULL ELSE saved_at END,
        rating = CASE WHEN p_action = 'remove' THEN NULL ELSE rating END,
        note = CASE WHEN p_action = 'remove' THEN NULL ELSE note END
    WHERE user_id = auth.uid() AND recipe_id = p_recipe_id;
    RETURN mateat_mock.my_state();
END $$;

-- 프로필 화면의 값을 한 번에 저장합니다.
CREATE OR REPLACE FUNCTION mateat_mock.set_profile(
    p_profile jsonb, p_preferred_foods text[], p_disliked_ingredients text[], p_cuisines jsonb)
RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_profiles
    SET profile = p_profile, preferred_foods = p_preferred_foods,
        disliked_ingredients = p_disliked_ingredients, cuisine_preferences = p_cuisines, updated_at = now()
    WHERE user_id = auth.uid();
    RETURN mateat_mock.my_state();
END $$;

CREATE OR REPLACE FUNCTION mateat_mock.set_fridge_design(p_design jsonb) RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_profiles SET fridge_design = p_design, updated_at = now() WHERE user_id = auth.uid();
END $$;

CREATE OR REPLACE FUNCTION mateat_mock.set_language(p_language text) RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_profiles SET language = p_language, updated_at = now() WHERE user_id = auth.uid();
END $$;

-- 선반 배치만 바꿉니다. 재료와 수량은 그대로라 냉장고 버전을 올리지 않습니다.
CREATE OR REPLACE FUNCTION mateat_mock.set_fridge_layout(p_layout jsonb) RETURNS void
LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION '로그인이 필요합니다.' USING ERRCODE = 'PT401';
    END IF;
    UPDATE mateat_mock.user_fridge_items i
    SET shelf = (e ->> 'shelf')::integer, position = (e ->> 'position')::integer
    FROM jsonb_array_elements(p_layout) AS e
    WHERE i.user_id = auth.uid() AND i.name = e ->> 'name';
END $$;

REVOKE ALL ON FUNCTION mateat_mock.set_profile(jsonb, text[], text[], jsonb), mateat_mock.set_language(text),
    mateat_mock.set_fridge_design(jsonb), mateat_mock.set_fridge_layout(jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION mateat_mock.set_profile(jsonb, text[], text[], jsonb), mateat_mock.set_language(text),
    mateat_mock.set_fridge_design(jsonb), mateat_mock.set_fridge_layout(jsonb) TO authenticated;

REVOKE ALL ON FUNCTION mateat_mock.cook_complete(integer, text[], text, boolean, integer, text, jsonb),
    mateat_mock.recipe_mark(text, text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION mateat_mock.cook_complete(integer, text[], text, boolean, integer, text, jsonb),
    mateat_mock.recipe_mark(text, text) TO authenticated;

REVOKE ALL ON FUNCTION mateat_mock.my_state(), mateat_mock.fridge_apply(integer, jsonb, text[]),
    mateat_mock.set_preferences(text[], text[]), mateat_mock.set_cuisine_preferences(jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION mateat_mock.my_state(), mateat_mock.fridge_apply(integer, jsonb, text[]),
    mateat_mock.set_preferences(text[], text[]), mateat_mock.set_cuisine_preferences(jsonb) TO authenticated;

COMMIT;

-- API가 새 테이블과 함수를 바로 인식하게 합니다.
NOTIFY pgrst, 'reload schema';
