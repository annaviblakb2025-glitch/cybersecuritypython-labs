# Лабораторна робота №5 — Python для аналізу даних та парсингу
 
**Варіант 6.** Туристичні пропозиції: одиниця спостереження — тур.
`x` — кількість ночей, `y` — вартість, грн. Відбір: `y >= 20000` (T = 20000).
 
Дані синтетичні, пороги — параметри вправи, а не реальні нормативи.
 
## Встановлення
 
```bash
pip install beautifulsoup4 "numpy>=2,<3" "pandas>=2.2.2,<4" "scipy>=1.13,<2"
```
 
Додайте ці пакети (із версіями, перевіреними `pip freeze`) до спільного `requirements.txt`.
Розпакуйте `lab5_data.zip` у `labs/lab05/data/` і залиште лише `variant_06/`.
 
## Запуск
 
З кореня репозиторію (каталог результатів має бути новим або порожнім):
 
```bash
python -m labs.lab05.main --input-dir labs/lab05/data/variant_06 --output-dir labs/lab05/results/run_01
```
 
## Перевірки
 
```bash
python -m pytest labs/lab05/tests -q
ruff check labs/lab05
ruff format --check labs/lab05
```
 
## Вихідні файли
 
- `clean.csv` — чисті записи (унікальні `record_id`, дата `YYYY-MM-DD`, порожній `y` = пропуск);
- `rejected.csv` — відхилені рядки з колонкою `reason`;
- `group_summary.csv` — зведення за групами (rows, known_y, missing_y, mean_y, median_y, above_count);
- `summary.json` — варіант, поріг, показники якості, середнє/std (ddof=0), кореляції Пірсона.
 
## Структура
 
- `parsing.py` — HTML → первинні записи (`parse_page`), без читання файлів;
- `analysis.py` — очищення, зведення, NumPy, кореляція;
- `main.py` — аргументи, читання файлів, запис результатів і коди завершення.
 