param(
    [string]$DbName = "hardware_store_site",
    [string]$DbUser = "postgres",
    [string]$Host = "127.0.0.1",
    [int]$Port = 5432
)

& "C:\Program Files\PostgreSQL\15\bin\psql.exe" -h $Host -p $Port -U $DbUser -d $DbName -f "hardware_store_site.sql"
