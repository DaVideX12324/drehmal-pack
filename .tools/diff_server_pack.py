"""Porównuje jary serwera (mods + host-modpack) z plikami opisanymi w paczce packwiz."""
import os
import sys
import tomllib

server_dir, pack_dir = sys.argv[1], sys.argv[2]

server_files = set()
for folder in (os.path.join(server_dir, "mods"),
               os.path.join(server_dir, "automodpack", "host-modpack", "main", "mods")):
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            if name.endswith(".jar") and not name.lower().startswith("automodpack"):
                server_files.add(name)

pack_files = set()
mods_dir = os.path.join(pack_dir, "mods")
for name in os.listdir(mods_dir):
    path = os.path.join(mods_dir, name)
    if name.endswith(".pw.toml"):
        with open(path, "rb") as file:
            pack_files.add(tomllib.load(file)["filename"])
    elif name.endswith(".jar"):
        pack_files.add(name)

print(f"serwer: {len(server_files)} | paczka: {len(pack_files)}")
print("\n== Na serwerze, nie ma w paczce (nowe / zaktualizowane):")
for name in sorted(server_files - pack_files):
    print("   +", name)
print("\n== W paczce, nie ma na serwerze (usunięte / stare wersje):")
for name in sorted(pack_files - server_files):
    print("   -", name)
