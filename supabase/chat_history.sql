-- Account-owned conversations. Additive; recipes and collector tables are untouched.
BEGIN;
GRANT USAGE ON SCHEMA mateat_mock TO authenticated;
CREATE TABLE IF NOT EXISTS mateat_mock.user_chat_threads (
 id uuid PRIMARY KEY, user_id uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users(id) ON DELETE CASCADE,
 title text NOT NULL CHECK(length(title) BETWEEN 1 AND 80),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(id,user_id)
);
CREATE INDEX IF NOT EXISTS user_chat_threads_recent ON mateat_mock.user_chat_threads(user_id,updated_at DESC,id);
CREATE TABLE IF NOT EXISTS mateat_mock.user_chat_messages (
 seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 thread_id uuid NOT NULL, user_id uuid NOT NULL DEFAULT auth.uid() REFERENCES auth.users(id) ON DELETE CASCADE,
 request_id uuid NOT NULL, role text NOT NULL CHECK(role IN ('user','assistant')),
 status text NOT NULL CHECK(status IN ('pending','complete','failed')),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object' AND octet_length(payload::text)<=524288),
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(thread_id,user_id) REFERENCES mateat_mock.user_chat_threads(id,user_id) ON DELETE CASCADE,
 UNIQUE(thread_id,request_id,role)
);
CREATE INDEX IF NOT EXISTS user_chat_messages_recent ON mateat_mock.user_chat_messages(thread_id,seq DESC);
ALTER TABLE mateat_mock.user_chat_threads ENABLE ROW LEVEL SECURITY;
ALTER TABLE mateat_mock.user_chat_messages ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON mateat_mock.user_chat_threads,mateat_mock.user_chat_messages FROM PUBLIC,anon,authenticated;
GRANT SELECT,INSERT,UPDATE ON mateat_mock.user_chat_threads,mateat_mock.user_chat_messages TO authenticated;
GRANT USAGE,SELECT ON SEQUENCE mateat_mock.user_chat_messages_seq_seq TO authenticated;
DROP POLICY IF EXISTS own_chats ON mateat_mock.user_chat_threads;
CREATE POLICY own_chats ON mateat_mock.user_chat_threads FOR ALL TO authenticated
 USING(user_id=(SELECT auth.uid())) WITH CHECK(user_id=(SELECT auth.uid()));
DROP POLICY IF EXISTS own_messages ON mateat_mock.user_chat_messages;
CREATE POLICY own_messages ON mateat_mock.user_chat_messages FOR ALL TO authenticated
 USING(user_id=(SELECT auth.uid())) WITH CHECK(user_id=(SELECT auth.uid()));

CREATE OR REPLACE FUNCTION mateat_mock.chat_list(p_offset integer DEFAULT 0) RETURNS jsonb
 LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE result jsonb;
BEGIN
 IF auth.uid() IS NULL THEN RAISE SQLSTATE 'PT401' USING MESSAGE='로그인이 필요해요.'; END IF;
 IF p_offset<0 OR p_offset>100000 THEN RAISE SQLSTATE 'PT400' USING MESSAGE='목록 위치를 확인해 주세요.'; END IF;
 SELECT jsonb_build_object('threads',coalesce(jsonb_agg(x ORDER BY x.updated DESC,x.id),'[]'::jsonb),'has_more',
 (SELECT count(*)>p_offset+50 FROM mateat_mock.user_chat_threads)) INTO result
 FROM (SELECT t.id,t.title,t.updated_at AS updated,
 (SELECT count(*)::integer FROM mateat_mock.user_chat_messages m WHERE m.thread_id=t.id AND m.role='user') AS turn_count
 FROM mateat_mock.user_chat_threads t ORDER BY t.updated_at DESC,t.id OFFSET p_offset LIMIT 50) x;
 RETURN result;
END $$;
CREATE OR REPLACE FUNCTION mateat_mock.chat_get(p_thread uuid,p_before bigint DEFAULT NULL) RETURNS jsonb
 LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE thread mateat_mock.user_chat_threads; result jsonb;
BEGIN
 SELECT * INTO thread FROM mateat_mock.user_chat_threads WHERE id=p_thread;
 IF thread.id IS NULL THEN RAISE SQLSTATE 'PT404' USING MESSAGE='대화를 찾을 수 없어요.'; END IF;
 SELECT jsonb_build_object('id',thread.id,'title',thread.title,'updated',thread.updated_at,'turns',coalesce(jsonb_agg(
 jsonb_build_object('q',x.q,'fridge',x.fridge,'res',x.response->'res','err',
 CASE WHEN x.status='pending' THEN '처리가 완료되지 않았어요. 다시 질문해 주세요.' ELSE x.response->>'err' END,
 'memory',x.response->'memory','request_id',x.request_id,'seq',x.seq) ORDER BY x.seq),'[]'::jsonb),
 'before',min(x.seq),'has_more',EXISTS(SELECT 1 FROM mateat_mock.user_chat_messages m WHERE m.thread_id=p_thread AND m.role='user' AND m.seq<(SELECT min(z.seq) FROM (SELECT seq FROM mateat_mock.user_chat_messages WHERE thread_id=p_thread AND role='user' AND (p_before IS NULL OR seq<p_before) ORDER BY seq DESC LIMIT 50) z))) INTO result
 FROM (SELECT u.seq,u.request_id,u.payload->>'q' q,u.payload->'fridge' fridge,a.payload response,a.status
 FROM mateat_mock.user_chat_messages u LEFT JOIN mateat_mock.user_chat_messages a ON a.thread_id=u.thread_id AND a.request_id=u.request_id AND a.role='assistant'
 WHERE u.thread_id=p_thread AND u.role='user' AND (p_before IS NULL OR u.seq<p_before) ORDER BY u.seq DESC LIMIT 50) x;
 RETURN result;
END $$;
CREATE OR REPLACE FUNCTION mateat_mock.chat_begin(p_thread uuid,p_request uuid,p_question text,p_fridge boolean DEFAULT false) RETURNS jsonb
 LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE thread mateat_mock.user_chat_threads; prior mateat_mock.user_chat_messages;
BEGIN
 IF auth.uid() IS NULL THEN RAISE SQLSTATE 'PT401' USING MESSAGE='로그인이 필요해요.'; END IF;
 IF p_question IS NULL OR length(trim(p_question)) NOT BETWEEN 1 AND 1200 THEN RAISE SQLSTATE 'PT400' USING MESSAGE='질문을 확인해 주세요.'; END IF;
 INSERT INTO mateat_mock.user_chat_threads(id,title) VALUES(p_thread,left(trim(p_question),64)) ON CONFLICT DO NOTHING;
 SELECT * INTO thread FROM mateat_mock.user_chat_threads WHERE id=p_thread FOR UPDATE;
 IF thread.id IS NULL THEN RAISE SQLSTATE 'PT404' USING MESSAGE='대화를 찾을 수 없어요.'; END IF;
 SELECT * INTO prior FROM mateat_mock.user_chat_messages WHERE thread_id=p_thread AND request_id=p_request AND role='assistant';
 IF prior.seq IS NOT NULL THEN
  IF prior.status='pending' THEN RAISE SQLSTATE 'PT409' USING MESSAGE='이미 접수한 질문이에요. 잠시 후 대화를 다시 열어 주세요.'; END IF;
  RETURN jsonb_build_object('cached',true,'payload',prior.payload);
 END IF;
 UPDATE mateat_mock.user_chat_messages SET status='failed',payload=jsonb_build_object('err','응답이 중단됐어요. 다시 질문해 주세요.') WHERE thread_id=p_thread AND role='assistant' AND status='pending' AND created_at<now()-interval '5 minutes';
 IF EXISTS(SELECT 1 FROM mateat_mock.user_chat_messages WHERE thread_id=p_thread AND role='assistant' AND status='pending') THEN RAISE SQLSTATE 'PT409' USING MESSAGE='이 대화의 이전 질문을 처리 중이에요.'; END IF;
 INSERT INTO mateat_mock.user_chat_messages(thread_id,request_id,role,status,payload) VALUES
 (p_thread,p_request,'user','complete',jsonb_build_object('q',p_question,'fridge',p_fridge)),
 (p_thread,p_request,'assistant','pending','{}');
 UPDATE mateat_mock.user_chat_threads SET updated_at=clock_timestamp() WHERE id=p_thread;
 RETURN jsonb_build_object('cached',false);
END $$;
CREATE OR REPLACE FUNCTION mateat_mock.chat_finish(p_thread uuid,p_request uuid,p_payload jsonb,p_failed boolean DEFAULT false) RETURNS jsonb
 LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF auth.uid() IS NULL THEN RAISE SQLSTATE 'PT401' USING MESSAGE='로그인이 필요해요.'; END IF;
 IF jsonb_typeof(p_payload)!='object' OR octet_length(p_payload::text)>524288 THEN RAISE SQLSTATE 'PT400' USING MESSAGE='대화 저장 크기를 확인해 주세요.'; END IF;
 UPDATE mateat_mock.user_chat_messages SET payload=p_payload,status=CASE WHEN p_failed THEN 'failed' ELSE 'complete' END
 WHERE thread_id=p_thread AND request_id=p_request AND role='assistant' AND status='pending';
 IF NOT FOUND THEN RAISE SQLSTATE 'PT409' USING MESSAGE='저장할 질문을 찾을 수 없거나 이미 저장됐어요.'; END IF;
 UPDATE mateat_mock.user_chat_threads SET updated_at=clock_timestamp() WHERE id=p_thread;
 RETURN jsonb_build_object('saved',true);
END $$;
REVOKE ALL ON FUNCTION mateat_mock.chat_list(integer),mateat_mock.chat_get(uuid,bigint),mateat_mock.chat_begin(uuid,uuid,text,boolean),mateat_mock.chat_finish(uuid,uuid,jsonb,boolean) FROM PUBLIC,anon;
GRANT EXECUTE ON FUNCTION mateat_mock.chat_list(integer),mateat_mock.chat_get(uuid,bigint),mateat_mock.chat_begin(uuid,uuid,text,boolean),mateat_mock.chat_finish(uuid,uuid,jsonb,boolean) TO authenticated;
COMMIT;
NOTIFY pgrst,'reload schema';
