import argparse
import os
import sys

from app.config import APP_NAME, DEFAULT_HOST, DEFAULT_PORT, VERSION, is_loopback


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="localspaces",
        description="Hub local open source pour installer et lancer des projets ML/AI.",
    )
    parser.add_argument("--host", default=os.environ.get("LOCALSPACES_HOST", DEFAULT_HOST))
    parser.add_argument("--port", type=int, default=int(os.environ.get("LOCALSPACES_PORT", DEFAULT_PORT)))
    parser.add_argument("--open", action="store_true", help="Ouvre le navigateur automatiquement")
    parser.add_argument("--version", action="store_true", help="Affiche la version et quitte")
    parser.add_argument("--audit", action="store_true", help="Audite le catalogue et le système, puis quitte (code 1 si problèmes)")
    args = parser.parse_args()

    if args.version:
        print(f"{APP_NAME} {VERSION}")
        return

    if args.audit:
        from app import system
        from app.catalog import audit_catalog, load_catalog

        issues = audit_catalog()
        print(f"Audit du catalogue ({len(load_catalog())} projets): {len(issues)} problème(s)")
        for issue in issues:
            print(f"  - {issue}")
        s = system.detect()
        gpus = [g["name"] for g in s["gpus"]["gpus"]] or ["aucun"]
        print(f"Système: {s['os'].get('edition') or s['os'].get('distro')} | RAM {s['ram']['total_gb']} Go | "
              f"CPU {s['cpu']['cores']} cœurs | GPU: {', '.join(gpus)} | CUDA: {s['gpus']['cuda_available']} | "
              f"Python {s['python']['version']} | disque libre {s['disk']['free_gb']} Go")
        sys.exit(1 if issues else 0)

    if not is_loopback(args.host):
        print("Refus: LocalSpaces n'écoute que sur une adresse locale (127.0.0.1 / localhost).")
        print("Définissez LOCALSPACES_ALLOW_REMOTE=1 pour forcer (déconseillé, non sécurisé).")
        sys.exit(2)

    url = f"http://{args.host}:{args.port}"
    print(f"{APP_NAME} — démarrage sur {url}")
    if args.open:
        import webbrowser
        webbrowser.open(url)

    import uvicorn
    uvicorn.run("app.main:app", host=args.host, port=args.port, reload=False, log_level="info")


if __name__ == "__main__":
    main()
