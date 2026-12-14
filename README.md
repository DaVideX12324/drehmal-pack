# Drehmal — paczka modów serwera

Mody serwera Drehmal (Minecraft 1.20.1, Fabric 0.20.1) w formacie [packwiz](https://packwiz.infra.link/).
Gracze dostają je automatycznie przez [unsup](https://modrinth.com/mod/unsup): przy każdym starcie gry unsup
porównuje folder z paczką i dociąga zmiany, zanim Minecraft się załaduje.

## Instalacja (ATLauncher) — raz

1. Zainstaluj w ATLauncherze paczkę **Drehmal 2.2.2f** (albo użyj swojej instancji Drehmala na 1.20.1 Fabric).
2. Pobierz z folderu [`unsup/`](unsup/) trzy pliki: `unsup.jar`, `unsup.ini` i `drehmal-agent.jar`, i wrzuć je do
   **głównego folderu instancji** (tam, gdzie są `mods`, `config`, `options.txt`). W ATLauncherze: instancja →
   *Open Folder*.
3. Instancja → *Settings* → zakładka *Java/Minecraft* → **Java Parameters**: dopisz na końcu (kolejność ważna)
   ```
   -javaagent:drehmal-agent.jar=backup -javaagent:unsup.jar -javaagent:drehmal-agent.jar
   ```
   Jeśli pole było puste, wpisz całość (domyślne flagi ATLaunchera + agenci):
   ```
   -XX:+UnlockExperimentalVMOptions -XX:+UseG1GC -XX:G1NewSizePercent=20 -XX:G1ReservePercent=20 -XX:MaxGCPauseMillis=50 -XX:G1HeapRegionSize=32M -javaagent:drehmal-agent.jar=backup -javaagent:unsup.jar -javaagent:drehmal-agent.jar
   ```
   Zapisz przyciskiem **Save**.
4. Jeśli masz w `mods` AutoModpacka (`automodpack-*.jar`, `automodpack-generated.jar`) — usuń go.
5. Uruchom grę. Przy pierwszym starciu unsup pobierze mody (okienko z paskiem postępu), potem już tylko zmiany.

Jeśli unsup zapyta o konflikt pliku (masz już ten sam mod w innej wersji) — wybierz zastąpienie; stary plik
zostanie odłożony obok, nie skasowany.

Twoje własne mody (np. shadery, minimapy) zostają — unsup usuwa tylko pliki, które sam wcześniej zainstalował.

`drehmal-agent.jar` jest w parametrach dwa razy, wokół unsup:
- **przed unsup** (`=backup`): jeśli zawartość `mods` zmieniła się od ostatniej kopii, pakuje cały folder do
  `mods_kopie/mods_<data>.zip` (5 ostatnich kopii),
- **po unsup**: jeśli ten sam mod leży w `mods` dwa razy (np. Twoja nowsza wersja + wersja z paczki), zostawia
  wersję z paczki (zgodną z serwerem), a resztę przenosi do `mods_duplikaty/`.

Źródło: `.tools/drehmal-agent/`.

## Dla admina — aktualizacja automatyczna

`server update.bat` na serwerze robi wszystko sam:
1. `wolfo.jar --update-only` — aktualizuje mody serwera z Modrinth,
2. `.tools/sync_from_server.py` — porównuje jary serwera z paczką po hashach, podmienia zmienione mody
   (Modrinth, a gdy go tam nie ma — `packwiz curseforge detect`), usuwa stare, robi commit i push,
3. startuje serwer.

Ręcznie: `python -I .tools\sync_from_server.py "<folder serwera>" . [--dry-run] [--no-push]`.

Mody tylko dla serwera (np. mob-stacker) są wpisane w `.tools/server_only.txt` — synchronizacja ich nie dodaje
do paczki.

## Dla admina — zmiana modów ręcznie

Narzędzie: `.tools/packwiz.exe` (nie ma go w repo — binarka z
[GitHub Actions packwiz](https://github.com/packwiz/packwiz/actions)).

```powershell
.tools\packwiz.exe modrinth add <slug>        # dodaj mod z Modrinth
.tools\packwiz.exe curseforge add <slug>      # dodaj mod z CurseForge
.tools\packwiz.exe update <nazwa>             # zaktualizuj jeden mod (albo --all)
.tools\packwiz.exe remove <nazwa>             # usuń mod
.tools\packwiz.exe refresh                    # po ręcznych zmianach plików
```

Potem `git commit` + `git push` — gracze dostaną zmianę przy następnym starcie gry.
Te same mody trzeba też zmienić w `mods` serwera (serwer nie korzysta z unsup).

`side` w `mods/*.pw.toml`: `both` (gracz i serwer), `client` (tylko gracz), `server` (tylko serwer).

`.tools/build_from_server.py` — jednorazowy skrypt, którym paczka została zbudowana z jarów serwera
(Modrinth po SHA-512; resztę rozpoznał `packwiz curseforge detect`).
