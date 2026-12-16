# DotMCP 설치와 연결

DotMCP는 양쪽을 이어요. **ChatGPT의 Dot이 작업을 받고, 로컬 Codex 같은 클라이언트가 작업을 보내요.**

먼저 PC에서 ChatGPT 웹을 열고 **Plugins(플러그인) → ＋ → Add custom MCP server**로 들어가세요. 양식이 보이면 아래 순서대로 주소를 만들어요. 이미 주소가 있으면 [ChatGPT의 Dot 연결](#chatgpt의-dot-연결)로 넘어가세요.

> **입구가 안 보이면?** 새 플러그인 화면은 개발자 모드를 켤 필요가 없어요. [OpenAI 도움말](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)은 Plus 개인 계정에서 된다고 보장하지 않아요. 지금 계정과 작업 공간에 추가 권한이 있는지 확인하세요. `codex mcp add`만 실행해서는 ChatGPT에 플러그인이 추가되지 않아요.

## 실행

기본은 [Tailscale Funnel](https://tailscale.com/docs/features/tailscale-funnel)이에요. Tailscale을 설치하고 로그인한 뒤 [uv](https://docs.astral.sh/uv/getting-started/installation/)를 설치하고, 이 프로젝트를 받아 `dot.py`가 있는 폴더에서 터미널을 여세요.

1. 프로젝트 폴더에서 아래 명령을 실행하세요. Tailscale에서 이 기기 주소를 스스로 찾고, `tailscale funnel --bg 18788`도 스스로 실행해 18788 포트를 **443**으로 공개해요(ChatGPT는 8443 같은 다른 포트로는 접속하지 않았어요). 같은 PC에서 443을 다른 `tailscale serve`가 쓰고 있으면 건드리지 않고 멈춰요. 처음이면 Tailscale이 Funnel 허용 링크를 보여 줄 수 있으니 한 번 눌러 주세요. Tailscale을 못 찾을 때만 주소(예: `https://device.example.ts.net`)를 물어요. 처음 실행할 때 랜덤 비밀 경로를 만들어 `.data/path_secret`에 저장하고, 이 경로가 없는 공개 접속은 모두 404로 막아요.

   ```sh
   uv run dot.py
   ```

2. 실행 창 끝에 `사람이 할 일` 안내가 나와요. 그대로 따라 하면 돼요.

3. 창을 켜 둔 채로 두세요. 재부팅 뒤에는 보통 2단계 명령만 다시 실행하면 돼요. 주소가 바뀌면 `.data/funnel`을 지우고 다시 실행한 뒤 Dot 연결을 고치세요. 승인 비밀번호는 처음 실행할 때 한 번 만들어져 `.data/approval_password`에 저장되고, 재시작해도 그대로예요(바꾸려면 그 파일을 지우고 다시 실행). 비밀 경로를 바꾸려면 `.data/path_secret`을 지우고 다시 실행한 뒤 ChatGPT에 다시 연결하세요.

**공개 끄기**: Ctrl+C는 DotMCP만 끝내요. 백그라운드 Funnel은 계속 포트를 넘겨주고 재부팅 뒤에도 되살아나요. `uv run dot.py`를 다시 실행하면 Funnel도 다시 열어요. 안 쓸 때는 `tailscale funnel --https=443 off`를 실행하세요. `tailscale funnel status`로 확인할 수 있어요.

### ngrok을 쓸 때

Tailscale을 안 쓰면 `uv run --extra ngrok dot.py ngrok`를 실행하고, 처음에 자기 [ngrok Authtoken](https://dashboard.ngrok.com/get-started/your-authtoken)을 넣으세요. 이때도 비밀 경로가 붙어요. 무료판은 [트래픽 한도와 브라우저 안내 화면](https://ngrok.com/docs/pricing-limits/free-plan-limits)이 있어요.

## ChatGPT의 Dot 연결

1. ChatGPT 웹에서 **Plugins → ＋ → Add custom MCP server**를 여세요.
2. 이름은 `DotMCP`, 연결 방식은 **Server URL**을 고르세요.
3. 실행 창의 **Dot MCP** 뒤에 나온 전체 주소를 붙여 넣으세요. 예: `https://device.example.ts.net/<비밀경로>/mcp`. 비밀 경로와 `/mcp`까지 꼭 넣어야 해요.
4. 인증은 **OAuth**를 고르고, 위험 안내를 읽고 확인한 뒤 **Create as a plugin**을 누르세요. 승인할 때 도메인을 확인하고, 실행 창에 나온 승인 비밀번호를 넣으세요.
5. Dot 대화에서 DotMCP를 켜고 아무 말이나 보내세요. Dot이 서버 안내에 따라 스스로 구독하고 "DotMCP 구독 완료"라고 알려요. 스스로 하지 않으면 아래 글을 보내세요.

> 이 연결의 task.dispatched를 구독해 줘. 이벤트를 받으면 get_pending_runs로 묶음을 보고, 일반 메시지는 get_pending_tasks로 가져와 dot_reply로 답해 줘. 묶음 작업은 실행 쪽 안내대로 원생 하위 에이전트를 띄우고 agent_start와 agent_complete로 보고해 줘. 유료 서비스는 켜지 마. 할 수 없는 게 있으면 agent_ask로 지휘 쪽에 알려 줘.

구독이 됐는지 보려면 프로젝트 폴더에서 터미널을 하나 더 열고 `uv run dot_mcp_cli.py mcp list_subagents`를 실행하세요. `active_dot_subscriptions`가 0이면 Dot이 MCP Events를 지원하는지 확인하고 다시 구독하세요.

## 로컬 클라이언트 연결

**Codex CLI**는 경로를 자기 프로젝트 폴더로 바꿔 아래 명령을 실행한 뒤 새 세션을 여세요. 서버 창은 켜 둔 채로 두세요.

```sh
codex mcp add dot -- uv run --directory "C:/Tools/DotMCP" dot.py stdio
```

**다른 클라이언트**는 아래 중 하나를 고르세요.

stdio를 지원하는 클라이언트는 이렇게 설정해요. 경로는 압축을 푼 폴더의 절대 경로로 바꾸세요. Windows는 C:/Tools/DotMCP처럼 써도 돼요.

```json
{
  "mcpServers": {
    "dot": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/DotMCP", "dot.py", "stdio"]
    }
  }
}
```

Streamable HTTP를 쓰면 주소는 `http://127.0.0.1:18787/mcp/orchestrator`이고, Bearer 토큰은 이 PC의 `.data/client`에 있어요. 믿을 수 있는 클라이언트에만 넣으세요. 두 방식을 같이 설정할 필요는 없어요.

## 연결 확인

로컬 지휘 쪽에 아래 요청을 보내세요.

> 먼저 list_subagents를 불러 active_dot_subscriptions를 확인해 줘. 0이면 멈추고 다시 구독하라고 알려 줘. 아니면 spawn_subagents로 독립된 순수 추론 작업 두 개를 보내 17×19와 23×29를 각각 계산하게 하고, wait_subagents로 받아 실제 결과를 알려 줘.

원본 작성자도 공개 연결과 Dot 자동 깨우기는 실제 기기에서 아직 확인하지 않았다고 적었어요. 기대 결과는 323과 667이에요. 구독 수는 로컬에 만료 안 된 기록이 있다는 뜻일 뿐이고, 실제 결과를 받아야 연결된 거예요. PC는 켜져 있어야 해요. 구독은 Dot이 쓰거나 이벤트를 받을 때마다 30일씩 자동 연장돼요. 서버는 6시간마다 만료 3일 전(또는 끝난 지 30일 안)인 구독에 [연결 유지] 신호를 보내고, Dot이 받으면 자동으로 다시 이어져요. 승인(OAuth)은 ChatGPT가 쓸 때마다 스스로 갱신해요. 30일 넘게 전혀 안 쓰면 다시 연결해야 해요.

## 로컬 작업 화면과 명령줄

[DotMCP 화면](http://127.0.0.1:18787/chat)을 열고 실행 창의 승인 비밀번호를 넣으세요. 실시간 대화, 기록, 묶음과 하위 에이전트 세부, 질문 답하기, 보충 지시, 취소, 첨부 받기, Markdown 내보내기, 밝은/어두운 화면을 지원해요. 화면과 지휘 API는 이 PC 안에서만 열려요. 18787 포트는 인터넷에 공개하지 마세요.

명령줄 도구로 보내기, 기다리기, 기록 보기, 파일 올리기, MCP 도구 부르기를 할 수 있어요.

```sh
uv run dot_mcp_cli.py threads
uv run dot_mcp_cli.py --help
```

## 데이터와 한계

혼자 쓰는 용도예요. 고른 터널은 Dot 쪽 MCP와 OAuth 통신을 넘겨주고, 작업과 첨부는 Dot에 전달돼요. 민감한 정보는 넣지 마세요. 지휘 포트는 이 PC 안에서만 쓰세요. 프로젝트 폴더의 `.data`에는 비밀 경로, 승인 비밀번호, 토큰, 작업, 파일이 평문으로 있어요. 비밀 파일은 실행할 때 내 계정만 읽게 권한을 좁혀요(Windows는 icacls, 그 밖은 600). 공유·동기화·커밋하지 마세요. 끝낼 때는 Ctrl+C를 누르세요.

이 저장소에는 로컬 컴퓨터 제어 부분이 들어 있지 않아요. 모델과 실행 환경은 계정에 따라 달라요.

오프라인 시험은 `uv run python -m unittest`로 돌릴 수 있어요.

## 폰·노트북에서 로컬 화면 쓰기 (테일넷 전용, 선택)

로컬 화면은 인터넷에 공개하지 않아요. 내 테일넷 기기에서만 쓰려면 아래 한 줄로 18787을 테일넷 안에만 열어요(`funnel`이 아니라 `serve`).

```sh
tailscale serve --bg --https=8443 18787
```

그러면 `https://<기기>.ts.net:8443/chat`으로 들어가요. 테일넷 안에서는 로그인을 생략하려면 서버를 켤 때 환경 변수 `DOT_CHAT_NO_LOGIN=1`을 주세요. 이 설정은 로컬 포트(18787)에만 적용되고, 공개 주소에서는 /chat이 늘 404예요. 테일넷에 다른 사람 기기가 있으면 쓰지 마세요.
