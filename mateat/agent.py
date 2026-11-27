"""LangGraph: LLM intent -> validated tools -> grounded response -> atomic persistence."""

from typing import TypedDict
import hashlib
import json
import re
import unicodedata
from time import perf_counter
from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from .config import Settings
from .llm import LanguageModel, MiWorkModel
from .models import (
    ChatRequest, ChatResponse, ConfigurationError, DomainError, Execution,
    Intent, Session, VersionConflict,
)
from .repository import DummyRepository, RecipeRepository
from .store import ConversationStore, StateStore
from .tools import ToolExecutor
from .catalog import ReviewedCatalogRepository
from .answer_guard import GroundedExplanation, validate_answer
from .commands import ActionRequest
from .boundaries import validated_effects
from .telemetry import TraceSink, PROMPT_VERSION
from .lifecycle import ReviewRegistry
from .quality import SourceGate
from .rules import profile_data


class TurnState(TypedDict, total=False):
    session: Session
    message: str
    intent: Intent
    execution: Execution
    draft: GroundedExplanation
    input_mode: str


class MateatAgent:
    def __init__(self, repository: RecipeRepository, store: ConversationStore, model: LanguageModel | None, *, ranking_mode: str = "baseline", allow_development_recipes: bool = True, trace_sink: TraceSink | None = None, model_name: str = "adapter_defined", source_gate: SourceGate | None = None):
        self.repository = repository
        self.store = store
        self.model = model
        self.trace_sink = trace_sink or TraceSink()
        self.model_name = model_name
        self.tools = ToolExecutor(repository, ranking_mode=ranking_mode, allow_development_recipes=allow_development_recipes,source_gate=source_gate)
        graph = StateGraph(TurnState)
        graph.add_node("interpret", self._monitored("interpret", self._interpret))
        graph.add_node("execute_tools", self._monitored("execute_tools", self._execute))
        graph.add_node("respond", self._monitored("respond", self._respond))
        graph.add_node("validate_response", self._monitored("validate_response", self._validate_response))
        graph.add_edge(START, "interpret")
        graph.add_edge("interpret", "execute_tools")
        graph.add_edge("execute_tools", "respond")
        graph.add_edge("respond", "validate_response")
        graph.add_edge("validate_response", END)
        self.graph = graph.compile()

    @staticmethod
    def _monitored(stage, handler):
        def run(state):
            try:return handler(state)
            except Exception as exc:
                exc.mateat_stage=stage
                raise
        return run

    def create_session(self, user_id: str) -> Session:
        profile_data(self.repository,user_id)
        return self.store.create_session(user_id)

    def _interpret(self, state: TurnState) -> dict:
        if state.get("intent") is not None:
            return {"intent":Intent.model_validate(state["intent"])}
        if self.model is None:
            raise ConfigurationError("학교 MiWork AI 연결 설정이 필요합니다. MINIAPP_LLM_BASE_URL·MINIAPP_LLM_API_KEY와 모델 접근 권한을 확인해 주세요.")
        intent = self.model.interpret(state["message"], self.tools.context(state["session"],state["message"]))
        return {"intent": Intent.model_validate(intent)}

    def _execute(self, state: TurnState) -> dict:
        # An interpreter can silently omit a declared allergy. Explicit allergy
        # language therefore requires the user's structured profile confirmation.
        # This is a conservative routing guard, not a medical language classifier.
        message=re.sub(r'\s+','',unicodedata.normalize('NFKC',state['message']).casefold())
        if state.get('input_mode')=='chat' and any(word in message for word in
                ('알레르기','알러지','알레르지','알러기','allerg')):
            return {'execution':Execution(kind='validation_error',
                message='알레르기 조건을 먼저 확인해 주세요. 프로필의 제외 알레르기를 직접 저장한 뒤 메뉴를 다시 요청해 주세요. 현재 메뉴와 조리 상태는 변경하지 않았습니다.')}
        session = state["session"].model_copy(deep=True)
        try:
            execution = self.tools.execute(state["intent"], session)
        except DomainError as exc:
            return {"execution": Execution(kind="validation_error", message=str(exc))}
        return {"session": session, "execution": execution}

    def _respond(self, state: TurnState) -> dict:
        execution = state["execution"]
        if execution.needs_answer:
            draft = self.model.answer(execution.data["question"], execution.data)
            return {"draft": GroundedExplanation.model_validate(draft)}
        return {"execution": execution}

    def _validate_response(self, state: TurnState) -> dict:
        execution = state["execution"]
        if execution.needs_answer:
            message, report = validate_answer(state["draft"], execution.data)
            execution.message = message
            execution.data["answer_validation"] = report
            execution.needs_answer = False
            if report["status"] != "passed_limited_checks":
                execution.kind = "answer_guarded"
        return {"execution": execution}

    def chat(self, user_id: str, session_id: str, request: ChatRequest) -> ChatResponse:
        message=request.message.strip()
        if not message:raise DomainError("메시지를 입력해 주세요.")
        identity="chat:v1:"+json.dumps(message,ensure_ascii=False,separators=(",",":"))
        return self._run_turn(user_id,session_id,request.request_id,request.expected_version,message,identity,None,"chat")

    def action(self, user_id: str, session_id: str, request: ActionRequest) -> ChatResponse:
        identity="action:v1:"+json.dumps(request.command.model_dump(mode="json"),sort_keys=True,ensure_ascii=False,separators=(",",":"))
        labels={"search":"메뉴 추천","select":"메뉴 선택","start":"요리 시작","next":"다음 단계","previous":"이전 단계","repeat":"현재 단계 다시","finish":"요리 완료","confirm":"변경 적용","cancel":"변경 취소","skip":"재료 생략 요청","substitute":"재료 대체 요청","set_fridge":"냉장고 설정 변경","save_recipe":"레시피 저장","feedback":"조리 평가 저장","shop":"구매 검색","ingredient_options":"재료 선택지 확인"}
        message={**labels, 'prepare':'재료 준비 확인', 'consume':'재고 수량 차감'}[request.command.action]
        return self._run_turn(user_id,session_id,request.request_id,request.expected_version,message,identity,request.intent(),"action")

    def _run_turn(self,user_id,session_id,request_id,expected_version,message,identity,intent,input_mode):
        started=perf_counter()
        record={"trace_id":str(uuid4()),"request_hash":hashlib.sha256(request_id.encode()).hexdigest()[:16],
                "input_mode":input_mode,"prompt_version":PROMPT_VERSION,"model":self.model_name if input_mode=="chat" else None,
                "policy_version":self.tools.source_gate.policy.version,"status":"error","stage":"load"}
        try:
            try:replay=self.store.replay(session_id,user_id,request_id,identity)
            except VersionConflict:
                # Pre-upgrade records used raw chat text. Only legacy chat responses
                # may satisfy this compatibility branch; never alias an action.
                if input_mode!="chat":raise
                replay=self.store.replay(session_id,user_id,request_id,message)
                if replay is not None and replay.input_mode!="chat":raise VersionConflict("같은 요청 ID를 다른 입력 경로에 사용할 수 없습니다.")
            if replay:
                record.update(status="replayed",stage="replay")
                return replay
            before=self.store.get_session(session_id,user_id)
            if expected_version is not None and expected_version!=before.version:
                raise VersionConflict("세션 버전이 변경됐습니다. 최신 상태를 다시 조회해 주세요.")
            initial={"session":before,"message":message,"input_mode":input_mode}
            if intent is not None:initial["intent"]=intent
            record["stage"]="graph"
            output=self.graph.invoke(initial)
            session=output["session"];execution=output["execution"]
            record.update(action=output["intent"].action,stage="commit",kind=execution.kind,
                          recipe_version=(session.selected_recipe or {}).get("version"))
            response=ChatResponse(session_id=session.id,version=before.version+1,message=execution.message,
                kind=execution.kind,data=execution.data,tool_trace=execution.traces,
                model_mode="deterministic" if input_mode=="action" else self.model.mode,input_mode=input_mode,
                trace={"id":record["trace_id"],"prompt_version":PROMPT_VERSION if input_mode=="chat" else None,
                       "policy_version":record["policy_version"],"model":record["model"]})
            session.history=(session.history+[{"role":"user","content":message},{"role":"assistant","content":response.message}])[-20:]
            try:session=Session.model_validate(session.model_dump())
            except ValueError:raise DomainError("저장할 세션 데이터의 형식과 조리 상태를 확인해 주세요.") from None
            result=self.store.commit_turn(session,before.version,request_id,identity,response,validated_effects(execution.effects))
            record.update(status="committed",stage="complete")
            return result
        except Exception as exc:
            record.update(stage=getattr(exc,"mateat_stage",record["stage"]),error_type=type(exc).__name__)
            raise
        finally:
            record["elapsed_ms"]=round((perf_counter()-started)*1000,3)
            try:self.trace_sink.write(record)
            except Exception:pass  # Observability must not turn a successful commit into a failed response.


def build_agent(
    settings: Settings, *, repository: RecipeRepository | None = None,
    store: ConversationStore | None = None, model: LanguageModel | None = None,
) -> MateatAgent:
    if model is None:
        model = MiWorkModel(settings) if settings.llm_ready else None
    registry=ReviewRegistry(settings.review_registry_path, lazy=settings.persistent_storage_path is not None) if settings.review_registry_path else None
    gate=SourceGate(registry=registry,max_review_age_days=settings.max_review_age_days)
    if repository is None:
        try:
            context_document = None
            if settings.catalog_context_path is not None:
                if settings.catalog_context_path.stat().st_size>8_000_000:raise ValueError("Context too large")
                context_document=json.loads(settings.catalog_context_path.read_text(encoding="utf-8"))
            repository = ReviewedCatalogRepository(settings.catalog_path, mode=settings.catalog_mode,context_document=context_document,gate=gate)
        except (ValueError, OSError):
            raise ConfigurationError("레시피 카탈로그를 읽지 못했습니다. MATEAT_CATALOG_PATH와 JSON 검토 기록을 확인해 주세요.") from None
    if store is None:
        store = StateStore(settings.state_db, lazy=settings.persistent_storage_path is not None)
    return MateatAgent(repository, store, model, ranking_mode=settings.ranking_mode,
                       allow_development_recipes=settings.catalog_mode == "demo",trace_sink=TraceSink(settings.trace_path),model_name=settings.model,source_gate=gate)
