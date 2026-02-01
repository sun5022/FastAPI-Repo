@echo off
chcp 65001 >nul 2>&1
REM ============================================================
REM Notification 앱 실행파일 빌드 스크립트
REM ============================================================
REM 배치 파일 위치로 이동 (어디서 실행해도 동일하게 동작)
cd /d "%~dp0"

echo.
echo ========================================
echo   Notification 앱 빌드
echo ========================================
echo.

REM --- 가상환경 활성화 ---
if exist "venv\Scripts\activate.bat" (
    call "venv\Scripts\activate.bat"
    echo [OK] 가상환경 활성화
) else (
    echo [INFO] venv 없음 - 시스템 Python 사용
)

REM --- PyInstaller 설치 확인 ---
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [설치] PyInstaller 설치 중...
    python -m pip install pyinstaller
)

REM --- 실행 중인 Notification.exe 종료 ---
echo.
echo [1/3] 기존 프로세스 확인...
tasklist /FI "IMAGENAME eq Notification.exe" 2>NUL | find /I /N "Notification.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo        Notification.exe 실행 중 - 종료합니다.
    taskkill /F /IM Notification.exe
    if errorlevel 1 (
        echo [오류] 프로세스 종료 실패. 작업 관리자에서 수동 종료 후 다시 시도하세요.
        exit /b 1
    )
    timeout /t 2 /nobreak >nul
) else (
    echo        실행 중인 프로세스 없음
)

REM --- 이전 빌드 산출물 정리 ---
echo.
echo [2/3] 이전 빌드 정리...
if exist "dist\Notification.exe" (
    del /F /Q "dist\Notification.exe" >nul 2>&1
    echo        dist\Notification.exe 삭제
)
if exist "build\Notification" (
    rmdir /S /Q "build\Notification" >nul 2>&1
    echo        build\Notification 삭제
)

REM --- 빌드 실행 ---
echo.
echo [3/3] PyInstaller 빌드 (2~5분 소요 가능)...
echo ========================================
if exist "Notification.spec" (
    pyinstaller --noconfirm --clean Notification.spec
) else (
    echo [오류] Notification.spec 파일이 없습니다.
    exit /b 1
)

if errorlevel 1 (
    echo.
    echo ========================================
    echo   빌드 실패
    echo ========================================
    exit /b 1
)

echo.
echo ========================================
echo   빌드 완료
echo ========================================
echo   결과: dist\Notification.exe
echo.
echo   실행 후 트레이 아이콘 확인, Claude: curl http://localhost:5001/claude_done
echo ========================================
echo.
