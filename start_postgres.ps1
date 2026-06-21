param(
    [string]$DbUser = "postgres",
    [string]$DbPassword = "111",
    [string]$DbName = "hardware_store_site",
    [string]$Host = "127.0.0.1",
    [int]$Port = 5432
)

$env:DATABASE_URL = "postgresql+psycopg://$DbUser:$DbPassword@$Host:$Port/$DbName"
python run.py
