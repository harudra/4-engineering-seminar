.PHONY: import format lint fix

# インポート文の整理
import:
	uv run --project python ruff check --select I --fix ./

# コードフォーマット
fmt:
	uv run --project python ruff format ./

# 静的解析
lint:
	uv run --project python ruff check ./

# インポート文の整理とフォーマット
fix: import format
