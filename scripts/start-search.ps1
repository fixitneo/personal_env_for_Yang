$Root = Split-Path -Parent $PSScriptRoot
docker compose -f (Join-Path $Root "docker\searxng\docker-compose.yml") up -d
