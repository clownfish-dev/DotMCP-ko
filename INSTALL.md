# 설치 안내 (GPT·에이전트용)

이 저장소 하나로 설치를 끝까지 진행해 주세요.

- 원본: https://github.com/gulagala001/DotMCP (커밋 eed77c1, MIT 라이선스)
- 원본과 달라진 것: ① Funnel 443 공개 전 다른 서비스가 443을 쓰는지 확인하고 쓰면 멈춤(ChatGPT는 8443 같은 다른 포트로는 접속하지 않아서 443을 씀) ② 공개 주소에 랜덤 비밀 경로를 붙이고, 그 경로가 없는 공개 요청은 모두 404 ③ 화면·안내·도구 설명을 모두 한국어로 ④ Dot 구독 자동 연장과 [연결 유지] 신호 ⑤ 승인 비밀번호 고정, 비밀 파일 권한을 내 계정만으로

## 지켜 주세요

- `tailscale serve reset`은 절대 실행하지 마세요. 설치 전에 `tailscale funnel status`로 443을 다른 서비스가 쓰는지 보고, 쓰고 있으면 멈추고 사용자에게 알려 주세요(서버도 스스로 멈춰요).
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

## 3. 서버 실행 (Funnel 443도 자동)

```sh
uv run dot.py
```

- Tailscale에서 이 기기 주소를 스스로 찾고, `tailscale funnel --bg 18788`(443)도 스스로 실행해요. 443을 다른 서비스가 쓰고 있으면 건드리지 않고 멈춰요. 주소를 묻지 않아요.
- 처음이면 Tailscale이 Funnel 허용 링크를 보여 줄 수 있어요. 그 링크만 사용자에게 눌러 달라고 하세요.
- Tailscale을 못 찾을 때만 주소를 물어요. 그때는 `https://<기기>.<네트워크>.ts.net`을 넣어요.
- 이 창(또는 백그라운드 프로세스)은 계속 켜 둬야 해요. 백그라운드로 돌리면 출력은 사용자만 볼 수 있는 로그 파일에 남겨 주세요.

실행 창에 `Dot MCP` 주소, `승인 비밀번호`, 그리고 `사람이 할 일` 안내가 나와요.

## 4. 확인

- `https://<기기>.ts.net/mcp` → 404가 나와야 해요(비밀 경로 없이는 막힘).
- `https://<기기>.ts.net/<비밀경로>/mcp` → 401(로그인 필요)이 나와야 해요.

## 5. 사용자에게 넘기기 (여기서 설치 끝)

사용자에게 아래를 한 번에 보여 주고 끝내요. 주소와 비밀번호는 화면에만 보여 주고 다른 곳에 저장하거나 보내지 마세요.

1. ChatGPT 웹 → **Plugins → ＋ → Add custom MCP server**
2. 이름 `DotMCP`, 방식 **Server URL**, 주소는 실행 창의 `Dot MCP` 전체 주소(비밀 경로와 `/mcp` 포함), 인증 **OAuth** → **Create as a plugin**
3. 승인 화면에서 실행 창의 승인 비밀번호 입력(고정이라 다음에도 같아요)
4. Dot 대화에서 DotMCP를 켜고 아무 말이나 보내기. Dot이 스스로 구독하고 "DotMCP 구독 완료"라고 알려요.
5. 그다음부터는 로컬 화면 http://127.0.0.1:18787/chat (같은 승인 비밀번호로 로그인)에서 Dot에게 쓰면 돼요. Codex 같은 지휘 클라이언트는 없어도 돼요.

Dot이 스스로 구독하지 않으면 이 문장을 한 번 보내면 돼요.

> 이 연결의 task.dispatched를 구독해 줘.

## (선택) 지휘 클라이언트 연결 (Codex CLI 예)

사용자가 원할 때만 해요.

```sh
codex mcp add dot -- uv run --directory "<설치 폴더 절대 경로>" dot.py stdio
```

연결 확인: `uv run dot_mcp_cli.py mcp list_subagents`를 실행해 `active_dot_subscriptions`가 1 이상인지 봐요.

## 끄기

- 서버: 실행 창에서 Ctrl+C
- 공개: `tailscale funnel --https=443 off` (DotMCP만 443을 쓸 때)
- 비밀 경로 바꾸기: `.data/path_secret`을 지우고 다시 실행한 뒤 ChatGPT에 다시 연결

자세한 설명은 패치 적용 뒤 `docs/setup.md`에 한국어로 있어요.

## 연결이 끊겼을 때 (GPT가 스스로 할 일)

- 제목이나 본문이 `[연결 유지]`로 시작하는 이벤트는 작업이 아니에요. 답하지 말고, 구독이 끝났거나 곧 끝나면 같은 설정으로 `events/subscribe`를 다시 호출하세요.
- 도구 호출이 구독 없음이나 인증 만료로 실패해도 같은 방법으로 다시 구독하세요.
- 서버가 꺼져 있었다면 설치 폴더에서 `uv run dot.py`로 다시 켜세요. Funnel도 다시 열고, 승인 비밀번호와 비밀 경로는 그대로라서 ChatGPT 설정을 바꿀 필요가 없어요.
