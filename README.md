# Drehmal — paczka modów serwera

Mody serwera Drehmal (Minecraft 1.20.1, Fabric 0.20.1) w formacie [packwiz](https://packwiz.infra.link/).
Gracze dostają je automatycznie przez [unsup](https://modrinth.com/mod/unsup): przy każdym starcie gry unsup
porównuje folder z paczką i dociąga zmiany, zanim Minecraft się załaduje.

## Instalacja (ATLauncher) — raz

1. Zainstaluj w ATLauncherze paczkę **Drehmal 2.2.2f** (albo użyj swojej instancji Drehmala na 1.20.1 Fabric).
2. Pobierz z folderu [`unsup/`](unsup/) dwa pliki: `unsup.jar` i `unsup.ini`, i wrzuć je do **głównego folderu
   instancji** (tam, gdzie są `mods`, `config`, `options.txt`). W ATLauncherze: instancja → *Open Folder*.
3. Instancja → *Settings* → zakładka *Java/Minecraft* → **Java Parameters**: dopisz na końcu
   ```
   -javaagent:unsup.jar
   ```
4. Jeśli masz w `mods` AutoModpacka (`automodpack-*.jar`, `automodpack-generated.jar`) — usuń go.
5. Uruchom grę. Przy pierwszym starciu unsup pobierze mody (okienko z paskiem postępu), potem już tylko zmiany.

Jeśli unsup zapyta o konflikt pliku (masz już ten sam mod w innej wersji) — wybierz zastąpienie; stary plik
zostanie odłożony obok, nie skasowany.

Twoje własne mody (np. shadery, minimapy) zostają — unsup usuwa tylko pliki, które sam wcześniej zainstalował.

## Dla admina — zmiana modów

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
