# GitHub 업로드 체크리스트

## 업로드 전 확인

- [ ] `templates/index.html` 위치 확인
- [ ] `static/css/style.css` 위치 확인
- [ ] `requirements.txt` 존재 확인
- [ ] `.gitignore` 추가 확인
- [ ] README 실행 방법 확인
- [ ] `venv`, `__pycache__`, `.env` 등이 커밋되지 않는지 확인

## 첫 커밋 예시

```bash
git init
git add .
git commit -m "Initial commit: add number baseball duel game"
```

## GitHub 원격 저장소 연결

```bash
git branch -M main
git remote add origin https://github.com/사용자명/number-baseball-duel-game.git
git push -u origin main
```

## 이후 커밋 메시지 예시

```text
Update README for portfolio
Add troubleshooting document
Improve mobile responsive layout
Refactor game state management
Add environment variable for secret key
```
