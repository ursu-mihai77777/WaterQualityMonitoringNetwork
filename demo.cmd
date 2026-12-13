@echo off
setlocal
set "ACTION=%~1"
set "NODE=%~2"
set "DURATION=%~3"
if "%NODE%"=="" set "NODE=node1"
if "%ACTION%"=="" goto help

if /I "%ACTION%"=="offline" (
  docker kill wq-%NODE% >nul && echo %NODE% a cazut. In dashboard devine OFFLINE in cateva secunde.
  goto end
)
if /I "%ACTION%"=="online" (
  docker start wq-%NODE% >nul && echo %NODE% a pornit din nou.
  goto end
)
if /I "%ACTION%"=="start" (
  docker compose up -d && echo Sistem pornit. Grafana: http://localhost:3000
  goto end
)
if /I "%ACTION%"=="stop-all" (
  docker compose down && echo Sistem oprit.
  goto end
)

for %%E in (acid base mud hot slow_ph_drift stuck spike stop) do if /I "%ACTION%"=="%%E" goto inject
echo Comanda necunoscuta: %ACTION%
goto help

:inject
set "PAYLOAD=%ACTION%"
if not "%DURATION%"=="" set "PAYLOAD=%ACTION%:%DURATION%"
docker exec wq-mosquitto mosquitto_pub -q 1 -t "sim/%NODE%/inject" -m "%PAYLOAD%" && echo Trimis "%PAYLOAD%" catre %NODE%. Apare la urmatoarea citire (maxim 5 s).
goto end

:help
echo.
echo Utilizare: demo ^<comanda^> [nod] [durata in citiri]
echo.
echo Evenimente de poluare (implicit node1, 15-40 citiri, o citire = 5 s):
echo   demo acid node1        pH scade brusc (deversare acida, otet)
echo   demo base node1        pH creste brusc (bicarbonat)
echo   demo mud node2         apa tulbure (pamant, sedimente)
echo   demo hot node1         apa calda (deversare industriala)
echo   demo slow_ph_drift     pH scade lent (poluare greu de observat)
echo   demo spike node1       valoare aberanta de scurta durata
echo   demo stuck node1       senzor blocat pe o valoare
echo   demo acid node1 10     eveniment cu durata aleasa (10 citiri = 50 s)
echo   demo stop node1        opreste evenimentul curent
echo.
echo Statii si sistem:
echo   demo offline node1     statia cade (testeaza last will)
echo   demo online node1      statia revine
echo   demo start             porneste tot sistemul
echo   demo stop-all          opreste tot sistemul
echo.

:end
endlocal
