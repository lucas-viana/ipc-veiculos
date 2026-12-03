import subprocess, json, re, sys
pdf = sys.argv[1]
n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
heads = [l.split('"')[1] for l in open("build.js").read().split("const SECOES = [")[1].split("];")[0].split("[") if '"' in l]
pages = {}
for p in range(4, n + 1):
    lines = [l.strip() for l in subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), pdf, "-"], capture_output=True, text=True).stdout.splitlines()]
    for h in heads:
        if h not in pages and any(l == h for l in lines):
            pages[h] = p - 1
print("faltando:", [h for h in heads if h not in pages])
json.dump(pages, open("pages.json", "w"), ensure_ascii=False)
