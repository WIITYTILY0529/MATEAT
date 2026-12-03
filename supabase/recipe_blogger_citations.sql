-- 검색 카드용 투영입니다. 앱에는 레시피 ID와 해당 작성자의 AI 인용수만 노출합니다.
-- 기존 레시피·블로거 원본 데이터와 권한은 유지합니다.
BEGIN;

CREATE OR REPLACE VIEW mateat_mock.recipe_blogger_citations AS
SELECT recipes.recipe_id, roster.ai_briefing_citation_count
FROM mateat_mock.recipes AS recipes
JOIN mateat_mock.source_posts AS posts ON posts.post_id = recipes.post_id
JOIN mateat_mock.blogger_roster AS roster ON roster.blog_id = posts.author_handle
WHERE roster.ai_briefing_citation_count >= 0;

REVOKE ALL ON mateat_mock.recipe_blogger_citations FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON mateat_mock.recipe_blogger_citations TO anon;

COMMIT;
