BEGIN;
CREATE OR REPLACE FUNCTION mateat_mock.recipe_mark(p_recipe_id text,p_action text) RETURNS jsonb
LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF auth.uid() IS NULL THEN RAISE SQLSTATE 'PT401' USING MESSAGE='로그인이 필요합니다.';END IF;
 IF p_action NOT IN ('favorite','unfavorite','remove') OR p_action IS NULL THEN RAISE SQLSTATE 'PT400' USING MESSAGE='즐겨찾기 변경 요청을 확인해 주세요.';END IF;
 IF NOT EXISTS(SELECT 1 FROM mateat_mock.recipes WHERE recipe_id=p_recipe_id) THEN RAISE SQLSTATE 'PT404' USING MESSAGE='레시피를 찾을 수 없어요.';END IF;
 IF p_action='favorite' THEN
  INSERT INTO mateat_mock.user_recipes(user_id,recipe_id,favorite,favorite_asked) VALUES(auth.uid(),p_recipe_id,true,true)
  ON CONFLICT(user_id,recipe_id) DO UPDATE SET favorite=true,favorite_asked=true;
 ELSE
  UPDATE mateat_mock.user_recipes SET favorite=false,favorite_asked=true,
   saved_at=CASE WHEN p_action='remove' THEN NULL ELSE saved_at END,
   rating=CASE WHEN p_action='remove' THEN NULL ELSE rating END,
   note=CASE WHEN p_action='remove' THEN NULL ELSE note END
  WHERE user_id=auth.uid() AND recipe_id=p_recipe_id;
 END IF;
 RETURN mateat_mock.my_state();
END $$;
REVOKE ALL ON FUNCTION mateat_mock.recipe_mark(text,text) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION mateat_mock.recipe_mark(text,text) TO authenticated;
COMMIT;
NOTIFY pgrst,'reload schema';
