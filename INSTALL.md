# 설치 안내 (GPT·에이전트용)

이 저장소 하나로 설치를 끝까지 진행해 주세요.

- 원본: https://github.com/gulagala001/DotMCP (커밋 eed77c1, MIT 라이선스)
- 원본과 달라진 것: ① Funnel을 443 대신 8443 포트로 공개 ② 공개 주소에 랜덤 비밀 경로를 붙이고, 그 경로가 없는 공개 요청은 모두 404 ③ 화면·안내·도구 설명을 모두 한국어로 ④ Dot 구독 자동 연장과 [연결 유지] 신호 ⑤ 승인 비밀번호 고정, 비밀 파일 권한을 내 계정만으로

## 지켜 주세요

- `tailscale funnel --https=443 off`나 `tailscale serve reset`은 절대 실행하지 마세요. 같은 PC에서 443으로 돌고 있는 다른 서비스가 끊겨요. 끌 때는 `tailscale funnel --https=8443 off`만 써요.
- `.data` 폴더(비밀 경로, 토큰, 비밀번호 관련)는 공유하거나 커밋하거나 채팅에 붙이지 마세요. 승인 비밀번호와 비밀 경로는 사용자에게 화면으로만 보여 주세요.
- 18787 포트(로컬 화면·지휘 API)는 인터넷에 공개하지 마세요.
- 유료 서비스는 켜지 마세요.

## 1. 준비물 확인

- `git`, `uv`, `tailscale`이 있는지 확인해요. 없으면 설치해요.
  - uv: https://docs.astral.sh/uv/getting-started/installation/
  - Tailscale은 설치되어 있고 로그인된 상태여야 해요(`tailscale status`).
- Python은 uv가 알아서 3.12를 받아요.

## 2. 받기

설치 폴더는 사용자가 정한 곳이 없으면 홈 아래 `DotMCP-ko`로 해요.

```sh
git clone https://github.com/clownfish-dev/DotMCP-ko DotMCP-ko
cd DotMCP-ko
uv run python -m unittest
```

시험 8개가 모두 OK여야 다음으로 가요. 실패하면 멈추고 사용자에게 알려 주세요.

## 3. Funnel 열기 (8443)

```sh
tailscale funnel --bg --https=8443 18788
```

처음이면 Tailscale이 승인 링크를 보여 줄 수 있어요. 그 링크는 사용자가 브라우저에서 눌러야 해요. 끝나면 `tailscale funnel status`로 `https://<기기>.<네트워크>.ts.net:8443` 주소를 확인해요.

## 4. 서버 실행

```sh
uv run dot.py
```

처음 실행하면 Funnel 주소를 물어요. 3단계 주소를 `:8443`까지 넣어요(예: `https://device.example.ts.net:8443`, `/mcp` 없이).
실행 창에 이렇게 나와요.

```
로컬 화면: http://127.0.0.1:18787/chat
Dot MCP: https://<기기>.ts.net:8443/<비밀경로>/mcp
승인 비밀번호: <처음 한 번 만들어져 .data/approval_password에 고정>
```

이 창은 계속 켜 둬야 해요. 창을 띄우지 않고 백그라운드로 돌려야 하면, 출력은 사용자만 볼 수 있는 로그 파일에 남겨 주세요.

## 5. 확인

- `https://<기기>.ts.net:8443/mcp` → 404가 나와야 해요(비밀 경로 없이는 막힘).
- `https://<기기>.ts.net:8443/<비밀경로>/mcp` → 401(로그인 필요)이 나와야 해요.

## 6. ChatGPT 연결 (사용자 손이 필요한 부분)

1. ChatGPT 웹 → **Plugins → ＋ → Add custom MCP server**
2. 이름 `DotMCP`, 방식 **Server URL**, 주소는 실행 창의 `Dot MCP` 전체 주소(비밀 경로와 `/mcp` 포함)
3. 인증 **OAuth** → **Create as a plugin** → 승인 화면에서 실행 창의 승인 비밀번호 입력
4. Dot 대화에서 DotMCP를 켜고 이렇게 보내요.

> 이 연결의 task.dispatched를 구독해 줘. 이벤트를 받으면 get_pending_runs로 묶음을 보고, 일반 메시지는 get_pending_tasks로 가져와 dot_reply로 답해 줘. 묶음 작업은 실행 쪽 안내대로 원생 하위 에이전트를 띄우고 agent_start와 agent_complete로 보고해 줘. 유료 서비스는 켜지 마. 할 수 없는 게 있으면 agent_ask로 지휘 쪽에 알려 줘.

## 7. 로컬 지휘 클라이언트 연결 (Codex CLI 예)

```sh
codex mcp add dot -- uv run --directory "<설치 폴더 절대 경로>" dot.py stdio
```

연결 확인: `uv run dot_mcp_cli.py mcp list_subagents`를 실행해 `active_dot_subscriptions`가 1 이상인지 봐요.

## 끄기

- 서버: 실행 창에서 Ctrl+C
- 공개: `tailscale funnel --https=8443 off` (443은 건드리지 않음)
- 비밀 경로 바꾸기: `.data/path_secret`을 지우고 다시 실행한 뒤 ChatGPT에 다시 연결

자세한 설명은 패치 적용 뒤 `docs/setup.md`에 한국어로 있어요.

## 연결이 끊겼을 때 (GPT가 스스로 할 일)

- 제목이나 본문이 `[연결 유지]`로 시작하는 이벤트는 작업이 아니에요. 답하지 말고, 구독이 끝났거나 곧 끝나면 같은 설정으로 `events/subscribe`를 다시 호출하세요.
- 도구 호출이 구독 없음이나 인증 만료로 실패해도 같은 방법으로 다시 구독하세요.
- 서버가 꺼져 있었다면 설치 폴더에서 `uv run dot.py`로 다시 켜세요. 승인 비밀번호와 비밀 경로는 그대로라서 ChatGPT 설정을 바꿀 필요가 없어요.
