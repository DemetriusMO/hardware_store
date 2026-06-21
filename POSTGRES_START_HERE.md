# Быстрый запуск с PostgreSQL

Это финальная чистая версия проекта без старых `venv`, без SQLite-базы в архиве и с уже подготовленными локальными изображениями товаров.

## 1. Установи зависимости
```powershell
pip install -r requirements.txt
```

## 2. Восстанови базу из файла `hardware_store_site.sql`
Самый простой способ — выполнить файл через pgAdmin или `psql`.

## 3. Запусти сайт на PostgreSQL
```powershell
$env:DATABASE_URL="postgresql+psycopg://postgres:ТВОЙ_ПАРОЛЬ@127.0.0.1:5432/hardware_store_site"
python run.py
```

## Что уже исправлено
- пути к картинкам совпадают с тем, что записано в БД;
- изображения лежат в `app/static/uploads/products/`;
- проект не ломается на PostgreSQL из-за SQLite-специфичных `PRAGMA`;
- новые загрузки картинок тоже сохраняются в `app/static/uploads/products/`.
