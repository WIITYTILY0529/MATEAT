-- 재료 분류표: 알레르기·식단 판단에 씁니다. user_fridge.sql과 순서 상관없이 실행하고, 다시 실행해도 안전합니다.
-- contains: 확실히 들어 있는 것, may_contain: 제품에 따라 들어 있을 수 있는 것(화면에 '성분 확인 필요').
-- 값: meat(육류) seafood(해산물) dairy(유제품) egg(계란) gluten(글루텐) nuts(견과류) honey(꿀)
-- 아래 값은 초안입니다. 팀이 확인한 행은 reviewed를 true로 바꾸세요. 다시 실행해도 고친 값은 덮어쓰지 않습니다.
-- 새 레시피를 넣은 뒤에는 SELECT * FROM mateat_mock.ingredient_tags_missing; 으로 분류가 없는 재료를 확인합니다.

BEGIN;

CREATE TABLE IF NOT EXISTS mateat_mock.ingredient_tags (
    canonical_name text PRIMARY KEY,
    contains text[] NOT NULL DEFAULT '{}'
        CHECK (contains <@ ARRAY['meat', 'seafood', 'dairy', 'egg', 'gluten', 'nuts', 'honey']),
    may_contain text[] NOT NULL DEFAULT '{}'
        CHECK (may_contain <@ ARRAY['meat', 'seafood', 'dairy', 'egg', 'gluten', 'nuts', 'honey']),
    reviewed boolean NOT NULL DEFAULT false
);

ALTER TABLE mateat_mock.ingredient_tags ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.ingredient_tags FROM anon, authenticated, PUBLIC;
GRANT USAGE ON SCHEMA mateat_mock TO anon, authenticated;
GRANT SELECT ON mateat_mock.ingredient_tags TO anon, authenticated;
DROP POLICY IF EXISTS public_read ON mateat_mock.ingredient_tags;
CREATE POLICY public_read ON mateat_mock.ingredient_tags FOR SELECT TO anon, authenticated USING (true);

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain) VALUES
    ('닭고기', '{meat}', '{}'), ('돼지고기', '{meat}', '{}'), ('소고기', '{meat}', '{}'),
    ('치킨스톡', '{meat}', '{gluten,dairy}'),
    ('어묵', '{seafood}', '{gluten,egg}'), ('명란젓', '{seafood}', '{}'), ('새우젓', '{seafood}', '{}'),
    ('민물새우', '{seafood}', '{}'), ('칵테일새우', '{seafood}', '{}'), ('멸치다시마 육수', '{seafood}', '{}'),
    ('굴소스', '{seafood}', '{gluten}'),
    ('버터', '{dairy}', '{}'), ('우유', '{dairy}', '{}'),
    ('계란', '{egg}', '{}'), ('달걀', '{egg}', '{}'), ('계란 노른자', '{egg}', '{}'), ('계란 흰자', '{egg}', '{}'),
    ('강력분', '{gluten}', '{}'), ('박력분', '{gluten}', '{}'), ('부침가루', '{gluten}', '{dairy,egg}'),
    ('간장', '{gluten}', '{}'), ('진간장', '{gluten}', '{}'), ('국간장', '{}', '{gluten}'),
    ('집된장', '{}', '{gluten}'), ('고추장', '{}', '{gluten}'), ('가래떡', '{}', '{gluten}'),
    ('아몬드분말', '{nuts}', '{}'), ('피스타치오/견과류', '{nuts}', '{}'),
    ('꿀', '{honey}', '{}'), ('생강청', '{}', '{honey}'),
    ('김치', '{}', '{seafood}'), ('김치국물', '{}', '{seafood}'),
    ('육수', '{}', '{meat,seafood}'), ('코인육수', '{}', '{meat,seafood,gluten}'),
    ('바베큐소스', '{}', '{meat,seafood,gluten}'), ('양념치킨 소스', '{}', '{gluten,dairy,nuts}'),
    ('카스터드믹스', '{}', '{gluten,dairy,egg}'), ('광택제', '{}', '{gluten,dairy,egg}'),
    ('슈가파우더 또는 녹색 장식', '{}', '{gluten,nuts}')
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name) VALUES
    ('고춧가루'), ('굵은소금'), ('김'), ('깨소금'), ('꽃소금'), ('다시마'), ('다진 마늘'), ('단호박'), ('당근'), ('대파'),
    ('두부'), ('들기름'), ('딸기'), ('맛술'), ('무'), ('물'), ('미림'), ('바닐라액'), ('바닐라에센스'), ('밥'), ('배'),
    ('버섯'), ('브랜디'), ('브로콜리'), ('블루베리'), ('새송이버섯'), ('설탕'), ('소금'), ('숙주'), ('식용유'), ('식초'),
    ('애호박'), ('양파'), ('오이'), ('올리고당'), ('올리브오일'), ('이스트'), ('쪽파'), ('참기름'), ('청경채'),
    ('청양고추'), ('통깨'), ('파슬리'), ('파프리카'), ('펄소금'), ('포도씨유'), ('표고버섯'), ('호박잎'), ('홍고추'), ('후추')
ON CONFLICT (canonical_name) DO NOTHING;

-- 분류가 없는 재료(유지·관리용)
CREATE OR REPLACE VIEW mateat_mock.ingredient_tags_missing AS
    SELECT i.canonical_name FROM mateat_mock.ingredients i
    LEFT JOIN mateat_mock.ingredient_tags t USING (canonical_name)
    WHERE t.canonical_name IS NULL ORDER BY 1;
REVOKE ALL ON mateat_mock.ingredient_tags_missing FROM anon, authenticated, PUBLIC;

COMMIT;

NOTIFY pgrst, 'reload schema';

-- 결과에 나오는 재료는 분류가 필요합니다. 아무것도 없으면 모두 분류된 것입니다.
SELECT * FROM mateat_mock.ingredient_tags_missing;
