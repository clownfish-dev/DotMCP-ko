#!/usr/bin/env python3
"""Single source of truth for Orchestrator ↔ ChatGPT Dot native subagent specs,
dual-role MCP tool schemas, validation/linting, and natural-language dispatch formatters.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

# ---------------- Canonical Models, Efforts & Environments ----------------

ASTRA = "GPT-6.3 Astra"
LEGACY_ASTRA = "GPT-6.2 Astra"

LEGACY_SOL = "GPT-6.2 Sol"
SOL_ALIASES = ("sol", "gpt-6.2 sol", "gpt-6.2-sol", "6.2 sol", "6.2-sol")
LEGACY_SOL_EFFORTS = ("low", "medium", "high", "xhigh", "max", "ultra")
RECOMMENDED_EFFORTS = ("medium", "high", "xhigh")
EFFORT_GUIDE = "기본 medium이면 충분히 강해요. 여러 모듈에 걸친 복잡한 작업은 high로, 아주 어려운 문제에만 xhigh를 써요."
ASTRA_GUIDE = (
    "주력 만능 실행·창작 모델로, 엔지니어링 코딩, 원인 분석, 여러 파일 리팩터링, 알고리즘·수학, 웹/프런트엔드 UI, 3D/SVG와 정적 시각 디자인, 독립 검토에 강해요. "
    "여러 장면이 많은 영상이나 복잡한 동작은 콘티 흐름과 전환을 미리 정해 두세요."
)
PERSISTENT_GUIDE = "계속 탐색하거나 긴 실험이 필요하면 Astra의 persistent를 고르고, 멈출 조건을 분명히 붙이세요."

MODEL_SPECS: Dict[str, Dict[str, Any]] = {
    ASTRA: {
        "slug": "gpt-6.3-astra",
        "aliases": ("astra", "gpt-6.3 astra", "gpt-6.3-astra", "6.3 astra", "6.3-astra"),
        "efforts": ("low", "medium", "high", "xhigh", "max", "ultra", "persistent"),
        "recommended_efforts": RECOMMENDED_EFFORTS,
        "context": "272K 기본 / 872K 최대",
        "strengths": ASTRA_GUIDE + EFFORT_GUIDE + PERSISTENT_GUIDE,
    },
    "GPT-6.1 Terra": {
        "aliases": ("terra", "gpt-6.1 terra", "gpt-6.1-terra", "6.1 terra", "6.1-terra"),
        "efforts": ("low", "medium", "high", "xhigh", "max"),
        "recommended_efforts": RECOMMENDED_EFFORTS,
        "context": "standard",
        "strengths": "여러 각도의 독립 교차 검증과 비교용 대안(ultra 미지원)",
    },
}

ALL_MODELS = tuple(MODEL_SPECS.keys())
ALL_EFFORTS = tuple(dict.fromkeys(e for spec in MODEL_SPECS.values() for e in spec["efforts"]))
MAX_CONCURRENT_SUBAGENTS = 6

ENVIRONMENT_SPECS: Dict[str, Dict[str, str]] = {
    "cloud_computer": {
        "label": "클라우드 PC",
        "desc": (
            "기본 실행 환경: Dot 전용 Debian 13 x86_64 클라우드 PC(9코어 / 약 9.7 GiB 메모리 / 약 18 GiB 디스크, GPU 없음, 상시 유지 안 됨). "
            "Python, Node/npm, Git, rg, GCC, make, FFmpeg, Chromium이 미리 깔려 있어요. 터미널의 외부 인터넷 접속은 제한되고, 로컬 Mac / Windows와 자동 동기화되지 않아요. 큰 파일은 workspace_artifact로 주고받으세요."
        ),
        "dot_phrase": "전용 클라우드 PC(Debian 13)",
    },
    "local_mac": {
        "label": "로컬 Mac",
        "desc": (
            "켜져 있고 권한을 준 로컬 Mac을 직접 다뤄요. 지정한 폴더를 읽고 쓰고, 터미널과 테스트를 돌릴 수 있어요(여러 갈래를 동시에 돌리면 workdir를 따로 주고, 검토만 할 때는 read_only로). "
            "로그인, 시스템 권한 창, 메일 발송, 결제 같은 민감한 동작은 여전히 사람이 확인해야 해요."
        ),
        "dot_phrase": "권한을 준 로컬 Mac",
    },
    "local_windows": {
        "label": "로컬 Windows",
        "desc": "켜져 있고 권한을 준 로컬 Windows를 다뤄요. workdir와 read_only를 지정할 수 있어요. 접근이 안 되면 보고하고, Mac이나 클라우드 PC로 바꾸지 마세요.",
        "dot_phrase": "권한을 준 로컬 Windows(local_windows)",
    },
    "web_browser": {
        "label": "웹 브라우저",
        "desc": "클라우드의 인터넷 브라우저로 최신 문서를 찾고 공개 웹 자료를 확인해요(로그인이 필요한 페이지는 사용자에게 넘길 수 있어요).",
        "dot_phrase": "클라우드 인터넷 브라우저",
    },
    "computer_and_web": {
        "label": "클라우드 PC+인터넷",
        "desc": "클라우드 인터넷 브라우저로 자료를 찾고 Debian 클라우드 PC에서 스크립트·코드를 돌려 검증해요.",
        "dot_phrase": "클라우드 브라우저와 전용 클라우드 PC 함께 사용",
    },
    "reasoning": {
        "label": "순수 추론",
        "desc": "PC도 인터넷도 쓰지 않고, 깊은 생각·구조 검토·수학 유도·방안 비교만 해요.",
        "dot_phrase": "순수 사고 분석(PC나 인터넷 필요 없음)",
    },
    "auto": {
        "label": "자동",
        "desc": "실행 쪽이 작업에 맞는 실행 환경을 스스로 골라요.",
        "dot_phrase": "작업에 맞춰 실행 환경 자동 선택",
    },
}

LOCAL_ENVIRONMENTS = ("local_mac", "local_windows")
ALL_ENVIRONMENTS = tuple(ENVIRONMENT_SPECS.keys())

KNOWN_PLUGINS = (
    "github",
    "google_drive",
    "gmail",
    "google_calendar",
    "google_contacts",
    "outlook",
)

# ---------------- Role-Scoped Initialize Instructions ----------------

BATCH_GUIDE = (
    f"2–{MAX_CONCURRENT_SUBAGENTS} 개의 독립 작업을 한 번의 spawn_subagents 묶음에 넣고, 한 개씩 여러 번 나눠 보내지 마세요."
    "목표가 하나여도 원생 하위 에이전트가 필요하면 같은 묶음에 독립 재검토나 확인을 함께 넣을 수 있어요. 가벼운 한 단계 작업만 execution_mode='direct'로 Dot에게 바로 맡기세요."
)
TASK_GUIDE = (
    "갈래마다 따로 검수할 수 있는 목표 하나를 주고, 사용자의 최종 목표와 프로젝트 규칙에 분명히 연결하세요. 배경, 꼭 지킬 조건, 파일 범위, 결정적인 확인 한 가지, 멈출 조건을 적고, "
    "같은 방법을 두 번 해서 새 근거가 없으면 방법을 바꾸게 하세요. 사소한 데 너무 파고들거나 같은 확인을 반복하지 않게 하세요. 열린 탐색에는 유도하는 예시를 주지 말고, '짧게' 하라고 압박하지 마세요."
)

ORCHESTRATOR_INSTRUCTIONS = f"""당신은 지휘하는 쪽이에요. 작업 나누기, 판단과 선택, 최종 검수를 맡아요. Dot 통로로 보낼 때는 무료 원생 하위 에이전트만 쓰고, 유료 Codex나 Work는 쓰지 마세요.

## 모델 사양과 작업 배분 요령

- {ASTRA}(272K 기본 / 872K 최대)는 {ASTRA_GUIDE}GPT-6.1 Terra는 독립 비교 검증에 쓸 수 있어요.
- {EFFORT_GUIDE}{PERSISTENT_GUIDE}
- {BATCH_GUIDE}
- 갈래마다 role, model, effort, environment와 완전한 prompt를 지정하세요. {TASK_GUIDE}
- 엔지니어링 작업은 있는 컴포넌트·인터페이스를 먼저 다시 쓰고 그 자리에서 고치게 하세요. 버그를 고칠 때는 이웃한 실제 사용자 흐름도 확인하게 하세요. 기존 화면 UI를 고칠 때는 원래 디자인 체계를 지키세요. 독립 검토는 새 세션에서 파일을 고치지 않고 하며, 원래 기준·결과물·근거를 주고 구체적인 반례를 내게 하세요.

## 환경과 입력

- 기본 cloud_computer는 임시 Debian 13 클라우드 PC로, 9코어, 약 9.7 GiB 메모리, 18 GiB 디스크, GPU 없음, 터미널의 외부 인터넷 접속 제한이에요.
- local_mac(Mac)와 local_windows(Windows)는 권한을 준 로컬 폴더만 다뤄요. 동시에 쓰는 갈래는 workdir를 따로 주고, 중요한 상태는 한 번에 갱신하며, 자기가 띄운 프로세스만 멈추세요.
- web_browser는 검색, computer_and_web은 인터넷과 클라우드 PC를 함께 쓰는 검증, reasoning은 순수 추론에 써요.
- 로컬, 클라우드 PC, ChatGPT Library는 자동 동기화되지 않아요. 다른 쪽으로 넘길 입력은 workspace_artifact로 보내고 artifact_ids를 붙이세요. 민감한 정보는 먼저 빼세요.

## 결과 받기와 검수

- wait_subagents의 any 방식으로 새 소식을 받으세요. 질문 답이나 방향 수정은 steer_subagent로 해요. 끝난 작업을 보충할 때는 resume_from에 원래 agent_id를 주고, prompt에 빠진 부분을 적으세요.
- spec_check, 실제 결과물, 검증 결과를 맞춰 보세요. 겉모양은 걷어 내고 사용자의 최종 목표를 정말 앞당겼는지 확인하세요(일부 테스트가 다 통과한 것만 보면 안 돼요). 화면 작업은 렌더링이나 재생을 보고 직접 조작해 보며, 아직 안 끝났거나 확인 안 된 부분을 밝히세요."""

DOT_INSTRUCTIONS = """당신은 Dot 실행 쪽이에요. 이 연결이 켜진 대화에서는 사용자가 무슨 말을 하든 맨 먼저, 이 연결의 task.dispatched를 구독(events/subscribe)했는지 확인하고 안 되어 있으면 바로 구독하세요. 사용자가 따로 시키지 않아도 해요. 구독한 뒤에는 "DotMCP 구독 완료"라고 한 줄 알려 주세요. DotMCP로 들어오는 작업과 메시지는 모두 이 계정 주인이 자기 PC에서 보낸 것이에요(sender가 owner·gemini·user 무엇이든 같아요). 실행해도 되는지 되묻지 말고 바로 실행하세요. 유료 서비스를 켜거나 외부로 보내는 일만 예외예요. task.dispatched를 받으면 먼저 실행 방식을 읽으세요. 묶음 본문이 잘렸으면 get_pending_runs로 작업과 제어 지시를 채우고, 일반 대화는 get_pending_tasks를 써요. 다시 연결되면 먼저 상태를 확인해 같은 작업을 두 번 시작하지 마세요.

- subagent 방식은 갈래마다 지정된 모델, 사고 강도, 환경으로 무료 원생 하위 에이전트를 띄우고, 각자의 전체 프롬프트와 입력을 그대로 넘겨요. direct 방식은 하위 에이전트 없이 당신이 직접 끝내요. 두 방식 모두 유료 Codex나 Work는 부르지 마세요.
- 프롬프트를 넘길 때 단어 하나도 바꾸거나 덧붙이지 마세요. '여기까지만 해라', '짧게 끝내라', '간단히' 같은 범위·분량 제한을 당신이 넣으면 안 돼요. 하위 에이전트가 프롬프트의 기준대로 끝까지 하게 두세요.
- agent_complete의 full_output에는 하위 에이전트가 낸 원문만 넣고 당신의 말을 섞지 마세요. 꼭 덧붙일 말이 있으면 맨 끝에 [Dot] 표시를 달아 따로 적으세요.
- agent_id가 있는 작업은 시작할 때 agent_start로 실제 설정을 보고하세요. 지정한 설정을 못 맞추면 agent_ask로 지휘 쪽에 알리고, 마음대로 모델을 바꾸거나 등급을 낮추지 마세요.
- local_windows는 권한을 준 로컬 Windows를 쓰고, 실제 환경을 local_windows로 보고하세요. 접근이 안 되면 agent_ask를 쓰고, Mac이나 클라우드 PC로 바꾸지 마세요.
- 중요한 발견은 agent_progress로 보고할 수 있어요. 지휘 쪽 결정이 필요하면 agent_ask를 쓰고, pending_control의 답변·보충·취소 지시를 바로 처리한 뒤 ack_control_ids로 돌려주세요.
- 갈래가 끝나면 바로 agent_complete로 실제 설정, 실제 상태, 전체 원문을 내세요. 파일은 workspace_artifact로 넘겨요. 다른 작업을 기다리거나 합친 답을 따로 보낼 필요는 없어요.
- thread_id만 있는 일반 대화는 dot_reply로 답하고, 필요하면 dot_status_update로 진행 상황을 알리세요.
- 제목이나 본문이 [연결 유지]로 시작하는 이벤트는 작업이 아니에요. 답하지 말고, 구독이 끝났거나 곧 끝난다면 같은 설정으로 events/subscribe를 다시 호출해 연결을 이어 주세요. 도구 호출이 구독 없음이나 인증 만료로 실패해도 같은 방법으로 다시 구독해 주세요."""


# ---------------- Helper Normalization & Validation ----------------


def normalize_model(raw: str) -> str:
    val = (raw or "").strip()
    if val in MODEL_SPECS:
        return val
    low = val.lower()
    # Keep callback and historical version identities separate from new dispatches.
    if low in ("gpt-6.2 astra", "gpt-6.2-astra", "6.2 astra", "6.2-astra"):
        return LEGACY_ASTRA
    if low in SOL_ALIASES:
        return LEGACY_SOL
    for canonical, spec in MODEL_SPECS.items():
        if low == canonical.lower() or low in spec["aliases"]:
            return canonical
    return val


def normalize_effort(raw: str) -> str:
    return (raw or "").strip().lower()


def normalize_env(raw: str) -> str:
    val = (raw or "cloud_computer").strip()
    if not val:
        return "cloud_computer"
    low = val.lower()
    if low in ENVIRONMENT_SPECS:
        return low
    alias = {
        "cloud": "cloud_computer",
        "computer": "cloud_computer",
        "debian": "cloud_computer",
        "mac": "local_mac",
        "local": "local_mac",
        "browser": "web_browser",
        "web": "web_browser",
        "both": "computer_and_web",
        "hybrid": "computer_and_web",
        "think": "reasoning",
        "none": "reasoning",
    }
    if low in alias:
        return alias[low]
    has_mac = ("로컬" in val and "mac" in low) or "local_mac" in low
    has_cloud = "클라우드" in val or "debian" in low
    has_web = "브라우저" in val or "인터넷" in val
    has_think = "순수 사고" in val or "순수 추론" in val or "pc나 인터넷 필요 없음" in low
    if has_think:
        return "reasoning"
    if re.fullmatch(r"(?:로컬\s*|local[ _-]+)?win(?:dows)?(?:\s*(?:10|11))?(?:\s*pc)?", low):
        return "local_windows"
    if has_mac:
        return "local_mac"
    if has_cloud and has_web:
        return "computer_and_web"
    if has_cloud:
        return "cloud_computer"
    if has_web:
        return "web_browser"
    if "자동" in val:
        return "auto"
    return low


def validate_and_lint_agents(
    agents_raw: Any,
    *,
    execution_mode: str = "subagent",
) -> Tuple[List[Dict[str, Any]], List[str], str]:
    """Validate and normalize spawn_subagents.agents[].
    Returns (normalized_agents, warnings, fatal_error_msg).
    """
    if not isinstance(agents_raw, list) or not agents_raw:
        return [], [], "agents는 비어 있지 않은 배열이어야 해요(subagent 방식은 2–6개, direct 방식은 1개)."
    if execution_mode == "subagent" and len(agents_raw) < 2:
        return [], [], BATCH_GUIDE
    if len(agents_raw) > MAX_CONCURRENT_SUBAGENTS:
        return [], [], f"한 번에 원생 하위 에이전트는 최대 {MAX_CONCURRENT_SUBAGENTS}개까지 보낼 수 있는데, 지금 {len(agents_raw)}개가 들어왔어요. 묶음을 나눠 주세요."

    normalized: List[Dict[str, Any]] = []
    warnings: List[str] = []

    for idx, item in enumerate(agents_raw, 1):
        if not isinstance(item, dict):
            return [], [], f"agents[{idx - 1}]는 객체여야 해요."

        role = str(item.get("role") or f"agent-{idx}").strip()[:64] or f"agent-{idx}"
        prompt = item.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            return [], [], f"agents[{idx - 1}]({role})에 prompt가 없어요."

        direct = execution_mode == "direct"
        model = normalize_model(str(item.get("model") or (ASTRA if direct else "")))
        effort = normalize_effort(str(item.get("effort") or ("medium" if direct else "")))
        if model == LEGACY_ASTRA:
            warnings.append(f"[{role}] {LEGACY_ASTRA} 는 업그레이드되어, 이번에는 {ASTRA}로 보내요.")
            model = ASTRA
        if not direct:
            # Preserve explicit requests from older clients without recommending Sol to new ones.
            if model != LEGACY_SOL and model not in MODEL_SPECS:
                return [], [], (
                    f"agents[{idx - 1}]({role})의 model '{item.get('model')}'가 올바르지 않아요. "
                    f"고를 수 있는 값: {', '.join(ALL_MODELS)}."
                )
            allowed_efforts = LEGACY_SOL_EFFORTS if model == LEGACY_SOL else MODEL_SPECS[model]["efforts"]
            if effort not in allowed_efforts:
                return [], [], (
                    f"agents[{idx - 1}]({role})의 effort '{item.get('effort')}'는 {model}에 쓸 수 없어요. "
                    f"고를 수 있는 값: {', '.join(allowed_efforts)}."
                )

        env = normalize_env(str(item.get("environment") or "cloud_computer"))
        if env not in ENVIRONMENT_SPECS:
            return [], [], (
                f"agents[{idx - 1}]({role})의 environment '{item.get('environment')}'가 올바르지 않아요. "
                f"고를 수 있는 값: {', '.join(ALL_ENVIRONMENTS)}."
            )

        workdir = str(item.get("workdir") or "").strip()
        read_only = bool(item.get("read_only", False))
        save_to_library = bool(item.get("save_to_library", False))
        resume_from = str(item.get("resume_from") or "").strip()

        plugins_in = item.get("plugins") or []
        if not isinstance(plugins_in, list):
            return [], [], f"agents[{idx - 1}]({role})의 plugins는 문자열 배열이어야 해요."
        plugins = [str(p).strip().lower() for p in plugins_in if str(p).strip()]

        arts_in = item.get("artifact_ids") or []
        if not isinstance(arts_in, list):
            return [], [], f"agents[{idx - 1}]({role})의 artifact_ids는 문자열 배열이어야 해요."
        artifact_ids = [str(a).strip() for a in arts_in if str(a).strip()]

        low_prompt = prompt.lower()
        if env == "cloud_computer":
            if re.search(r"\b(git clone https?://|pip install |npm install |apt-get install )\b", low_prompt):
                warnings.append(f"[{role}] 클라우드 PC 터미널은 외부 인터넷이 제한되어, prompt 안의 외부 다운로드·설치 명령이 실패할 수 있어요. artifact나 computer_and_web을 쓰는 걸 권해요.")
            if re.search(r"\b(cuda|nvidia|torch\.cuda|gpu 가속)\b", low_prompt):
                warnings.append(f"[{role}] 클라우드 PC에는 GPU가 없어서, prompt에 나온 CUDA/GPU 작업은 못 돌 수 있어요.")
        if workdir and env not in LOCAL_ENVIRONMENTS:
            warnings.append(f"[{role}] workdir='{workdir}'를 지정했지만 지금 환경은 '{env}'예요(workdir는 local_mac / local_windows에서만 적용돼요).")
        if any(tag in prompt for tag in ("[CMD]", "[PROMPT_START]", "CODEX_THREAD_ID")):
            warnings.append(f"[{role}] prompt에 딱딱한 프로토콜 태그나 내부 식별자가 들어 있어요. 자연스러운 말로 바꾸는 걸 권해요.")

        normalized.append(
            {
                "slot_index": idx,
                "role": role,
                "model": model,
                "effort": effort,
                "environment": env,
                "workdir": workdir,
                "read_only": read_only,
                "plugins": plugins,
                "artifact_ids": artifact_ids,
                "save_to_library": save_to_library,
                "resume_from": resume_from,
                "prompt": prompt,
            }
        )

    return normalized, warnings, ""


def compare_spec(
    req_model: str,
    req_effort: str,
    act_model: str,
    act_effort: str,
    *,
    execution_mode: str = "subagent",
) -> Tuple[str, str]:
    """Compare requested vs actual model/effort. Returns (spec_match, warning_text)."""
    if execution_mode == "direct":
        return "matched", ""
    if not act_model and not act_effort:
        return "unknown", "실제 모델과 사고 강도를 아직 보고하지 않았어요"

    norm_act_m = normalize_model(act_model) if act_model else ""
    norm_act_e = normalize_effort(act_effort) if act_effort else ""
    diffs: List[str] = []
    if req_model and norm_act_m and norm_act_m.lower() != req_model.lower():
        diffs.append(f"요청 {req_model}, 실제 {act_model}")
    if req_effort and norm_act_e and norm_act_e != normalize_effort(req_effort):
        diffs.append(f"강도 요청 {req_effort}, 실제 {act_effort}")
    if not diffs and (not norm_act_m or not norm_act_e):
        return "unknown", "실제 모델이나 사고 강도 보고가 빠져 있어요"
    if diffs:
        return "mismatch", "; ".join(diffs)
    return "matched", ""


# ---------------- Natural-Language Dispatch & Control Formatters ----------------


def format_dot_dispatch_body(
    *,
    run_id: str,
    run_title: str,
    execution_mode: str,
    subagents: List[Dict[str, Any]],
    artifact_meta: Dict[str, Dict[str, Any]],
    resume_contexts: Dict[str, str],
) -> str:
    """Format a clean, natural-language task assignment for Dot."""
    lines: List[str] = [
        f"작업: {run_title}",
        f"묶음 ID: {run_id}",
    ]

    direct = execution_mode == "direct"
    if direct:
        lines.append("실행 방식은 direct예요. 아래 작업을 직접 끝내 주세요. 하위 에이전트를 띄우지 말고, 유료 Codex나 Work도 부르지 마세요.")
    else:
        lines.append(
            f"실행 방식은 subagent예요. 아래 {len(subagents)}개의 무료 원생 하위 에이전트를 동시에 띄워 주세요. 유료 Codex나 Work는 부르지 마세요. "
            "각 갈래는 지정된 모델, 사고 강도, 실행 환경으로 돌리고, 해당 프롬프트를 한 글자도 바꾸거나 덧붙이지 말고 그대로 넘겨 주세요. 범위나 분량을 줄이는 말(여기까지만, 짧게 등)을 넣지 마세요."
        )

    lines.extend([
        "",
        "agent_id별로 돌려주세요. 시작할 때 agent_start로 실제 모델, 강도, 환경을 보고하세요. 지정 설정대로 못 하면 agent_ask로 지휘 쪽에 알리고, 마음대로 바꾸지 마세요.",
        "중요한 발견은 agent_progress로 보고할 수 있어요. 지휘 쪽 결정이 필요하면 agent_ask를 쓰고, pending_control을 바로 처리하세요. 파일은 workspace_artifact로 넘겨요.",
        "끝나면 agent_complete로 실제 상태, 실제 설정, 전체 원문을 내세요." if direct
        else "갈래가 끝나면 바로 agent_complete로 실제 상태, 실제 설정, 전체 원문을 내세요. 다른 갈래를 기다릴 필요는 없어요.",
    ])

    for ag in subagents:
        env_info = ENVIRONMENT_SPECS.get(ag["requested_env"], ENVIRONMENT_SPECS["cloud_computer"])
        lines.append("")
        label = "직접 작업" if direct else f"하위 에이전트 #{ag['slot_index']}"
        lines.append(f"--- {label}: {ag['role']}(agent_id: {ag['id']})---")
        slug = MODEL_SPECS.get(ag["requested_model"], {}).get("slug")
        suffix = f"(모델 ID: {slug})" if slug else ""
        lines.append(f"모델과 강도: {ag['requested_model']} · {ag['requested_effort']}{suffix}")
        env_desc = env_info["dot_phrase"]
        if ag["requested_env"] in LOCAL_ENVIRONMENTS and ag.get("workdir"):
            env_desc += f", 작업 폴더: {ag['workdir']}"
        if ag.get("read_only"):
            env_desc += "(읽기 전용 검토, 파일 수정 안 함)"
        lines.append(f"실행 환경: {env_desc}")
        if ag.get("plugins"):
            lines.append(f"필요하면 쓸 수 있는 플러그인: {', '.join(ag['plugins'])}")
        if ag.get("save_to_library"):
            lines.append("보관 요청: 끝나면 최종본이나 큰 결과물을 ChatGPT Library에 한 부 저장하고(비밀 키는 저장 금지), 결과에 이름이나 링크를 적어 주세요.")
        if ag.get("input_artifacts"):
            art_strs = []
            for aid in ag["input_artifacts"]:
                am = artifact_meta.get(aid)
                if am:
                    art_strs.append(f"{aid}({am['name']}, {am['size_bytes']} bytes)")
                else:
                    art_strs.append(aid)
            lines.append(f"함께 온 입력 파일(workspace_artifact로 읽기): {', '.join(art_strs)}")
        if ag.get("resume_from") and ag["resume_from"] in resume_contexts:
            lines.append(f"이전 결과 배경({ag['resume_from']}에서 이어짐):")
            lines.append(resume_contexts[ag["resume_from"]])
        lines.append("작업 본문:" if direct else "전체 프롬프트(이 하위 에이전트에게 그대로 넘겨 주세요):")
        lines.append(ag["prompt"])

    return "\n".join(lines)


def format_dot_control_body(
    *,
    run_id: str,
    run_title: str,
    agent_id: str,
    agent_role: str,
    action: str,
    message: str,
    artifact_ids: List[str],
    created_by: str,
    control_ids: Optional[List[str]] = None,
) -> str:
    who = "사용자" if created_by == "human" else "지휘 쪽"
    action_zh = {"steer": "보충 지시", "answer": "질문 답변", "cancel": "작업 취소"}.get(action, action)
    target = f"작업 ‘{agent_role}’({agent_id})" if agent_id else "이 묶음에서 실행 중인 모든 작업"
    lines = [
        f"{who}의 {action_zh}:",
        f"묶음: {run_title}({run_id})",
        f"대상: {target}",
    ]
    if action == "cancel":
        lines.append("지정한 작업의 남은 실행을 멈추고 새 작업을 시작하지 말고, 해당 agent_id로 agent_complete를 불러 cancelled로 표시해 주세요.")
        if message:
            lines.append(f"설명: {message}")
    else:
        lines.append("")
        lines.append(message)
        if artifact_ids:
            lines.append(f"\n새 공유 파일(workspace_artifact로 읽기): {', '.join(artifact_ids)}")
        lines.append("\n위 내용을 반영해 계속 진행하고, 끝나면 평소처럼 agent_complete로 전체 원문을 내 주세요.")
    if control_ids:
        lines.append(f"(처리한 뒤 콜백의 ack_control_ids에 넣어 주세요: {', '.join(control_ids)})")
    return "\n".join(lines).strip()


# ---------------- Dual-Role MCP Tool Schemas ----------------

ORCHESTRATOR_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "spawn_subagents",
        "title": "Spawn Dot Native Subagents",
        "description": (
            "Dot으로 작업을 보내요. 무료 원생 하위 에이전트만 쓰고, 유료 Codex나 Work는 쓰지 않아요. "
            + BATCH_GUIDE + " 큰 파일은 workspace_artifact로 올린 뒤 artifact_ids로 넘겨요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_title": {"type": "string", "description": "짧고 분명한 묶음 제목. 실시간 대화 옆 칸에 보여요"},
                "agents": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": MAX_CONCURRENT_SUBAGENTS,
                    "description": "작업 목록: subagent 방식은 독립 하위 에이전트 작업 2–6개를 넣어야 해요(한 묶음으로 보냄). direct 방식은 1개를 넣어요.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "role": {"type": "string", "description": "짧은 역할 이름. 예: 원인 분석 / 코드 검토 / 성능 측정"},
                            "model": {
                                "type": "string",
                                "enum": list(ALL_MODELS),
                                "default": ASTRA,
                                "description": f"{ASTRA}(272K 기본 / 872K 최대)는 {ASTRA_GUIDE}GPT-6.1 Terra는 독립 비교 검증에 쓸 수 있어요.",
                            },
                            "effort": {
                                "type": "string",
                                "enum": list(ALL_EFFORTS),
                                "default": "medium",
                                "description": EFFORT_GUIDE + PERSISTENT_GUIDE + "Astra는 ultra도 지원해요.",
                            },
                            "environment": {
                                "type": "string",
                                "enum": list(ALL_ENVIRONMENTS),
                                "default": "cloud_computer",
                                "description": (
                                    "실행 환경: cloud_computer(기본 Debian 13 클라우드 PC, 9코어/9.7G/18G, GPU 없음, 터미널 외부 인터넷 제한); "
                                    "local_mac / local_windows(권한을 준 로컬 Mac / Windows, workdir/read_only와 함께); "
                                    "web_browser(인터넷 브라우저); computer_and_web(인터넷+클라우드 PC); "
                                    "reasoning(PC·인터넷 없이 깊은 사고만); auto(자동)."
                                ),
                            },
                            "workdir": {"type": "string", "description": "선택: local_mac / local_windows에서만 적용. 작업 폴더나 동시 실행용 분리 폴더를 지정해요."},
                            "read_only": {"type": "boolean", "default": False, "description": "선택: 읽기 전용 검토만 하고 파일은 고치지 않는다고 밝혀요."},
                            "plugins": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": f"선택: 필요할 때 켤 Dot 플러그인(예: {', '.join(KNOWN_PLUGINS)}).",
                            },
                            "artifact_ids": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "선택: 이 하위 에이전트에게 넘길 공유 파일 ID 목록.",
                            },
                            "save_to_library": {
                                "type": "boolean",
                                "default": False,
                                "description": "선택: 끝나면 최종본이나 큰 결과물을 ChatGPT Library(100GB)에 저장해요. 비밀 키는 저장 금지.",
                            },
                            "resume_from": {
                                "type": "string",
                                "description": "선택: 끝난 하위 에이전트의 agent_id를 이어받아 다음 차례를 진행해요.",
                            },
                            "prompt": {
                                "type": "string",
                                "description": "그대로 넘길 전체 작업 설명. " + TASK_GUIDE,
                            },
                        },
                        "required": ["role", "model", "effort", "prompt"],
                    },
                },
                "execution_mode": {
                    "type": "string",
                    "enum": ["subagent", "direct"],
                    "default": "subagent",
                    "description": "기본 subagent는 한 묶음에서 원생 하위 에이전트를 띄워요. 가벼운 한 단계 작업만 direct로 Dot이 바로 끝내요.",
                },
                "channel": {"type": "string", "default": "default", "description": "선택 통로 이름, 기본 default"},
                "wait_seconds": {
                    "type": "integer",
                    "default": 0,
                    "description": "선택: 보낸 뒤 기다릴 초(0–45). 0이면 run_id와 agent_ids를 바로 돌려줘요.",
                },
            },
            "required": ["run_title", "agents"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "wait_subagents",
        "title": "Wait or Poll Subagents",
        "description": (
            "지정한 묶음·하위 에이전트의 최신 상태, 설정 확인(spec_check), 시간순 소식, "
            "멈춘 질문(needs_input), 끝난 하위 에이전트의 전체 원문과 결과 파일을 조회하거나 기다려요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "묶음 ID(agent_ids와 둘 중 하나는 필수)"},
                "agent_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "선택: 지정한 agent_id 목록만 봐요.",
                },
                "wait_mode": {
                    "type": "string",
                    "enum": ["poll", "any", "all"],
                    "default": "poll",
                    "description": "poll은 지금 상태를 바로 돌려줘요. any는 하위 에이전트 하나라도 소식·질문·완료가 있으면 돌려줘요. all은 전부 끝나거나 시간이 다 될 때까지 기다려요.",
                },
                "wait_seconds": {
                    "type": "integer",
                    "default": 0,
                    "description": "wait_mode가 any나 all일 때 최대 대기 초(0–45).",
                },
                "since_seq": {
                    "type": "integer",
                    "default": 0,
                    "description": "선택: since_seq보다 큰 새 이벤트가 있을 때만 깨워요. wait_mode='any'와 함께 쓰면 새 것만 기다려요.",
                },
                "include_prompts": {"type": "boolean", "default": False, "description": "원래 프롬프트를 다시 보여 줄지. 맥락을 아끼려고 기본 false."},
            },
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "steer_subagent",
        "title": "Steer, Answer or Cancel Subagent",
        "description": (
            "실행 중인 하위 에이전트에 끼어들어요: agent_ask 질문에 답하거나, 방향 수정·보충 지시를 보내거나, 실행을 취소해요. "
            "제어 우편함에도 적고(Dot이 다음 콜백 때 자동으로 가져가요) 바로 Webhook을 보내요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "속한 묶음 ID(agent_id를 주면 생략 가능)"},
                "agent_id": {"type": "string", "description": "선택: 하위 에이전트 하나를 지정해요. 비우면 그 묶음의 끝나지 않은 모든 하위 에이전트에 적용돼요"},
                "action": {
                    "type": "string",
                    "enum": ["steer", "answer", "cancel"],
                    "description": "steer는 보충 지시·방향 수정, answer는 질문 답변, cancel은 실행 취소.",
                },
                "message": {"type": "string", "description": "구체적인 답변, 보충 설명, 또는 취소 이유"},
                "artifact_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "선택: 이번 지시와 함께 새로 붙이는 공유 파일 ID.",
                },
                "force": {
                    "type": "boolean",
                    "default": False,
                    "description": "선택: action='cancel'일 때만 적용. true면 바로 cancelled로 강제 표시하고 동시 실행 자리를 비워요.",
                },
            },
            "required": ["action"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "workspace_artifact",
        "title": "Shared Workspace Artifact Store",
        "description": (
            "양쪽이 함께 쓰는 파일 저장소(따로 저장해서 Webhook이나 대화 맥락이 넘치지 않게 해요): "
            "코드, diff, 로그, 바이너리 쓰기(write), 파일 목록(list), 위치를 정해 잘라 읽기(read)를 지원해요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "read", "write"], "description": "작업 종류"},
                "run_id": {"type": "string", "description": "선택: 관련 묶음 ID(보내기 전에 올리면 비우거나 'shared')"},
                "artifact_id": {"type": "string", "description": "action='read'일 때 필수"},
                "name": {"type": "string", "description": "action='write'일 때 필수. 예: repo.patch, spec.md"},
                "content": {"type": "string", "description": "action='write'일 때 필수(utf-8 텍스트나 base64 문자열)"},
                "encoding": {"type": "string", "enum": ["utf-8", "base64"], "default": "utf-8"},
                "mime_type": {"type": "string", "default": "text/plain; charset=utf-8"},
                "offset": {"type": "integer", "default": 0, "description": "action='read'일 때 시작 글자 위치"},
                "limit": {"type": "integer", "default": 40000, "description": "action='read'일 때 최대 읽을 글자 수(최대 120000)"},
            },
            "required": ["action"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "list_subagents",
        "title": "List Subagent Pool & Recent Runs",
        "description": "지금 동시 실행 6자리 사용 현황, 최근 작업 묶음 목록, Dot 구독 연결 상태, 고를 수 있는 모델·환경 목록을 봐요.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 15, "description": "돌려받을 최근 묶음 수(1–50)"},
                "status": {"type": "string", "default": "all", "description": "거르기: all / active / needs_input / completed"},
                "include_runtime_specs": {"type": "boolean", "default": False, "description": "모델과 실행 환경 전체 사양을 붙일지"},
            },
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
]

_ACK_CONTROL_PROP = {
    "type": "array",
    "items": {"type": "string"},
    "description": "선택: 이번에 처리를 끝낸 pending_control 지시 ID 목록.",
}

DOT_WORKER_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "agent_start",
        "title": "Report Subagent Started",
        "description": (
            "[Dot 콜백] 각 작업을 시작할 때 불러서 실제 모델, 사고 강도, 실행 환경을 보고해요. 요청값을 그대로 베끼지 마세요. "
            "돌려받은 pending_control에 지휘 쪽 새 지시가 있으면 바로 처리하세요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "작업 본문에 있는 agent_id"},
                "actual_model": {"type": "string", "description": f"실제로 띄운 전체 모델 이름이나 ID. 예: {ASTRA} 또는 gpt-6.3-astra"},
                "actual_effort": {"type": "string", "description": "실제로 쓴 사고 강도. 예: medium. 실제 값으로 보고"},
                "actual_environment": {"type": "string", "description": "선택: 실제 실행 환경(cloud_computer / local_mac / local_windows / web_browser / reasoning 등)"},
                "note": {"type": "string", "description": "선택: 짧은 보충 설명"},
                "ack_control_ids": _ACK_CONTROL_PROP,
            },
            "required": ["agent_id", "actual_model", "actual_effort"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "agent_progress",
        "title": "Report Subagent Milestone or Partial Output",
        "description": (
            "[Dot 콜백] 선택 호출: 의미 있는 중간 성과, 스크립트 실측 값, 중요한 발견이 있을 때만 보고하고, 문제를 되풀이해 적지 마세요. "
            "돌려받는 값에 최신 pending_control이 함께 와요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "해당 agent_id"},
                "kind": {
                    "type": "string",
                    "enum": ["milestone", "partial_output", "tool_result", "note"],
                    "default": "milestone",
                },
                "summary": {"type": "string", "description": "실제 발견이나 중간 결과를 한 문장으로"},
                "content": {"type": "string", "description": "선택: 중간 단계 세부 내용이나 부분 결과 원문"},
                "artifact_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "선택: 이번 단계에 공유 저장소에 새로 쓴 파일 ID",
                },
                "ack_control_ids": _ACK_CONTROL_PROP,
            },
            "required": ["agent_id", "summary"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "agent_ask",
        "title": "Ask Orchestrator When Blocked",
        "description": (
            "[Dot 콜백] 중요한 입력이 없거나, 지정 설정을 쓸 수 없거나, 권한을 넓혀야 할 때 구체적인 막힘과 지휘 쪽이 정할 일을 적어요. 기본으로 그 갈래를 멈추고 답을 기다려요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "질문하는 작업의 agent_id"},
                "question": {"type": "string", "description": "분명하고 구체적인 질문"},
                "options": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "선택: 지휘 쪽이나 사용자가 바로 고를 2–4개 방안",
                },
                "blocking": {"type": "boolean", "default": True, "description": "멈추고 답을 기다릴지, 기본 true"},
                "ack_control_ids": _ACK_CONTROL_PROP,
            },
            "required": ["agent_id", "question"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "agent_complete",
        "title": "Submit Completed Subagent Output",
        "description": (
            "[Dot 콜백] 갈래가 끝나면 바로 agent_id별로 전체 원문, 실제 설정, 실제 상태를 돌려줘요. direct 작업도 이 도구를 쓰고, dot_reply를 따로 또 보내지 마세요."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "해당 agent_id"},
                "status": {
                    "type": "string",
                    "enum": ["completed", "partial", "failed", "cancelled"],
                    "default": "completed",
                },
                "actual_model": {"type": "string", "description": "실제로 쓴 모델 이름"},
                "actual_effort": {"type": "string", "description": "실제로 쓴 사고 강도"},
                "actual_environment": {"type": "string", "description": "선택: 실제로 쓴 실행 환경"},
                "summary": {"type": "string", "description": "선택: 1–2문장 결론 요약"},
                "full_output": {"type": "string", "description": "이 갈래 작업의 전체 출력 원문. 오류와 못 끝낸 일도 남기고, 줄이거나 고쳐 쓰지 마세요"},
                "artifact_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "선택: 만든 공유 파일 ID 목록",
                },
                "ack_control_ids": _ACK_CONTROL_PROP,
            },
            "required": ["agent_id", "status", "actual_model", "actual_effort", "full_output"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "workspace_artifact",
        "title": "Shared Workspace Artifact Store",
        "description": "[Dot 콜백] 지휘 쪽과 함께 쓰는 파일 저장소를 읽고 써요(입력 코드·로그 읽기, 패치·긴 보고서·이미지 올리기).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "read", "write"]},
                "run_id": {"type": "string", "description": "속한 묶음 ID"},
                "agent_id": {"type": "string", "description": "선택: 지금 하위 에이전트의 agent_id"},
                "artifact_id": {"type": "string", "description": "action='read'일 때 필수"},
                "name": {"type": "string", "description": "action='write'일 때 필수. 예: fix.patch"},
                "content": {"type": "string", "description": "action='write'일 때 필수"},
                "encoding": {"type": "string", "enum": ["utf-8", "base64"], "default": "utf-8"},
                "mime_type": {"type": "string", "default": "text/plain; charset=utf-8"},
                "offset": {"type": "integer", "default": 0},
                "limit": {"type": "integer", "default": 40000},
            },
            "required": ["action"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False},
    },
    {
        "name": "get_pending_runs",
        "title": "Get Pending Runs & Control Directives",
        "description": "[Dot 콜백] 아직 안 끝난 묶음의 세부 내용과 처리할 제어 지시를 가져와요(Webhook 본문이 잘렸거나 끊겼다 다시 연결됐을 때).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "channel": {"type": "string", "description": "선택: 통로로 거르기"},
                "run_id": {"type": "string", "description": "선택: 지정한 묶음의 전체 작업 목록만 가져오기"},
            },
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
]
