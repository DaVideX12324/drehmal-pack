"""
Przełącza instancję gracza z AutoModpacka na unsup.

Co robi (bez --apply tylko wypisuje plan):
  1. Odkłada do <instancja>/_przed_unsup/ jary AutoModpacka.
  2. Odkłada jary modów, które dostarcza paczka (to samo id moda), ale w INNYM pliku niż w paczce
     — unsup nie zna id modów, więc inaczej powstałby duplikat. Identyczne pliki zostają (unsup je przejmie).
  3. Kopiuje unsup.jar i unsup.ini do folderu instancji.

Użycie:
  python -I switch_instance.py <folder_instancji> <folder_paczki> <folder_serwera> [--apply]
"""
import json
import os
import shutil
import sys
import tomllib
import zipfile

BACKUP_DIR_NAME = "_przed_unsup"


def mod_id_of(jar_path):
    try:
        with zipfile.ZipFile(jar_path) as jar:
            if "fabric.mod.json" not in jar.namelist():
                return None
            raw = jar.read("fabric.mod.json").decode("utf-8", errors="replace")
            return json.loads(raw, strict=False).get("id")
    except (zipfile.BadZipFile, OSError, json.JSONDecodeError):
        return None


def pack_client_files(pack_dir):
    """Nazwy plików, które paczka instaluje u gracza (side both/client)."""
    filenames = set()
    mods_dir = os.path.join(pack_dir, "mods")
    for name in os.listdir(mods_dir):
        path = os.path.join(mods_dir, name)
        if name.endswith(".pw.toml"):
            with open(path, "rb") as file:
                metafile = tomllib.load(file)
            if metafile.get("side", "both") in ("both", "client"):
                filenames.add(metafile["filename"])
        elif name.endswith(".jar"):
            filenames.add(name)
    return filenames


def pack_client_mod_ids(server_dir, client_filenames):
    """Id modów z paczki — odczytane z jarów serwera (paczka powstała z nich)."""
    ids = set()
    folders = [
        os.path.join(server_dir, "mods"),
        os.path.join(server_dir, "automodpack", "host-modpack", "main", "mods"),
    ]
    for folder in folders:
        if not os.path.isdir(folder):
            continue
        for name in os.listdir(folder):
            if name in client_filenames:
                mod_id = mod_id_of(os.path.join(folder, name))
                if mod_id:
                    ids.add(mod_id)
    return ids


def main():
    instance_dir, pack_dir, server_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    apply_changes = "--apply" in sys.argv

    mods_dir = os.path.join(instance_dir, "mods")
    backup_dir = os.path.join(instance_dir, BACKUP_DIR_NAME)
    client_filenames = pack_client_files(pack_dir)
    pack_ids = pack_client_mod_ids(server_dir, client_filenames)
    print(f"paczka u gracza: {len(client_filenames)} plików, rozpoznane id: {len(pack_ids)}")

    to_move = []
    kept_identical = []
    for name in sorted(os.listdir(mods_dir)):
        path = os.path.join(mods_dir, name)
        if not name.endswith(".jar"):
            continue
        if name.lower().startswith("automodpack"):
            to_move.append((name, "AutoModpack"))
            continue
        mod_id = mod_id_of(path)
        if mod_id in pack_ids:
            if name in client_filenames:
                kept_identical.append(name)
            else:
                to_move.append((name, f"paczka ma {mod_id} w innym pliku"))

    print("\n== Odłożę do", BACKUP_DIR_NAME)
    for name, reason in to_move:
        print(f"   {name:60} ({reason})")
    print("\n== Zostają (ta sama nazwa co w paczce — unsup sprawdzi hash):")
    for name in kept_identical:
        print(f"   {name}")

    if not apply_changes:
        print("\n(próba — nic nie zmieniono; dodaj --apply)")
        return

    os.makedirs(backup_dir, exist_ok=True)
    for name, _ in to_move:
        shutil.move(os.path.join(mods_dir, name), os.path.join(backup_dir, name))
    for name in ("unsup.jar", "unsup.ini"):
        shutil.copy2(os.path.join(pack_dir, "unsup", name), os.path.join(instance_dir, name))
    print(f"\nPrzeniesiono {len(to_move)} plików, skopiowano unsup.jar i unsup.ini.")


if __name__ == "__main__":
    main()
