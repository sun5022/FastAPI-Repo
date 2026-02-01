# Notification 프로젝트

Cursor 또는 Claude가 작업을 완료하면 화면 우측 하단에 팝업 알림을 띄워주는 프로그램입니다.

## 실행 방법

### 빌드 및 실행
```batch
# 프로젝트 루트에서 실행
build.bat
```

빌드 완료 후 `dist/Notification.exe` 생성됨

### 실행 시 주의사항
- **기존 프로세스 종료 필요**: 새로 빌드하거나 실행할 때는 기존에 실행 중인 Notification.exe를 종료해야 함
- 트레이 아이콘 우클릭 → 종료, 또는 작업 관리자에서 종료
- `build.bat`은 자동으로 기존 프로세스를 종료함

### 실행 확인
- 실행 후 화면 우측 하단 알림 센터(시스템 트레이)에 아이콘이 표시됨
- 트레이 아이콘 우클릭으로 설정 변경 가능

## 알림 테스트

### 기본 테스트
```bash
curl http://localhost:5001/claude_done
```

### Cursor 알림 (파란색 테두리)
```bash
curl -X POST http://localhost:5001/claude_done -H "Content-Type: application/json" -d "{\"task\": \"코드 작성\", \"source\": \"cursor\"}"
```

### Claude 알림 (주황색 테두리)
```bash
curl -X POST http://localhost:5001/claude_done -H "Content-Type: application/json" -d "{\"task\": \"분석 완료\", \"source\": \"claude\"}"
```

### 소스별 테두리 색상
| 소스 | 색상 |
|------|------|
| CURSOR | 파란색 |
| CLAUDE | 주황색 |
| SLACK | 보라색 |
| GMAIL | 빨간색 |

## 프로젝트 구조

```
Notification/
├── main.py              # 메인 애플리케이션
├── core/
│   ├── config.py        # 토큰 설정 로드 (.env)
│   ├── settings.py      # 앱 설정 관리 (settings.json)
│   ├── window_state.py  # Cursor 창 상태 감지
│   ├── health.py        # 소스 상태 관리
│   └── queue.py         # 알림 이벤트 큐
├── sources/
│   ├── claude_source.py # Claude 알림 HTTP 서버
│   ├── slack_source.py  # Slack 알림
│   └── gmail_source.py  # Gmail 알림
├── ui/
│   ├── overlay.py       # 팝업 오버레이 (중앙/토스트)
│   ├── tray.py          # 시스템 트레이
│   └── ...              # 기타 UI
├── settings.json        # 앱 설정 파일
├── build.bat        # 빌드 스크립트
└── notification.log     # 로그 파일
```

## 알림 동작 방식

### Cursor 창 상태에 따른 알림 정책
| 상태 | 설명 | 기본 정책 |
|------|------|-----------|
| ACTIVE | Cursor 창이 포커스 상태 | TOAST_ONLY (토스트만) |
| VISIBLE_NOT_ACTIVE | Cursor 창이 보이지만 비활성 | TOAST_ONLY |
| OCCLUDED | Cursor 창이 다른 창에 가려짐 | NORMAL (중앙+토스트) |

### 알림 모드
- **NONE**: 알림 억제 (표시 안 함)
- **TOAST_ONLY**: 우측 하단 토스트만 표시
- **NORMAL**: 중앙 팝업 3초 후 토스트로 전환

## 개발 시 주의사항

- **빌드 요청 시 자동 실행**: 빌드 요청 시 중간에 묻지 않고 빌드 완료 후 자동으로 실행까지 진행
- 기존 프로세스 종료 → 빌드 → 실행 → 테스트 알림 전송까지 자동화

## 알림이 안 뜨는 경우 확인사항

1. **settings.json 확인**
   ```json
   "enable": {
     "claude": true,           // 반드시 true
     "cursor_suppression": true
   }
   ```

2. **policy 설정 확인**
   - `policy_active: "NONE"`이면 Cursor 활성화 시 알림 안 뜸

3. **로그 확인**
   - `notification.log` 파일에서 오류 확인
   - 로그 레벨을 DEBUG로 변경하여 상세 확인

4. **HTTP 서버 동작 확인**
   ```bash
   curl http://localhost:5001/health
   # {"status": "ok"} 응답 확인
   ```

## 디버깅 로그 위치

문제 발생 시 다음 위치의 로그를 확인:
- `main.py:171-180` - Cursor 상태 체크
- `main.py:208-234` - 알림 이벤트 처리 (_ui_tick)
- `ui/overlay.py:158-194` - 팝업 표시

## 완료된 개선 사항

1. **Cursor/Claude 알림 구분**: 소스별 다른 색상 테두리로 표시 (완료)
2. **상세 로깅**: 윈도우 상태 변경 및 이벤트 처리 로그 추가 (완료)

## 진행 중인 이슈

자세한 내용은 [할일.md](할일.md) 참고

1. **화면 중앙 알림 문제**: 간헐적으로 중앙 팝업이 안 뜨는 현상
2. **알림 안정성**: busy 상태 타임아웃 추가 필요
