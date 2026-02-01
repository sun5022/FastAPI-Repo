# Notification

Slack 및 Gmail 알림을 받아 Cursor 창 상태에 따라 적절한 방식으로 표시하는 Windows 데스크톱 알림 에이전트입니다.

## 기능

- **Slack 연동**: Socket Mode를 통한 DM/멘션 메시지 수신
- **Gmail 연동**: Polling 방식으로 신규 메일 감지
- **듀얼 모니터 지원**: Cursor 창 상태(ACTIVE/VISIBLE_NOT_ACTIVE/OCCLUDED) 자동 감지
- **알림 억제 정책**: Cursor 상태에 따른 알림 표시 방식 제어
- **중앙 팝업 → 토스트 전환**: 3초 중앙 표시 후 우하단 토스트로 자동 전환

## 설치

### 1. 가상환경 생성 (선택)

```bash
python -m venv .venv
.venv\Scripts\activate
```

### 2. 패키지 설치

```bash
pip install -r requirements.txt
```

### 3. 환경 파일 설정

```bash
copy .env.example .env
```

`.env` 파일을 열어 필요한 설정을 변경하세요.

## 설정

### 기본 설정 (.env)

```env
# 로그 레벨
LOG_LEVEL=INFO

# UI 설정
CENTER_DURATION_MS=3000
TOAST_WIDTH=420
TOAST_HEIGHT=120
TOAST_MARGIN=18
FONT_POINT_SIZE=12

# 알림 억제 정책
POLICY_ACTIVE=NONE              # Cursor 활성 시: 알림 없음
POLICY_VISIBLE_NOT_ACTIVE=TOAST_ONLY  # 보이지만 비활성: 토스트만
POLICY_OCCLUDED=NORMAL          # 가려짐: 중앙 팝업 → 토스트

# 감지 대상 프로세스
TARGET_CURSOR_PROCESS_NAMES=cursor.exe,Cursor.exe
```

### Slack 설정

1. [Slack API](https://api.slack.com/apps)에서 앱 생성
2. Socket Mode 활성화 및 App-Level Token 생성
3. Bot Token OAuth Scope에 `app_mentions:read`, `channels:history`, `im:history` 추가
4. `.env` 파일 설정:

```env
ENABLE_SLACK=true
SLACK_APP_TOKEN=xapp-...
SLACK_BOT_TOKEN=xoxb-...
SLACK_ALLOWED_CHANNEL_IDS=  # 비워두면 모든 채널 허용
```

### Gmail 설정

1. [Google Cloud Console](https://console.cloud.google.com/)에서 프로젝트 생성
2. Gmail API 활성화
3. OAuth 2.0 클라이언트 ID 생성 (Desktop 앱)
4. `credentials.json` 다운로드 후 프로젝트 루트에 배치
5. `.env` 파일 설정:

```env
ENABLE_GMAIL=true
GMAIL_POLL_SECONDS=45
GMAIL_CREDENTIALS_PATH=credentials.json
GMAIL_TOKEN_PATH=token.json
GMAIL_LABEL_IDS=INBOX,UNREAD
```

## 실행

### UI 테스트 모드 (Slack/Gmail 없이)

```bash
python main.py --test
```

### 일반 실행

```bash
.\venv\Scripts\Activate.ps1
python main.py
```



## 동작 방식

1. **이벤트 수신**: Slack/Gmail에서 이벤트가 발생하면 큐에 추가
2. **중복 방지**: 10초 내 동일 `dedup_key`는 무시
3. **상태 감지**: Cursor 창 상태를 실시간으로 감지
4. **정책 적용**: 상태에 따라 알림 표시 방식 결정
   - `NONE`: 알림 표시 안 함
   - `TOAST_ONLY`: 우하단 토스트만 표시
   - `NORMAL`: 중앙 팝업 3초 → 우하단 토스트 전환
5. **순차 처리**: 현재 알림이 표시 중이면 다음 이벤트는 대기

## 알림 표시

- **중앙 팝업**: 3초간 화면 중앙에 표시, 클릭 시 즉시 닫힘
- **우하단 토스트**: 중앙 팝업 타임아웃 후 또는 `TOAST_ONLY` 정책 시 표시, 클릭 시 닫힘

## 문제 해결

- **Slack 연결 실패**: App Token과 Bot Token이 올바른지 확인
- **Gmail 인증 실패**: `credentials.json` 파일 경로 확인 및 OAuth 스코프 확인
- **Cursor 감지 실패**: `TARGET_CURSOR_PROCESS_NAMES`에 정확한 프로세스 이름이 포함되어 있는지 확인
