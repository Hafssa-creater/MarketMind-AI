"""Validation locale reproductible de la version intégrée, sans entraînement ni téléchargement des données."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed"
sys.path.insert(0, str(ROOT))
from scripts.install_seller_final import install


def run(args, cwd=ROOT, env=None):
    print("\n> " + subprocess.list2cmdline([str(a) for a in args]), flush=True)
    subprocess.run([str(a) for a in args], cwd=cwd, env=env, check=True)


def validate_http():
    # Port libre dédié : ne jamais tester par erreur un ancien serveur sur 8000/8001.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    logpath=DATA/"final_api.log"
    with logpath.open("w",encoding="utf-8") as log:
        process=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app",
                                  "--host","127.0.0.1","--port",str(port)],
                                  cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError(f"Le serveur de validation s'est arrêté. Voir {logpath}")
                try:
                    with urlopen(base+"/api/health",timeout=1) as response:
                        if json.load(response).get("status")=="ok":
                            break
                except OSError:
                    time.sleep(0.5)
            else:
                raise RuntimeError(f"Démarrage API impossible. Voir {logpath}")
            env=dict(os.environ,MARKETMIND_API_URL=base)
            run([sys.executable,"-u","scripts/check_customer_api.py"],env=env)
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return "OK"


def frontend_build():
    frontend=ROOT/"frontend"
    npm=shutil.which("npm.cmd" if os.name=="nt" else "npm")
    if not npm:
        raise RuntimeError("Node.js/npm introuvable.")
    if not (frontend/"node_modules"/"vite").is_dir():
        run([npm,"ci"],cwd=frontend)
    run([npm,"run","build"],cwd=frontend)
    return "OK"


def application_notebook():
    # Exécuter le notebook dans le noyau local déjà utilisé pour Customer.
    # La version avec résultats est privée ; le notebook versionné reste reproductible.
    import nbformat
    from nbclient import NotebookClient
    notebook=nbformat.read(ROOT/"notebooks/03_application.ipynb",as_version=4)
    client=NotebookClient(notebook,timeout=600,kernel_name="marketmind-ai",
                          resources={"metadata":{"path":str(ROOT)}})
    client.execute()
    output=DATA/"03_application_final.ipynb"
    nbformat.write(notebook,output)
    print("Notebook exécuté :",output,flush=True)
    return "OK"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seller-zip",type=Path,help="ZIP final Seller ; sinon recherche à la racine et dans Downloads.")
    parser.add_argument("--skip-notebook",action="store_true",help="Ne pas exécuter le notebook ; état non validé.")
    args=parser.parse_args()
    DATA.mkdir(parents=True,exist_ok=True)
    report={"started_at":datetime.now(timezone.utc).isoformat(),
            "status":"INCOMPLET","stages":{},
            "scope":"Contrôles d'intégrité, HTTP, tests unitaires/dashboard, build et notebook. Aucun score A1 inventé.",
            "limitations":["A1 authentique et qrels indépendants non attestés par ce script.",
                           "F06 : état indisponible ; aucun cross-selling positif validé.",
                           "Photos et parcours React complets à vérifier visuellement."]}
    try:
        report["commit"]=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
        report["stages"]["seller_delivery"]=install(args.seller_zip)
        run([sys.executable,"-m","pytest","-q","tests/test_seller_delivery.py","tests/test_dashboard.py"])
        report["stages"]["pytest"]="OK"
        report["stages"]["http"]=validate_http()
        report["stages"]["frontend_build"]=frontend_build()
        report["stages"]["notebook"]= "NON EXECUTE" if args.skip_notebook else application_notebook()
        report["status"]="VALIDATION_AUTOMATIQUE_OK" if not args.skip_notebook else "VALIDATION_AUTOMATIQUE_SANS_NOTEBOOK"
    except Exception as exc:
        report["status"]="ECHEC"
        # Ne pas publier de données privées, garder uniquement la cause dans le fichier local.
        report["error"]=str(exc)
        raise
    finally:
        report["finished_at"]=datetime.now(timezone.utc).isoformat()
        path=DATA/"final_validation.json"
        path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print("\nBILAN :",report["status"],"—",path,flush=True)
    print("Les limites A1, F06 et la vérification visuelle restent explicites.",flush=True)


if __name__=="__main__":
    main()
