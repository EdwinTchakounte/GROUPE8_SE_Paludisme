import json, subprocess, sys
pdf, titres_f, sortie = sys.argv[1:4]
titres = json.load(open(titres_f))
n = int([l for l in subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout.splitlines() if l.startswith("Pages")][0].split()[-1])
textes = [subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), "-layout", pdf, "-"], capture_output=True, text=True).stdout for i in range(1, n + 1)]
debut = next(i for i, t in enumerate(textes) if "SOMMAIRE" not in t and any(l.strip() == "Résumé" for l in t.splitlines()))
pages, courant = {}, debut
norm = lambda s: " ".join(s.split())
for titre in titres:
    for i in range(courant, n):
        if any(norm(l) == norm(titre) for l in textes[i].splitlines()):
            pages[titre] = i + 1; courant = i; break
    else:
        print("introuvable :", titre)
json.dump(pages, open(sortie, "w"), ensure_ascii=False, indent=0)
print(len(pages), "/", len(titres), "titres ; corps à partir de la page", debut + 1)
