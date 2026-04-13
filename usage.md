# Usage.md

## Режимы запуска
```bash
# 1. Быстрый (по умолчанию): Группы + Сводка
python main.py
python main.py 2026-04-10

# 2. Детальный: Группы + Категории + Сводка
python main.py details
python main.py 2026-04-10 details

# 3. Полный: Группы + Категории + Сводка + Простои
python main.py full
python main.py 2026-04-10 full
```

## Экспорт в эксель
```bash
# В Excel пишется полный отчёт
# Сохранить Excel за сегодня (консоль покажет только Groups + Summary)
python main.py --export
# Полный консольный отчёт + полный Excel
python main.py 2026-04-11 --export
```

