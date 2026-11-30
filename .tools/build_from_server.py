"""
Buduje metapliki packwiz (mods/*.pw.toml) z jarów serwera Drehmal.

Źródła:
  - <serwer>/mods/*.jar                          -> strona wg Modrinth (both / client / server)
  - <serwer>/automodpack/host-modpack/main/mods  -> zawsze "client" (mody tylko dla graczy)

Każdy jar szukamy po SHA-512 w Modrinth. Znalezione dostają metaplik z linkiem do CDN Modrinth.
Nieznalezione kopiujemy do mods/ paczki, żeby potem rozpoznał je `packwiz curseforge detect`.

Użycie:  python -I build_from_server.py <folder_serwera> <folder_paczki>
"""
import hashlib
import json
import os
import shutil
import sys
import urllib.request

API = "https://api.modrinth.com/v2"
USER_AGENT = "drehmal-pack-builder/1.0"
SKIPPED_PREFIXES = ("automodpack",)


def sha512_of(path):
    digest = hashlib.sha512()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def api_request(url, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def collect_jars(server_dir):
    """Zwraca listę (ścieżka, wymuszona_strona) — wymuszona_strona = None albo 'client'."""
    jars = []
    server_mods = os.path.join(server_dir, "mods")
    for name in sorted(os.listdir(server_mods)):
        if name.endswith(".jar") and not name.lower().startswith(SKIPPED_PREFIXES):
            jars.append((os.path.join(server_mods, name), None))
    client_mods = os.path.join(server_dir, "automodpack", "host-modpack", "main", "mods")
    if os.path.isdir(client_mods):
        for name in sorted(os.listdir(client_mods)):
            if name.endswith(".jar"):
                jars.append((os.path.join(client_mods, name), "client"))
    return jars


def side_from_project(project):
    client = project.get("client_side")
    server = project.get("server_side")
    if client == "unsupported":
        return "server"
    if server == "unsupported":
        return "client"
    return "both"


def toml_string(value):
    return json.dumps(value, ensure_ascii=False)


def write_metafile(path, name, filename, side, url, sha512, project_id, version_id):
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


def main():
    server_dir, pack_dir = sys.argv[1], sys.argv[2]
    pack_mods = os.path.join(pack_dir, "mods")
    os.makedirs(pack_mods, exist_ok=True)

    jars = collect_jars(server_dir)
    hashes = {}
    for path, forced_side in jars:
        hashes[sha512_of(path)] = (path, forced_side)
    print(f"jarów: {len(jars)}")

    versions = api_request(f"{API}/version_files", {"hashes": list(hashes), "algorithm": "sha512"})
    project_ids = sorted({version["project_id"] for version in versions.values()})
    projects = {}
    for start in range(0, len(project_ids), 100):
        chunk = project_ids[start:start + 100]
        for project in api_request(f"{API}/projects?ids=" + urllib.request.quote(json.dumps(chunk))):
            projects[project["id"]] = project

    found = 0
    used_slugs = set()
    unresolved = []
    for sha512, (path, forced_side) in hashes.items():
        version = versions.get(sha512)
        if version is None:
            unresolved.append(path)
            continue
        file_info = next(f for f in version["files"] if f["hashes"].get("sha512") == sha512)
        project = projects[version["project_id"]]
        side = forced_side or side_from_project(project)
        slug = project["slug"]
        if slug in used_slugs:
            print(f"  UWAGA: drugi jar tego samego projektu {slug}: {os.path.basename(path)} (pomijam)")
            continue
        used_slugs.add(slug)
        write_metafile(
            os.path.join(pack_mods, f"{slug}.pw.toml"),
            project["title"], file_info["filename"], side,
            file_info["url"], sha512, project["id"], version["id"],
        )
        found += 1
        print(f"  MR  {side:6} {slug:40} {os.path.basename(path)}")

    print(f"\nModrinth: {found} | do CurseForge: {len(unresolved)}")
    for path in unresolved:
        shutil.copy2(path, os.path.join(pack_mods, os.path.basename(path)))
        print(f"  ?   {os.path.basename(path)}")


if __name__ == "__main__":
    main()
