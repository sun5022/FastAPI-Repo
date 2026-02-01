# Notification 앱 실행파일 빌드 가이드

## 실행파일로 만들어도 HTTP 서버가 작동하나요?

**네, 정상적으로 작동합니다!** 실행파일(.exe)로 만들어도 `http://localhost:5001/claude_done` 엔드포인트는 정상적으로 동작합니다.

## 빌드 방법

### 방법 1: 배치 파일 사용 (권장)

```bash
build_exe.bat
```

이 스크립트가 자동으로:
- PyInstaller 설치 확인 및 설치
- 필요한 모든 모듈 포함하여 빌드
- `dist\Notification.exe` 생성

### 방법 2: 수동 빌드

```bash
# 가상환경 활성화
venv\Scripts\activate

# PyInstaller 설치
pip install pyinstaller

# 빌드 실행
pyinstaller Notification.spec
```

또는 직접 명령어 사용:

```bash
pyinstaller --name=Notification --onefile --windowed --add-data "core;core" --add-data "sources;sources" --add-data "ui;ui" main.py
```

## 빌드 후 사용 방법

1. **실행파일 실행**
   - `dist\Notification.exe` 더블클릭
   - 트레이 아이콘이 나타나면 정상 실행됨

2. **HTTP 서버 확인**
   - 실행파일이 실행되면 자동으로 `http://localhost:5001`에서 HTTP 서버 시작
   - 브라우저에서 `http://localhost:5001/health` 접속하여 확인 가능

3. **Claude Code hooks 설정**
   - `.claude/settings.json`에 hooks 설정:
   ```json
   {
     "hooks": {
       "Stop": [
         {
           "hooks": [
             {
               "type": "command",
               "command": "curl -s http://localhost:5001/claude_done",
               "timeout": 5
             }
           ]
         }
       ]
     }
   }
   ```

4. **테스트**
   - VSCode에서 Claude에게 작업 요청
   - 작업 완료 시 자동으로 알림 표시

## 주의사항

- **포트 충돌**: 다른 프로그램이 5001 포트를 사용 중이면 오류 발생 가능
- **방화벽**: Windows 방화벽에서 포트 5001 허용 필요할 수 있음 (로컬호스트이므로 보통 문제 없음)
- **설정 파일**: 실행파일과 같은 폴더에 `settings.json`이 생성됨
- **로그 파일**: 실행파일과 같은 폴더에 `notification.log` 생성됨

## 문제 해결

### 포트가 이미 사용 중일 때
- 다른 프로그램이 5001 포트를 사용 중인지 확인
- `netstat -ano | findstr :5001` 명령으로 확인

### 실행파일이 시작되지 않을 때
- 콘솔 창이 나타나도록 빌드: `--console` 옵션 사용
- 또는 `Notification.spec`에서 `console=True`로 변경

### HTTP 요청이 안 될 때
- Notification.exe가 실행 중인지 확인 (트레이 아이콘 확인)
- `http://localhost:5001/health` 브라우저에서 접속 테스트
- 로그 파일(`notification.log`) 확인
