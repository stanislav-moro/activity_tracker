# main.py
import sys
from datetime import datetime
from src.analyzer import run_analysis

if __name__ == "__main__":
    args = sys.argv[1:]
    date_str = None
    mode = "quick"  # по умолчанию
    export = False

    for arg in args:
        if arg == "--export":
            export = True
        elif arg in ("details", "full"):
            mode = arg
        elif len(arg) == 10 and arg.count("-") == 2:  # простая проверка формата YYYY-MM-DD
            date_str = arg
        else:
            print(f"Неизвестный аргумент: {arg}")

    if date_str is None:
        date_str = datetime.now().strftime("%Y-%m-%d")

    run_analysis(date_str, mode, export)
