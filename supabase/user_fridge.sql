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
        'revision', profile.fridge_revision,
        'fridge', COALESCE((
            SELECT jsonb_agg(jsonb_build_object('name', i.name, 'amount', i.amount, 'unit', i.unit)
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
    INSERT INTO mateat_mock.user_fridge_items (user_id, name, amount, unit)
    SELECT uid, btrim(e ->> 'name'), (e ->> 'amount')::numeric, btrim(e ->> 'unit')
    FROM jsonb_array_elements(COALESCE(p_upserts, '[]'::jsonb)) AS e
    ON CONFLICT (user_id, name) DO UPDATE
        SET amount = EXCLUDED.amount, unit = EXCLUDED.unit, updated_at = now();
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

REVOKE ALL ON FUNCTION mateat_mock.my_state(), mateat_mock.fridge_apply(integer, jsonb, text[]),
    mateat_mock.set_preferences(text[], text[]), mateat_mock.set_cuisine_preferences(jsonb) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION mateat_mock.my_state(), mateat_mock.fridge_apply(integer, jsonb, text[]),
    mateat_mock.set_preferences(text[], text[]), mateat_mock.set_cuisine_preferences(jsonb) TO authenticated;

COMMIT;
