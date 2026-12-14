"""
Synchronizuje paczkę packwiz z jarami serwera (po aktualizacji modów przez woflo) i wypycha ją na GitHuba.

Porównanie idzie po hashach plików, nie po nazwach:
  - jar serwera z tym samym hashem co w paczce          -> bez zmian
  - jar serwera, którego nie ma w paczce                 -> Modrinth (po SHA-512); gdy go tam nie ma —
                                                            `packwiz curseforge detect`; gdy i tam nie — sam jar
  - metaplik / jar paczki, którego nie ma już na serwerze -> usunięty (stara wersja albo usunięty mod)

Mod zaktualizowany z Modrinth zachowuje stronę (side) ze swojego starego metapliku.
Mody z automodpack/host-modpack/main/mods są zawsze "client".

Użycie:
  python -I sync_from_server.py <folder_serwera> <folder_paczki> [--dry-run] [--no-push]
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib
import urllib.request
from datetime import datetime

API = "https://api.modrinth.com/v2"
USER_AGENT = "drehmal-pack-builder/1.0"


# ---------- pomocnicze ----------

def file_hash(path, algorithm):
    digest = hashlib.new(algorithm)
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def api_request(url, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def toml_string(value):
    return json.dumps(value, ensure_ascii=False)


def write_modrinth_metafile(path, name, filename, side, url, sha512, project_id, version_id):
    lines = [
        f"name = {toml_string(name)}",
        f"filename = {toml_string(filename)}",
        f"side = {toml_string(side)}",
        "",
        "[download]",
        f"url = {toml_string(url)}",
        'hash-format = "sha512"',
        f"hash = {toml_string(sha512)}",
        "",
        "[update]",
        "[update.modrinth]",
        f"mod-id = {toml_string(project_id)}",
        f"version = {toml_string(version_id)}",
        "",
    ]
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(lines))


def side_from_project(project):
    if project.get("client_side") == "unsupported":
        return "server"
    if project.get("server_side") == "unsupported":
        return "client"
    return "both"


def run(command, cwd):
    print("   >", " ".join(os.path.basename(part) if os.sep in part else part for part in command))
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(result.stdout[-2000:])
        print(result.stderr[-2000:])
        raise SystemExit(f"BŁĄD: polecenie zakończyło się kodem {result.returncode}")
    return result


# ---------- stan serwera i paczki ----------

def load_server_only(pack_dir):
    """Początki nazw jarów, które zostają tylko na serwerze (plik .tools/server_only.txt)."""
    prefixes = ["automodpack"]
    path = os.path.join(pack_dir, ".tools", "server_only.txt")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as file:
            for line in file:
                line = line.split("#", 1)[0].strip().lower()
                if line:
                    prefixes.append(line)
    return prefixes


def server_jars(server_dir, server_only):
    """Lista (ścieżka, wymuszona_strona) wszystkich jarów, które mają trafić do paczki."""
    jars = []
    mods = os.path.join(server_dir, "mods")
    for name in sorted(os.listdir(mods)):
        if not name.endswith(".jar"):
            continue
        if name.lower().startswith(tuple(server_only)):
            continue
        jars.append((os.path.join(mods, name), None))
    client_mods = os.path.join(server_dir, "automodpack", "host-modpack", "main", "mods")
    if os.path.isdir(client_mods):
        for name in sorted(os.listdir(client_mods)):
            if name.endswith(".jar"):
                jars.append((os.path.join(client_mods, name), "client"))
    return jars


def pack_entries(pack_mods):
    """Słownik: ścieżka pliku w paczce -> dane potrzebne do porównania."""
    entries = {}
    for name in sorted(os.listdir(pack_mods)):
        path = os.path.join(pack_mods, name)
        if name.endswith(".pw.toml"):
            with open(path, "rb") as file:
                metafile = tomllib.load(file)
            download = metafile["download"]
            update = metafile.get("update", {})
            entries[path] = {
                "kind": "metafile",
                "hash_format": download["hash-format"],
                "hash": download["hash"].lower(),
                "side": metafile.get("side", "both"),
                "modrinth_id": update.get("modrinth", {}).get("mod-id"),
            }
        elif name.endswith(".jar"):
            entries[path] = {"kind": "jar", "hash_format": "sha512", "hash": file_hash(path, "sha512")}
    return entries


# ---------- główna logika ----------

def main():
    server_dir, pack_dir = sys.argv[1], sys.argv[2]
    dry_run = "--dry-run" in sys.argv
    push = "--no-push" not in sys.argv
    pack_mods = os.path.join(pack_dir, "mods")
    packwiz = os.path.join(pack_dir, ".tools", "packwiz.exe")

    print("== Synchronizacja paczki z serwerem")
    entries = pack_entries(pack_mods)
    used_entries = set()
    new_jars = []

    # 1. które jary serwera już są w paczce (po hashu)
    for jar_path, forced_side in server_jars(server_dir, load_server_only(pack_dir)):
        hashes = {"sha512": file_hash(jar_path, "sha512"), "sha1": file_hash(jar_path, "sha1")}
        match = None
        for entry_path, entry in entries.items():
            if hashes.get(entry["hash_format"]) == entry["hash"]:
                match = entry_path
                break
        if match:
            used_entries.add(match)
        else:
            new_jars.append((jar_path, forced_side, hashes["sha512"]))

    stale_entries = [path for path in entries if path not in used_entries]
    if not new_jars and not stale_entries:
        print("   Paczka jest zgodna z serwerem — nic do zrobienia.")
        return

    print(f"   nowe / zmienione jary na serwerze: {len(new_jars)}")
    for jar_path, _, _ in new_jars:
        print("     +", os.path.basename(jar_path))
    print(f"   pliki paczki, których nie ma już na serwerze: {len(stale_entries)}")
    for path in stale_entries:
        print("     -", os.path.basename(path))
    if dry_run:
        print("   (--dry-run: nic nie zmieniono)")
        return

    # 2. stara strona (side) każdego projektu Modrinth — żeby aktualizacja jej nie zmieniła
    old_side_by_project = {}
    for path in stale_entries:
        entry = entries[path]
        if entry.get("modrinth_id"):
            old_side_by_project[entry["modrinth_id"]] = entry["side"]

    # 3. usuń nieaktualne pliki paczki (nowe wersje zapiszemy za chwilę)
    for path in stale_entries:
        os.remove(path)

    # 4. nowe jary: najpierw Modrinth
    versions = {}
    if new_jars:
        versions = api_request(f"{API}/version_files",
                               {"hashes": [sha for _, _, sha in new_jars], "algorithm": "sha512"})
    jars_for_curseforge = []
    for jar_path, forced_side, sha512 in new_jars:
        version = versions.get(sha512)
        if version is None:
            shutil.copy2(jar_path, os.path.join(pack_mods, os.path.basename(jar_path)))
            jars_for_curseforge.append(os.path.basename(jar_path))
            print("   ? nie ma w Modrinth, sprawdzę CurseForge:", os.path.basename(jar_path))
            continue
        project = api_request(f"{API}/project/{version['project_id']}")
        side = forced_side or old_side_by_project.get(project["id"]) or side_from_project(project)
        file_info = next(f for f in version["files"] if f["hashes"].get("sha512") == sha512)
        write_modrinth_metafile(
            os.path.join(pack_mods, f"{project['slug']}.pw.toml"),
            project["title"], file_info["filename"], side,
            file_info["url"], sha512, project["id"], version["id"],
        )
        print(f"   MR {side:6} {project['slug']} -> {file_info['filename']}")

    # 5. reszta: CurseForge (jary, których tam nie ma, zostają w paczce jako pliki)
    #    najpierw refresh — packwiz nie wczyta paczki, gdy indeks wskazuje usunięte metapliki
    run([packwiz, "refresh"], pack_dir)
    if jars_for_curseforge:
        result = run([packwiz, "curseforge", "detect"], pack_dir)
        for line in result.stdout.splitlines():
            if "matched" in line or "Detection" in line:
                print("     ", line.strip())

    # 6. indeks + git
    run([packwiz, "refresh"], pack_dir)
    run(["git", "add", "-A"], pack_dir)
    status = run(["git", "status", "--porcelain"], pack_dir).stdout.strip()
    if not status:
        print("   Brak zmian w repo.")
        return
    message = "Aktualizacja modów serwera " + datetime.now().strftime("%Y-%m-%d %H:%M")
    run(["git", "commit", "-m", message], pack_dir)
    if push:
        run(["git", "push"], pack_dir)
        print("   Wypchnięto:", message)
    else:
        print("   Zacommitowano (bez push):", message)


if __name__ == "__main__":
    main()
