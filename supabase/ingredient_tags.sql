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

-- 2026-12-01 DB의 미분류 재료를 채운 초안. 무엇인지 알 수 없는 재료는 넣지 않았습니다(화면에 '성분 확인 필요').
INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{}' FROM unnest(ARRAY['2배식초', '가는 소금', '가는소금', '가루 알룰로스', '가지', '간 생강', '간깨', '간생강', '간참깨', '갈릭 파우더', '갈배', '갈색설탕 또는 황설탕', '갈아만든 배', '갈아만든배 음료', '갈은 깨', '갈은깨', '감가루', '감자', '감자 전분', '감자 전분가루', '감자가루', '감자전분', '감자전분가루', '감초', '감태', '감태김', '강낭콩', '강황', '강황가루', '거봉', '거친 들깨가루', '거킨 피클 또는 꼬니숑', '건 크랜베리', '건고추', '건대추', '건두부', '건무화과', '건미역', '건블루베리', '건양파 플레이크', '건크랜베리', '건포도', '건표고', '건표고버섯', '건홍고추', '검은깨', '검은콩', '검정깨', '겨자', '겨자분', '계피', '계피 스틱', '계피가루', '계핏가루', '고구마', '고구마 줄기', '고구마순', '고구마줄기', '고사리', '고수', '고운 고춧가루', '고운 소금', '고추', '고추 또는 청양고추', '고추기름', '고추냉이', '고추씨', '고춧잎', '곤드레나물', '곤약두부면', '골드럼', '곱창 김', '곱창김', '공심채', '곶감', '과일', '과일류', '구운 김', '구운 소금', '구운 야채', '구운소금', '굵은 고춧가루', '굵은 소금', '굵은고춧가루', '궁채', '귤', '그린 올리브', '그린빈스', '그린올리브', '근대', '기름장', '기장', '기피 들깨가루', '김가루', '김밥김', '김밥용김', '깨', '깨가루', '깨소금 또는 통깨', '깨순', '깻가루', '깻순', '깻잎', '깻잎순', '깻잎채', '꼬들단무지', '꼬치', '꽃', '꽈리고추', '꾸지뽕 열매', '나무 꼬지', '나무 꼬치', '나무꼬치', '날콩가루', '낫또', '냉동 망고', '냉동야채 믹스', '냉수', '냉이', '노각', '노랑 파프리카', '녹두', '녹두고물', '녹말', '녹차', '녹차 티백', '녹차가루', '녹차물', '뉴슈가', '뉴스가', '느타리버섯', '늙은 호박', '늙은호박', '능이버섯', '다시마 물', '다시마 우린 물', '다시마 우린물', '다시마 육수', '다시마물', '다시마육수', '다진 대파', '다진 생강', '다진 양파', '다진 청양고추', '다진 파', '다진마늘', '다진생강', '다진파', '단감', '단무지', '단배추', '단촛물', '단호박가루', '단호박껍질 쌀가루', '단호박쌀가루', '담금주', '당귀', '당류', '대나무 꼬치', '대나무 찍개', '대나무잎', '대추', '대파 또는 쪽파', '대파 뿌리', '대파소금', '더덕', '도라지', '도시락김', '도토리묵', '도토리묵가루', '돌나물', '동부콩', '동부콩 소', '두릅', '두부면', '두유', '둥근 호박', '둥근호박', '들기름 또는 참기름', '들깨', '들깨가루', '들깻가루', '들깻가루 또는 햄프씨드', '들깻잎순', '딜', '딸기잼', '땡초가루', '뜨거운 물', '라임', '라임즙', '레드와인', '레드와인비니거', '레드크러시드 페퍼', '레드페퍼', '레드페퍼 또는 페페론치노', '레몬', '레몬 올리브오일', '레몬 제스트', '레몬그라스', '레몬제스트', '레몬즙', '레몬즙 or 라임즙', '렌틸콩', '렌틸콩 플레이크', '로메인', '로메인상추', '로즈마리', '루꼴라', '마늘', '마늘/파', '마늘가루', '마늘종', '마늘쫑', '마른미역', '마스코바도 원당', '만가닥버섯', '말돈소금', '말린 표고버섯', '말차', '맛소금', '맛술 또는 물', '맛술 또는 미림', '맛술 또는 소주', '맛술 또는 청주', '망고잼', '매실', '매실 알룰로스', '매실액', '매실원액', '매실청', '매실청 또는 올리고당', '매운 고춧가루', '매운고추', '매운맛 스파이스', '머위대', '메이플 시럽', '메이플시럽', '멜론', '멥쌀', '멥쌀가루', '모둠버섯', '모싯잎 가루', '목이버섯', '무 절인 물', '무가당 두유', '무말랭이', '무순', '무쌈', '무청 시래기', '무청시래기', '무화과', '무화과 콩포트', '무화과잼', '물 또는 다시마 육수', '물 또는 쌀뜨물', '물 또는 탄산수', '물과 채수', '물엿', '물엿 또는 올리고당', '물엿 또는 조청', '물엿이나 조청', '물전분', '미나리', '미림 또는 맛술', '미역', '미역줄기', '미원', '민트잎', '바나나', '바닐라 익스트랙', '바닐라 페이스트', '바닐라빈', '바닐라빈 페이스트', '바닐라시럽', '바닐라오일', '바닐라익스트랙', '바닐라파우더', '바스마티 라이스', '바질', '바질 또는 딜', '바질 이태리파슬리 파슬리 등', '박', '박고지', '발사믹 글레이즈', '발사믹 글레이즈 소스', '발사믹 식초', '발사믹글레이즈', '발사믹식초', '밤', '밤고구마', '방아잎', '방울토마토', '배 음료', '배음료', '배주스', '배즙', '배즙이나 배 주스', '배추', '백년초 쌀가루', '백미', '백세주', '백후추', '백후춧가루', '버터빈', '베니쇼가', '베이킹 소다', '베이킹 파우더', '베이킹소다', '베이킹파우더', '베트남 고추', '병아리콩', '병아리콩 또는 대추·밤', '병아리콩 삶은 물', '복숭아', '복숭아잼', '볶은 깨', '볶은 콩가루', '볶은 통들깨', '볶음깨', '볶음서리태', '볶음참깨', '부순 깨', '부추', '부추 또는 쪽파', '부추 또는 파', '불린미역', '블랙 올리브', '블랙올리브', '블루베리잼', '비름나물', '비정제당', '비정제원당', '비트', '빨강 파프리카', '빻은 깨', '사과', '사과 또는 배', '사과 식초', '사과맛 탄산수', '사과식초', '사과잼', '사과주', '사과주스', '사과즙', '사이다', '산딸기', '산딸기콩포트', '살구', '삶은 감자', '삶은 병아리콩', '삶은 콩', '상추', '새싹 잎채소', '샐러드 야채', '샐러드 채소', '샐러드용 야채', '샐러리', '샐러리 잎', '생강', '생강가루', '생강물', '생강분', '생강술', '생강술 또는 맛술', '생강즙', '생강즙 또는 생강가루', '생과일', '생들기름(참기름)', '생들깨', '생수', '생와사비', '샤인머스캣', '샤인머스켓', '서리태', '서리태 콩물', '서리태콩', '설원 버섯', '설탕 또는 알룰로스', '세발나물', '셀러리', '소금, 후추', '소금과 후추', '소금물', '소송채', '소주', '소주 또는 청주', '소주나 청주', '솎음무', '솔잎', '송이버섯', '수박', '수삼', '숙주나물', '순두부', '슈가 파우더', '슈가파우더', '스위트콘', '스테비아', '습식멥쌀가루', '시금치', '시나몬', '시나몬 가루', '시나몬 파우더', '시나몬가루', '시나몬스틱', '시나몬파우더', '시래기', '시럽', '시럽이나 설탕', '시소', '시치미', '식용 허브', '식용유 또는 아보카도 오일', '식용유 또는 올리브오일', '식용유나 들기름', '식초 또는 레몬즙', '식초 또는 소주', '식초 또는 화이트 발사믹 식초', '실고추', '실파', '쌀', '쌀가루', '쌀뜨물', '쌀뜨물 또는 물', '쌀밥', '쌀엿', '쌈 채소', '쌈무', '쌈채소', '썬드라이토마토', '쑥', '쑥 쌀가루', '쑥가루', '쑥갓', '쑥갓/미나리/깻잎채', '쑥쌀가루', '아가베시럽', '아로니아', '아보카도', '아보카도 오일', '아보카도오일', '아보카도유', '아삭이 고추', '아삭이고추', '아스파라거스', '아욱', '아이스티 스틱', '알감자', '알롤로스', '알룰로스', '알룰로스 가루', '알룰로스 또는 설탕', '알룰로스 또는 올리고당', '알룰로스 또는 조청', '알룰로스 분말', '알룰로스 시럽', '알룰로스가루', '알배기', '알배기 배추', '알배기배추', '알배추', '알배추잎', '애기고추', '애플망고', '애플사이다비네거', '액상 알룰로스', '앵두', '야채', '양배추', '양배추 또는 양상추', '양배추 심', '양배추채', '양상추', '양송이버섯', '양조식초', '양파가루', '양파즙', '양하', '어린잎', '어린잎 채소', '어린잎채소', '얼갈이', '얼갈이 배추', '얼갈이배추', '얼그레이 분말', '얼그레이 홍차 분말', '얼음', '얼음물', '엄나무', '에스프레소', '엑스트라 버진 올리브오일', '엑스트라 버진 올리브유', '엑스트라버진 올리브오일', '연겨자', '연근', '연두부', '영콘', '오디', '오디잼', '오레가노', '오레가노 가루', '오렌지 타임', '오이 절임물', '오이 피클', '오이·양파 절임물', '오이고추', '오이양파 절임물', '오이절임물', '오이지', '오이채나 쌈무', '오이피클', '오일 브러시', '옥수수', '옥수수 속껍질', '옥수수 수염', '옥수수 전분', '옥수수 콘', '옥수수 통조림 국물', '옥수수수염', '옥수수전분', '옥수수콘', '올리고당 또는 물엿', '올리고당 또는 알룰로스', '올리고당 또는 조청', '올리브', '올리브 절임', '올리브 조미유', '올리브레몬 오일·레몬 혼합액', '올리브오일 또는 식용유', '올리브유', '올리브유 또는 식용유', '올리브유 또는 포도씨유 또는 카놀라유', '올리브유 또는 해바라기유', '와사비', '완두콩', '요리당', '우거지', '우메보시', '우베 파우더', '우엉', '울금가루', '원당', '원당이나 설탕', '월계수', '월계수 잎', '월계수잎', '위생백', '유리병', '유부', '유산지', '유즈코쇼', '은박지', '은행', '이쑤시개', '인삼', '잎새버섯', '잎채소', '자두', '자두잼', '자색 양배추', '자색고구마가루', '자색양파', '자일로스 설탕', '작약 말린 것', '잘게 썬 야채', '적양배추', '적양파', '적채', '전분', '전분가루', '전분물', '전자레인지용기', '절인 무화과', '정종', '제철과일', '조청', '조청 또는 물엿', '조청 또는 올리고당', '조청/물엿', '종이호일', '주키니', '죽염', '중국흑식초', '쥬키니', '즉석밥', '쪽파 또는 대파', '쪽파 또는 미나리', '쪽파 또는 부추', '쪽파 또는 실파', '쪽파·부추', '쪽파/부추', '쪽파나 대파', '쪽파나 부추', '차가운 물이나 탄산수', '차조', '찬물', '찬밥', '찰옥수수', '참(들)기름', '참기름 또는 들기름', '참깨', '참깨가루', '참깨와 참기름', '참나물', '참송이버섯', '참외', '참타리버섯', '찹쌀', '찹쌀 풀', '찹쌀가루', '찹쌀풀', '채소', '채소 다진 것', '채소 자투리와 과일 껍질', '채소스틱', '채소육수', '채수', '천도복숭아', '천일염', '청·홍고추', '청고추', '청고추·홍고추', '청고추·홍고추 또는 쪽파', '청귤', '청상추', '청양고추 또는 풋고추', '청양고추 또는 홍고추', '청양고추·대파 등 채소', '청양고추씨', '청양고추와 홍고추', '청양고춧가루', '청주', '청주 또는 맛술', '청주 또는 소주', '청주나 미림', '청치자가루', '청포묵', '청홍고추', '초당순두부', '초당옥수수', '초대리', '취나물', '치아씨드', '치자', '치자 물', '치자 우린 물', '치자가루', '치자물', '치커리', '칠리파우더', '카다멈', '카다멈 파우더', '카사바가루', '카이엔페퍼', '커피', '커피 원두', '커피가루', '커피에센스', '케일', '케찹', '케첩', '코리앤더', '코리앤더 파우더', '코코넛 워터', '코코아 가루', '코코아 분말', '코코아파우더', '콘옥수수', '콜라', '콩', '콩 삶은 물', '콩가루', '콩고물', '콩기름', '콩나물', '콩나물 데친 물', '콩나물 육수', '콩비지', '쿠민', '퀴노아 가루', '큐민', '큐민 파우더', '크랜베리', '크러쉬드 레드페퍼', '크러쉬드 페퍼', '크러쉬드레드페퍼', '크러쉬드페퍼', '크러시드 레드페퍼', '크러시드 페퍼', '크린베리', '클로브', '키위', '키친타월', '타임', '타임 허브', '타피오카 전분', '타피오카전분', '탄산수', '탄산음료', '태국고추', '터머릭', '토란', '토란대', '토마토', '토마토 착즙액', '토마토 통조림', '토마토 팩', '토마토 페이스트', '토마토 퓌레', '토마토 퓨레', '토마토케첩', '토마토홀', '톳', '통 들깨', '통 들깨 또는 통깨', '통깨 또는 김가루', '통깨 또는 후추', '통들깨', '통마늘', '통마늘 또는 편마늘', '통조림콘', '통후추', '통흑후추', '트러플 오일', '트러플오일', '파', '파슬리 가루', '파슬리가루', '파인애플', '파채', '파프리카 가루', '파프리카 파우더', '파프리카 훈연 가루', '파프리카가루', '판단잎', '팔각', '팥', '팥앙금', '팽이버섯', '펌킨스파이스 믹스', '페퍼론치노', '페퍼론치노 가루', '페페론치노', '페페론치노홀', '편마늘', '포도', '포도잼', '포두부', '표고버섯 가루', '표고버섯 밑동', '표고버섯 밑둥', '표고버섯 우린 물', '푸른 잎 채소', '풋고추', '플럼코트', '피망', '피망 또는 파프리카', '피클', '피클링스파이스', '핑크 페퍼', '하얀 목이버섯', '한약재', '할라피뇨', '함초소금', '해바라기씨', '해바라기씨, 호박씨', '해바라기유 또는 식용유', '허브', '허브 딜', '허브 또는 레몬 슬라이스', '허브 잎', '허브 타임', '허브가루', '허브류', '허브믹스', '헛개나무', '현미', '현미가루', '현미밥', '현미식초', '현미유 또는 올리브유', '호박', '호박고구마', '호박고지', '호박씨', '홀그래인머스타드', '홀그레인', '홀그레인 머스타드', '홀그레인 머스터드', '홀그레인머스타드', '홀그레인머스터드', '홀토마토', '홍감자', '홍고추 또는 청양고추', '홍국쌀가루', '홍차 티백', '홍청양고추', '화이트 발사믹', '화이트 발사믹 식초', '화이트 발사믹식초', '화이트 와인', '화이트발사믹', '화이트발사믹 식초', '화이트발사믹글레이즈', '화이트발사믹식초', '화이트와인', '황기', '황도', '황설탕', '후르츠칵테일', '후춧가루', '훈제 파프리카 가루', '흑미', '흑미쌀가루', '흑설탕', '흑임자', '흑임자가루', '흑찰옥수수', '흑찰옥수수 속껍질', '흑초', '흰설탕', '흰팥', '흰후추']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{dairy}' FROM unnest(ARRAY['그릭요거트 스타터', '그릭요거트스타터', '밀키스 또는 사이다', '분유물 또는 끓인 물', '사이다 또는 밀키스', '식용유나 버터', '양파 볶음', '요거트 스타터', '우유 또는 두유', '카라멜 소스', '카라멜 시럽', '커피믹스', '코코넛밀크']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{dairy,egg,gluten,nuts}' FROM unnest(ARRAY['그래놀라', '시리얼', '자바칩', '죠리퐁']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{dairy,gluten}' FROM unnest(ARRAY['바질 시즈닝', '발사믹크림소스', '자바칩파우더', '타코시즈닝', '파프리카 시즈닝']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{dairy,gluten,nuts}' FROM unnest(ARRAY['다크 초콜릿', '다크 커버춰 초콜릿', '다크초콜릿', '다크커버럭스 초콜릿', '백앙금', '양갱', '초코소스', '초코칩', '초코파우더', '초콜릿']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{egg,gluten}' FROM unnest(ARRAY['밀가루 또는 굵은 소금', '베이킹소다나 밀가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{egg,gluten,nuts}' FROM unnest(ARRAY['참깨 소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{egg,honey}' FROM unnest(ARRAY['겨자소스', '머스터드소스', '홀그레인 머스터드소스', '홀그레인머스터드소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{gluten}' FROM unnest(ARRAY['간장 또는 소금', '곤약', '누룽지', '당면', '두반장', '두유면', '떡', '떡국 떡', '떡국떡', '떡국떡 또는 떡볶이떡', '떡볶이 떡', '떡볶이떡', '라이스페이퍼', '마늘장아찌', '멘마', '백간장', '삭힌 고추', '삭힌 고추 국물', '시오콘부', '실곤약', '쌀국수', '쌀국수 면', '쌀떡', '쌀바게트', '쌀소면', '연두', '연두 청양초', '옹심이', '우무묵', '인절미', '인절미 떡', '잡곡밥', '조선간장', '집간장', '참외장아찌', '찹쌀가루 또는 밀가루', '청양고추 장아찌', '초고추장', '초장', '콩담백면', '콩면', '튀긴양파', '트러플 고추장', '해초면', '해초미역면', '허브솔트', '현미쌀소면']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{gluten,nuts}' FROM unnest(ARRAY['박력분 또는 아몬드가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{gluten,nuts,honey}' FROM unnest(ARRAY['송편']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{honey}' FROM unnest(ARRAY['꿀 또는 메이플시럽', '꿀 또는 설탕', '꿀 또는 시럽', '꿀 또는 알룰로스', '꿀 또는 올리고당', '꿀 또는 조청', '꿀이나 알룰로스', '대추고', '디종머스타드', '디종머스터드', '머스타드', '머스터드', '물엿 또는 꿀', '배도라지즙', '시럽 또는 꿀', '쌍화탕', '알룰로스 또는 꿀', '오미자청', '올리고당 또는 꿀', '유자청', '조청 또는 꿀']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat}' FROM unnest(ARRAY['루꼴라 또는 잠봉 햄', '삼계탕 육수팩']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,dairy}' FROM unnest(ARRAY['과카몰리', '베이크드 빈스', '베이크드빈']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,dairy,gluten}' FROM unnest(ARRAY['살사', '아이바르 소스', '치포틀레 통조림', '치폴레 아도보소스', '치폴레소스', '토마토 소스', '토마토 파스타 소스', '토마토 파스타소스', '토마토소스', '토마토파스타소스', '파스타 소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,gluten,nuts}' FROM unnest(ARRAY['라오깐마']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,seafood}' FROM unnest(ARRAY['물 또는 육수', '물이나 육수', '쌀뜨물 또는 육수', '육수 또는 생수']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,seafood,dairy,egg,gluten}' FROM unnest(ARRAY['사리곰탕 건더기스프', '사리곰탕 분말스프', '짜파게티 분말 소스', '짜파게티 분말수프', '짜파게티 스프']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,seafood,dairy,gluten}' FROM unnest(ARRAY['다시다', '다시다 계열 MSG', '불닭 소스', '불닭소스', '저당 불닭소스 또는 초간장', '치킨스톡이나 참치 액']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,seafood,dairy,gluten,nuts}' FROM unnest(ARRAY['돈가스 소스', '돈까스 소스', '돈까스소스', '분말카레', '카레', '카레 가루', '카레 분말', '카레가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,seafood,gluten}' FROM unnest(ARRAY['냉면 육수', '냉면육수', '동치미 냉면육수', '동치미맛 냉면육수', '동치미육수', '순두부찌개 양념', '쌀국수 스프', '쌀국수 장국', '잔치국수 분말', '짜파게티 오일', '짜파게티 향미유', '컵쌀국수']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{meat,seafood,gluten,nuts}' FROM unnest(ARRAY['갈비 국물 만능 소스', '갈비 양념', '갈비찜 양념', '갈비탕 육수', '갈비탕육수', '돼지고기양념', '마라 소스', '마라소스', '불고기 양념', '소갈비 양념', '소갈비 양념장', '소갈비풍 양념', '스테이크 시즈닝', '스테이크소스', '우스타 소스', '우스터 소스', '우스터소스', '육회 소스', '중화 바베큐 소스', '훠궈 마라소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{nuts}' FROM unnest(ARRAY['건과일', '검은콩 두유', '대추 말이', '대추꽃', '볶은 견과류 또는 참깨', '잣 또는 대추']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{seafood}' FROM unnest(ARRAY['갓김치', '겉절이 양념', '김치 국물', '김치 콩나물국', '김칫국물', '깍두기', '깍두기 국물', '동치미 국물', '무생채', '묵은지', '배추김치', '볶음김치', '섞박지', '스리라차', '스리라차 소스', '스리라차소스', '스위트칠리소스', '신 김치', '신김치', '쓰리라차', '열무김치', '열무김치 국물', '열무물김치', '오이김치', '오이소박이김치', '칠리소스', '파김치', '핫 소스', '핫소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{seafood,dairy,egg,gluten,nuts}' FROM unnest(ARRAY['랜치소스', '시저드레싱']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{seafood,dairy,egg,gluten,nuts,honey}' FROM unnest(ARRAY['마요네즈 또는 요거트']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{seafood,egg,gluten}' FROM unnest(ARRAY['김 후리가께', '깨소금 또는 후리카케', '두부전', '유부롤', '유부초밥 소스', '유부초밥 액상', '유부초밥 키트', '유부초밥 후레이크', '후리가케', '후리카케']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{seafood,gluten}' FROM unnest(ARRAY['고사리나물', '국간장 또는 액젓', '국간장 또는 참치액', '국간장이나 참치액(연두)', '굴소스 또는 연두', '김자반', '낫또 소스', '도라지나물', '된장', '된장소스', '멸치·다시마 육수팩', '멸치육수 또는 물', '물 또는 멸치다시마 육수', '물 또는 멸치육수', '미소', '미소된장', '오차즈케 후리가케', '우엉조림', '유자폰즈소스', '재래식 된장', '조미김', '참치액 또는 국간장', '참치액 또는 연두', '청간장(참치액)', '청국장', '허브맛솔트']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{}', '{seafood,gluten,nuts}' FROM unnest(ARRAY['강된장', '막장', '부추장', '쌈장']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{}' FROM unnest(ARRAY['가염버터', '경성치즈', '고르곤졸라 치즈', '그라나파다노', '그라나파다노 치즈', '그라노파다노 치즈', '그릭 요거트', '그릭요거트', '까망베르 치즈', '눈꽃 치즈', '동물성 휘핑크림', '리코타 치즈', '리코타치즈', '마스카포네 치즈', '마스카포네치즈', '모짜렐라 치즈', '모짜렐라치즈', '모차렐라 치즈', '모차렐라치즈', '무설탕 요거트', '무염 버터', '무염버터', '보코치니 모짜렐라 치즈', '보코치니 치즈', '부라타치즈', '분유', '분유물', '브리치즈', '생모짜렐라치즈', '생모차렐라 치즈', '생크림', '슈레드 치즈', '슈레드치즈', '스트링 치즈', '스트링치즈', '슬라이스 치즈', '슬라이스치즈', '연유', '요거트', '요거트 파우더', '요구르트', '우유얼음', '체다 치즈', '체다치즈', '체더치즈', '치즈', '치즈가루', '큐브치즈', '크림', '크림치즈', '파르메산 치즈', '파르미지아노 치즈', '파마산 치즈', '파마산 치즈 가루', '파마산 치즈가루', '파마산치즈', '파마산치즈가루', '페타치즈', '플레인 요거트', '피자치즈', '하바티', '하바티 치즈', '하바티치즈', '화이트치즈', '휘핑크림']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{egg,gluten,nuts}' FROM unnest(ARRAY['바닐라 아이스크림', '바닐라아이스크림', '아이스크림']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{gluten}' FROM unnest(ARRAY['치즈떡']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{gluten,nuts}' FROM unnest(ARRAY['화이트초코파우더']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{meat,gluten}' FROM unnest(ARRAY['카레여왕 스노우카레']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{meat,seafood,egg,gluten}' FROM unnest(ARRAY['뿌링클 가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy}', '{nuts}' FROM unnest(ARRAY['화이트초콜릿']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy,egg}', '{gluten}' FROM unnest(ARRAY['커스터드 푸딩']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy,egg,gluten}', '{nuts}' FROM unnest(ARRAY['브리오슈 식빵']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy,gluten}', '{egg,nuts}' FROM unnest(ARRAY['미니 크루아상', '크루아상']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{dairy,nuts}', '{}' FROM unnest(ARRAY['누텔라잼', '바질 페스토', '바질페스토']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg}', '{}' FROM unnest(ARRAY['계란물', '계란장', '계란후라이', '깐 메추리알', '달걀 노른자', '메추리알', '삶은 계란', '삶은 달걀', '삶은 메추리알']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg}', '{dairy,gluten,nuts}' FROM unnest(ARRAY['마요네즈', '저당 마요네즈', '하프 마요네즈']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg}', '{meat,seafood,dairy,gluten,nuts}' FROM unnest(ARRAY['마요 소스', '불닭마요소스', '불마요 소스', '스리라차 마요네즈 소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg}', '{seafood,dairy,gluten,nuts}' FROM unnest(ARRAY['타르타르소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg,gluten}', '{}' FROM unnest(ARRAY['에그누들']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg,gluten}', '{dairy,nuts}' FROM unnest(ARRAY['계란과자', '카스테라가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{egg,gluten}', '{meat,seafood}' FROM unnest(ARRAY['꼬지전', '꼬치전']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{}' FROM unnest(ARRAY['감자수제비', '귀리', '귀리밥', '막걸리', '맥주', '메밀국수', '메밀국수면', '메밀막국수면', '메밀면', '메밀부침가루', '미숫가루', '보리', '보리밥', '수제비', '수제비 면', '양조 간장', '양조간장', '양조간장 또는 진간장', '엿기름', '엿기름가루', '오트밀', '오트밀가루', '오트밀크', '퀵오트']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{dairy,egg}' FROM unnest(ARRAY['밀가루 또는 부침가루', '밀가루(부침가루)', '부침가루 또는 밀가루', '부침가루 또는 튀김가루', '치킨튀김가루', '튀김가루 또는 부침가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{dairy,egg,nuts}' FROM unnest(ARRAY['다이제', '또띠아', '모닝빵', '무화과 통밀토스트', '미니 찹쌀도너츠 생지', '바게트', '바게트 또는 크래커', '베이글', '블랙 올리브 브레드', '빵', '빵가루', '사워도우', '사워도우빵', '식빵', '오레오', '오레오분태', '찹쌀꽈배기 생지', '치아바타', '치아바타 빵', '치아바타빵', '크래커', '크루통', '통밀 또띠아', '통밀 식빵', '통밀또띠아', '통밀빵', '트러플 바게트', '피타브레드 or 또띠아', '핫케이크 가루', '핫케이크 믹스', '핫케이크가루', '호밀빵', '호밀사워종', '화덕브레드']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{egg}' FROM unnest(ARRAY['국수', '냉면 사리', '도삭면', '리가토니', '마카로니', '면', '밀가루', '밀떡', '밀면 사리', '소면', '소면 또는 냉면 면', '소면 또는 중면', '숏파스타', '스파게티', '스파게티 면', '스파게티면', '우동 면', '우동면', '우동사리', '중력분', '중면', '중화면', '쫄면', '쫄면 사리', '쫄면사리', '카펠리니', '카펠리니면', '칼국수', '칼국수 면', '칼국수면', '통밀가루', '통밀스파게티면', '튀김 후레이크', '튀김가루', '파르팔레면', '파스타', '파스타 면', '파스타면', '펜네면', '호밀가루']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{meat,seafood}' FROM unnest(ARRAY['간짜장', '간짜장소스', '김치만두', '유니짜장소스', '짜장 소스', '짜장 스프', '짜장가루', '춘장']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{meat,seafood,dairy,egg}' FROM unnest(ARRAY['라면', '라면 분말스프', '라면 사리', '라면 수프', '라면 스프', '라면 후레이크', '라면사리', '라면스프', '불닭볶음탕면', '비빔라면', '비빔면', '사리곰탕면', '신라면', '신라면 로제', '야끼소바', '열라면', '진비빔면', '짜장라면', '짜장라면 스프', '짜파게티', '컵누들 매콤한맛', '컵라면']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{meat,seafood,dairy,nuts}' FROM unnest(ARRAY['고체 카레', '고체카레', '고형 카레', '고형카레', '일본 고체 카레']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{meat,seafood,egg}' FROM unnest(ARRAY['군만두', '냉동만두', '만두']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{meat,seafood,nuts}' FROM unnest(ARRAY['노두유', '노추', '다크 소이소스', '데리야끼 소스', '차오멘소스', '호이신소스']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten}', '{seafood}' FROM unnest(ARRAY['간장 또는 쯔유', '간장소스', '맛간장', '장아찌간장', '초간장', '회간장']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten,honey}', '{dairy,egg,nuts}' FROM unnest(ARRAY['꿀호떡']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{gluten,nuts}', '{dairy,egg}' FROM unnest(ARRAY['피스타치오식빵']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{honey}', '{dairy,egg,gluten,nuts}' FROM unnest(ARRAY['허니머스터드']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{}' FROM unnest(ARRAY['LA갈비', '가브리살', '갈비살', '갈비찜 고기', '고기', '내장모듬', '냉동 삼겹살', '다진 고기', '다진 돼지고기', '다진 소고기', '다짐육', '닭가슴살', '닭다리살', '닭다리정육', '닭똥집', '닭발', '닭안심', '대패 삼겹살', '대패삼겹살', '대패우삼겹', '돼지 등갈비', '돼지 등뼈', '돼지갈비', '돼지고기 다짐육', '돼지고기 등갈비', '돼지고기 등심', '돼지고기 목살', '돼지고기 목전지', '돼지고기 삼겹살', '돼지고기 앞다리살', '돼지고기 오돌뼈', '돼지껍데기', '돼지등갈비', '돼지등뼈', '돼지목뼈', '등갈비', '라드', '라드유', '목살', '무뼈닭발', '부채살', '삼겹살', '삼계탕 육수', '소갈비', '소갈비살', '소고기 갈비', '소고기 갈비살', '소고기 다짐육', '소고기 불고기용', '소고기 스지', '소고기 양지', '아롱사태', '앞다리살 또는 사태', '양지', '오겹살', '오리', '오리 다리', '오리고기', '우삼겹', '잠봉', '잠봉햄', '차돌박이', '통삼겹살', '프로슈토 햄', '하몽', '한우 불고기감', '한우 양지 국거리', '항정살', '홍두깨살']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{dairy,gluten}' FROM unnest(ARRAY['고기 삶은 물', '닭고기 육수', '닭맛 분말육수', '닭한마리 육수', '돼지고기수육 삶은 물', '베이컨', '분말육수 닭맛', '비프스톡', '사골 육수', '사골 육수용 코인', '사골곰탕', '사골국물', '사골육수', '사골육수용 코인', '샌드위치 햄', '소고기 다시다', '소고기 육수', '소고기다시다', '쇠고기 다시다', '스팸', '슬라이스 햄', '슬라이스햄', '차슈', '치킨 스톡', '치킨 파우더', '치킨스톡 분말', '치킨파우더', '캔햄', '통조림햄', '페퍼로니', '햄', '훈제 닭가슴살', '훈제오리', '훈제오리고기']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{gluten}' FROM unnest(ARRAY['고기순대', '닭가슴살면', '돼지족발', '사골 코인 육수', '소불고기', '스테이크', '육회', '족발']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{gluten,nuts}' FROM unnest(ARRAY['갈비찜 국물']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{seafood}' FROM unnest(ARRAY['소고기미역국']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{seafood,dairy,egg,gluten}' FROM unnest(ARRAY['동그랑땡', '동그랑땡 반죽', '떡갈비', '떡갈비 또는 동그랑땡', '메르게즈 소시지', '비엔나 소시지', '비엔나소세지', '비엔나소시지', '소세지', '소시지', '시칠리안 소시지', '프랑크 소시지', '프랑크소시지', '함박스테이크', '후랑크 소시지', '후랑크소시지']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{seafood,egg,gluten}' FROM unnest(ARRAY['분홍 소세지', '분홍 소시지', '분홍소세지', '분홍소시지']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat}', '{seafood,gluten}' FROM unnest(ARRAY['순대', '찰순대']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat,gluten}', '{dairy,egg}' FROM unnest(ARRAY['돈가스', '돈까스', '등심돈까스', '불고기 또는 소고기 곰보빵']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{meat,gluten}', '{seafood,dairy,egg,nuts}' FROM unnest(ARRAY['치킨']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{nuts}', '{}' FROM unnest(ARRAY['견과류', '견과류 분태', '땅콩', '땅콩 소', '땅콩분태', '땅콩잼', '마카다미아', '모듬 견과류', '믹스 견과류', '생땅콩', '슬라이스 아몬드', '아몬드', '아몬드 가루', '아몬드 슬라이스', '아몬드 음료', '아몬드가루', '아몬드슬라이스', '잣', '잣가루', '캐슈너트', '캐슈넛', '통아몬드', '피스타치오', '피칸', '호두', '호두 또는 땅콩']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{nuts}', '{dairy}' FROM unnest(ARRAY['땅콩버터', '펌킨&월넛 스프레드']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{nuts}', '{dairy,gluten}' FROM unnest(ARRAY['아몬드 시리얼']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{nuts}', '{honey}' FROM unnest(ARRAY['호두 정과']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood}', '{}' FROM unnest(ARRAY['가다랑어포', '가리비 관자', '가리비관자', '가쓰오부시', '가오리', '가자미', '갈미조개', '갈치', '갑오징어', '건새우', '게살', '고등어', '고등어 통조림', '골뱅이', '골뱅이 통조림', '관자', '광어', '광어회', '굴', '굴비', '꼬막살', '꽁치통조림', '꽃게', '낙지', '낙지 찐 물', '날치알', '냉동 해물 모둠', '냉동새우', '노바시새우', '다슬기', '대구', '대구포', '대하/생새우', '돔배기', '돔베기', '동죽', '동태', '동태살', '동태포', '마른 오징어', '멍게', '명란', '명엽채', '문어', '민어', '바지락', '바지락살', '밥새우', '백골뱅이', '백합', '백합조개', '병어', '보리굴비', '보리새우', '볼락', '북어채', '삼치', '삼치구이', '상어고기 뼈와 껍질', '새꼬막', '새우', '새우 머리', '새우가루나 멸치가루', '새우머리', '새우젓 국물', '새우젓국물', '생새우', '생새우살', '소라', '숫꽃게', '안키모', '앤초비', '앤초비 올리브', '앤쵸비', '연어', '연어 스테이크', '연어필렛', '오징어', '오징어 실채', '오징어 진미채', '오징어실채', '오징어채', '옥돔', '우렁살', '우렁이', '자숙문어', '장어', '저염명란', '전복', '전복 내장', '전복 찐 물', '전복껍질', '전복내장', '전어', '조개관자', '조갯살', '조기', '조미 오징어', '주꾸미', '쥐포', '진미채', '쭈꾸미', '참소라', '참치', '참치 통조림', '참치캔', '채소 건어물 육수', '코다리', '피라미', '해물', '해물 모둠', '해물 믹스', '해물모둠', '해물믹스', '홍가리비', '홍어', '홍합', '홍합살', '황태', '황태 머리', '황태머리', '황태채', '훈제 연어', '훈제연어', '흰다리새우', '흰살 생선']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood}', '{egg,gluten}' FROM unnest(ARRAY['게맛살', '떡어묵', '맛살', '맛살 또는 크래미', '사각어묵', '어묵꼬치', '크래미', '해물경단']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood}', '{gluten}' FROM unnest(ARRAY['가쓰오팩', '갈치 액젓', '고추참치', '골뱅이 통조림 국물', '골뱅이국물', '국물멸치', '까나리 액젓', '까나리액젓', '꼬막무침', '꽃게 액젓', '꽃게액', '꽃게액젓', '낙지젓갈', '다슬기 삶은 물', '디포리 또는 멸치육수', '멸치', '멸치 다시마 육수', '멸치 다시팩', '멸치 또는 까나리 액젓', '멸치 분말육수', '멸치 액젓', '멸치 육수', '멸치 육수용 분말', '멸치 육수용 코인', '멸치 코인육수', '멸치가루', '멸치고추장볶음', '멸치다시팩', '멸치다싯물', '멸치맛 분말육수', '멸치액', '멸치액젓', '멸치액젓 또는 참치액', '멸치육수', '멸치육수용 분말', '멸치육수용 분말가루', '멸치육수용 코인', '바지락 육수', '백다시', '새우 진액', '새우젓 또는 액젓', '액젓', '어간장', '어간장 또는 참치액', '어묵탕 육수', '오징어젓갈', '일본다시팩', '잔멸치', '잔멸치볶음', '조개 육수', '조개멸치된장', '중멸치', '진미채볶음', '참참치액', '참치 액', '참치 액젓', '참치액', '참치액 또는 꽃게액', '참치액 또는 멸치액젓', '참치액 또는 새우젓', '참치액 또는 액젓', '참치액이나 새우젓 국물', '참치액젓', '폰즈', '피쉬소스', '피시소스', '혼다시', '홍게맛액젓', '홍게백간장', '홍게액젓']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood,egg,gluten}', '{}' FROM unnest(ARRAY['동태전']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood,gluten}', '{}' FROM unnest(ARRAY['국시장국', '새우깡', '새우깡과 건새우 가루', '쯔유']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood,gluten}', '{egg}' FROM unnest(ARRAY['새우튀김', '어묵볶음', '오징어링']) AS n
ON CONFLICT (canonical_name) DO NOTHING;

INSERT INTO mateat_mock.ingredient_tags (canonical_name, contains, may_contain)
SELECT n, '{seafood,gluten}', '{meat,dairy,egg}' FROM unnest(ARRAY['멸치칼국수 라면', '오징어짬뽕 라면']) AS n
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
