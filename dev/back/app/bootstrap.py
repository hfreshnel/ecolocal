"""One command from an empty PostgreSQL to a filled Riveo database (D32).

    python -m app.bootstrap --admin-url URL --env-out FILE

URL is a role allowed to create databases and roles, on any machine (local, Coolify, Neon, a VPS).
FILE, outside the repository, receives one address per role. Then paste its DATABASE_URL into /setup/.

Steps, in order (all by default, --steps to choose, --skip to leave some out):

    setup      base, roles, schemas, pipeline tables, Riveo migrations        app.setup_db
    velo       pipeline vélo: Lovélo stations and status, bike parkings,      etl.run_velo (branch penaclaire)
               OpenAgenda events when an OpenAgenda key is given
    counters   fil rouge: hourly bike counts of the Métropole portal          chargement/load_comptages.py
    gtfs       Astuce GTFS: download, clean, load into transport              collecte/transform/chargement (Axel)
    realtime   one Astuce real-time cycle (positions, delays)                 etl.run_astuce_realtime (Axel)
    simulation simulated ridership, the bulk of the 15 GB; the API does not   simulation.frequentation (Axel)
               read it: only with --with-simulation
    riveo      zones, a badge per station, demo users, merchants, offers      app.seed (+ app.sync)

The pipelines run from their own branches, checked out in .pipelines/ (git worktrees) with their own virtualenv,
unchanged: each one only receives its address (VELO_PG_DSN, PG_DSN). Without an OpenAgenda key, --real-data DIR loads
the files the vélo pipeline already produced (stations, events, parkings) and simulates 4 weeks of Lovélo history.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import psycopg

from app.setup_db import ROLES, grant_existing, setup, with_credentials

BACK = Path(__file__).resolve().parents[1]
REPO = BACK.parents[1]
PIPELINES_DIR = REPO / ".pipelines"
STEPS = ("setup", "velo", "counters", "gtfs", "realtime", "simulation", "riveo")
DEFAULT_REFS = {"velo": "origin/penaclaire", "metropole": "origin/axel-bus-metro-ecolocal"}
KEYS = ("METROPOLE_URI", "VELO_URI", "OWNER_URI", "DATABASE_URL")


class StepFailed(Exception):
    pass


def say(text: str) -> None:
    print(text, flush=True)


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    say("  $ " + " ".join(cmd[1:] if cmd[0].endswith(("python", "python.exe")) else cmd))
    full = {**os.environ, **(env or {}), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    code = subprocess.call(cmd, cwd=cwd, env=full)
    if code != 0:
        raise StepFailed(f"commande en échec (code {code}) dans {cwd.name}")


def checkout(name: str, ref: str) -> Path:
    """A git worktree of the pipeline branch, refreshed at each run."""
    path = PIPELINES_DIR / name
    run(["git", "fetch", "--quiet", "origin"], REPO)
    if not (path / ".git").exists():
        PIPELINES_DIR.mkdir(exist_ok=True)
        run(["git", "worktree", "add", "--force", "--detach", str(path), ref], REPO)
    else:
        run(["git", "checkout", "--quiet", "--detach", ref], path)
    return path


def pipeline_python(dirs: list[Path], given: str | None) -> str:
    """One virtualenv for both pipelines, reinstalled only when their requirements change."""
    if given:
        return given
    venv = PIPELINES_DIR / "venv"
    exe = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    reqs = [d / "requirements.txt" for d in dirs if (d / "requirements.txt").exists()]
    digest = hashlib.sha256(b"".join(r.read_bytes() for r in reqs)).hexdigest()
    marker = venv / "requirements.sha256"
    if not exe.exists():
        run([sys.executable, "-m", "venv", str(venv)], REPO)
    if not marker.exists() or marker.read_text() != digest:
        cmd = [str(exe), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
        for r in reqs:
            cmd += ["-r", str(r)]
        run(cmd, REPO)
        marker.write_text(digest)
    return str(exe)


def read_env(path: Path) -> dict[str, str]:
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def write_env(path: Path, urls: dict[str, str], admin_url: str) -> None:
    import secrets

    previous = read_env(path)
    lines = ["# Riveo database addresses, written by app.bootstrap. Keep this file private."]
    lines += [f"{k}={urls[k]}" for k in KEYS]
    lines += [f"RIVEO_ADMIN_KEY={previous.get('RIVEO_ADMIN_KEY') or secrets.token_urlsafe(24)}", f"ADMIN_URL={admin_url}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def summary(owner_uri: str) -> None:
    from psycopg.rows import dict_row

    from app.data import status

    with psycopg.connect(owner_uri, row_factory=dict_row) as conn:
        for s in status.sources(conn):
            figures = ", ".join(f"{k} {v}" for k, v in s["figures"].items() if v is not None)
            say(f"  {s['label']:<28} {'chargé' if s['loaded'] else 'vide':<7} {figures}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--admin-url", default=os.getenv("ADMIN_URL"), help="rôle qui crée bases et rôles (ou ADMIN_URL)")
    p.add_argument("--env-out", required=True, help="fichier HORS du dépôt qui reçoit les adresses")
    p.add_argument("--database", default="riveo")
    p.add_argument("--role-prefix", default="", help="préfixe des rôles (plusieurs bases sur un même serveur)")
    p.add_argument("--steps", help="étapes à lancer, séparées par des virgules : " + ",".join(STEPS))
    p.add_argument("--skip", default="", help="étapes à sauter, séparées par des virgules")
    p.add_argument("--with-simulation", action="store_true", help="ajoute la fréquentation simulée (plusieurs Go)")
    p.add_argument("--oa-key", default=os.getenv("OA_KEY"), help="clé OpenAgenda (ou OA_KEY) pour les événements")
    p.add_argument("--real-data", help="dossier des fichiers du pipeline vélo, à la place de sa collecte en direct")
    p.add_argument("--velo-dir", help="copie du pipeline vélo (sinon branche origin/penaclaire dans .pipelines/)")
    p.add_argument("--metropole-dir", help="copie du pipeline métropole (sinon branche d'Axel dans .pipelines/)")
    p.add_argument("--python", help="interpréteur des pipelines (sinon un virtualenv dans .pipelines/venv)")
    p.add_argument("--simulation-start", default="2024-01-01")
    p.add_argument("--keep-going", action="store_true", help="continue après une étape en échec")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252

    if not a.admin_url:
        sys.exit("--admin-url ou ADMIN_URL requis.")
    env_out = Path(a.env_out).resolve()
    if REPO in env_out.parents:
        sys.exit("Le fichier des adresses doit être HORS du dépôt (secrets).")
    steps = [s for s in (a.steps.split(",") if a.steps else STEPS) if s]
    unknown = set(steps) - set(STEPS) | set(filter(None, a.skip.split(","))) - set(STEPS)
    if unknown:
        sys.exit(f"Étapes inconnues : {', '.join(sorted(unknown))}. Possibles : {', '.join(STEPS)}.")
    steps = [s for s in steps if s not in a.skip.split(",")]
    if "simulation" in steps and not a.with_simulation and not a.steps:
        steps.remove("simulation")

    # Addresses: created by the setup step, or read from a previous run.
    urls = read_env(env_out)
    if "setup" not in steps and not all(k in urls for k in KEYS):
        sys.exit(f"{env_out} ne contient pas les adresses : lancez d'abord l'étape setup.")

    needs_velo = "velo" in steps and not a.real_data
    needs_metro = any(s in steps for s in ("counters", "gtfs", "realtime", "simulation"))
    dirs: dict[str, Path] = {}
    failures: list[str] = []
    started = time.monotonic()

    def step(name: str, fn, key: str = "") -> None:
        t = time.monotonic()
        say(f"\n== {name}")
        try:
            fn()
            say(f"   ok ({time.monotonic() - t:.0f} s)")
        except (StepFailed, psycopg.Error, OSError) as exc:
            say(f"   ÉCHEC : {exc}")
            failures.append(name)
            if not a.keep_going:
                say(f"\nArrêt après cet échec. Corrigez puis relancez à partir de l'étape"
                    f"{' (--steps ' + key + ',…)' if key else ''}, ou ajoutez --keep-going.")
                sys.exit(1)

    def do_setup() -> None:
        urls.update(setup(a.admin_url, a.database, prefix=a.role_prefix, pipeline_schemas=True))
        write_env(env_out, urls, a.admin_url)
        say(f"  adresses écrites dans {env_out}")

    def prepare() -> None:
        if needs_velo:
            dirs["velo"] = Path(a.velo_dir).resolve() if a.velo_dir else checkout("velo", DEFAULT_REFS["velo"])
        if needs_metro:
            dirs["metropole"] = (Path(a.metropole_dir).resolve() if a.metropole_dir
                                 else checkout("metropole", DEFAULT_REFS["metropole"]))
        dirs["python"] = Path(pipeline_python(list(dirs.values()), a.python))

    def py() -> str:
        return str(dirs["python"])

    def do_velo() -> None:
        env = {"VELO_PG_DSN": urls["VELO_URI"], "OA_KEY": a.oa_key or ""}
        if a.oa_key:
            run([py(), "-m", "etl.run_velo"], dirs["velo"], env)
        else:
            say("  pas de clé OpenAgenda : stations, relevé et stationnements seulement (événements : --oa-key ou --real-data)")
            for etape in ("stations", "status", "parkings"):
                run([py(), "-m", "etl.run_velo", "--etape", etape], dirs["velo"], env)

    metro_env = lambda: {"PG_DSN": urls["METROPOLE_URI"]}  # noqa: E731

    def do_counters() -> None:
        run([py(), "chargement/load_comptages.py"], dirs["metropole"], metro_env())

    def do_gtfs() -> None:
        for cmd in (["-m", "collecte.astuce_gtfs_collector"], ["-m", "transform.clean_gtfs"],
                    ["-m", "chargement.load_gtfs", "--init-schema"]):
            run([py(), *cmd], dirs["metropole"], metro_env())

    def do_realtime() -> None:
        run([py(), "-m", "etl.run_astuce_realtime", "--cycles", "1"], dirs["metropole"], metro_env())

    def do_simulation() -> None:
        cleaned = sorted((dirs["metropole"] / "data/astuce/cleaned").glob("astuce_gtfs_*"))
        if not cleaned:
            raise StepFailed("aucun GTFS nettoyé : lancez d'abord l'étape gtfs")
        out = dirs["metropole"] / "data/astuce/simulation/frequentation_transports"
        run([py(), "-m", "simulation.frequentation", "--gtfs", str(cleaned[-1]), "--start", a.simulation_start,
             "--end", date.today().isoformat(), "--output", str(out)], dirs["metropole"], metro_env())
        run([py(), "-m", "chargement.load_frequentation", "--start-month", a.simulation_start[:7],
             "--end-month", date.today().isoformat()[:7]], dirs["metropole"], metro_env())

    def do_grants() -> None:
        u = urlsplit(a.admin_url)
        grant_existing(with_credentials(a.admin_url, u.username, u.password or "", a.database), {r: a.role_prefix + r for r in ROLES})

    def do_riveo() -> None:
        env = {"OWNER_URI": urls["OWNER_URI"], "VELO_URI": urls["VELO_URI"], "RIVEO_ENV_FILE": ""}
        cmd = [sys.executable, "-m", "app.seed", "--reset", "--keys-out", str(env_out.with_name(env_out.stem + "-merchant.env"))]
        if a.real_data:
            cmd += ["--real-data", a.real_data]
        run(cmd, BACK, env)

    if "setup" in steps:
        step("setup : base, rôles, schémas, migrations", do_setup, "setup")
    if needs_velo or needs_metro:
        step("pipelines : branches et virtualenv", prepare)
    for name, label, fn in (("velo", "pipeline vélo", do_velo), ("counters", "compteurs vélo (fil rouge)", do_counters),
                            ("gtfs", "GTFS Astuce", do_gtfs), ("realtime", "temps réel Astuce", do_realtime),
                            ("simulation", "fréquentation simulée", do_simulation)):
        if name in steps and not (name == "velo" and a.real_data):
            step(label, fn, name)
    step("droits de lecture pour Riveo", do_grants)
    if "riveo" in steps:
        step("riveo : zones, badges, démonstration", do_riveo, "riveo")

    say("\nÉtat de la base")
    summary(urls["OWNER_URI"])
    minutes = (time.monotonic() - started) / 60
    if failures:
        say(f"\nTerminé en {minutes:.1f} min avec des échecs : {', '.join(failures)}.")
        sys.exit(1)
    say(f"\nTerminé en {minutes:.1f} min. Collez la ligne DATABASE_URL de {env_out} dans la page /setup/ de l'API.")


if __name__ == "__main__":
    main()
