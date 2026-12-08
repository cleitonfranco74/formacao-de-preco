"""Retira a senha dos gabaritos (desfaz ferramentas/proteger_gabaritos.py).

Para cada exercício com senha em senhas_gabaritos.json, o script:
  1. decifra o "Gabarito comentado" e o põe aberto no index.html;
  2. decifra arquivos/<nome>.docx.enc em arquivos/<nome>.docx, apaga o .enc
     e troca os botões de download com cadeado por links comuns;
  3. decifra os dados do exercício usados pelo simulador e pela calculadora de
     preço e os põe no JSON "dados-modelo";
  4. tira o exercício da lista de seções protegidas.

Uso (na raiz do repositório):
    python ferramentas/liberar_gabaritos.py              # todos os exercícios
    python ferramentas/liberar_gabaritos.py secao1 ...   # só os indicados
Se a senha de um exercício estiver errada, ele fica como está e o script avisa.

Requer: pip install cryptography
"""
import base64, json, os, re, sys
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(RAIZ, "index.html")
PASTA = os.path.join(RAIZ, "arquivos")
SENHAS = os.path.join(RAIZ, "senhas_gabaritos.json")


def main():
    h = open(INDEX, encoding="utf-8").read()
    senhas = json.load(open(SENHAS, encoding="utf-8"))
    mp = re.search(r'(<script type="application/json" id="protecao-gabaritos">)(.*?)(</script>)', h, re.S)
    prot = json.loads(mp.group(2))
    md = re.search(r'(<script type="application/json" id="dados-modelo">)(.*?)(</script>)', h, re.S)
    modelo = json.loads(md.group(2))
    alvo = sys.argv[1:] or list(prot["secoes"])
    for secao in alvo:
        p = prot["secoes"].get(secao)
        if not p:
            print(f"{secao}: não está protegido"); continue
        if secao not in senhas:
            print(f"{secao}: sem senha em senhas_gabaritos.json — continua protegido"); continue
        chave = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=base64.b64decode(p["salt"]),
                           iterations=prot["iter"]).derive(senhas[secao].encode("utf-8"))
        aes = AESGCM(chave)
        dec = lambda b: aes.decrypt(b[:12], b[12:], None)
        try:
            assert dec(base64.b64decode(p["teste"])) == b"ok"
        except Exception:
            print(f"{secao}: senha errada — continua protegido"); continue
        # 1. gabarito comentado
        m = re.search(r'<div class="cadeado" data-secao="' + re.escape(secao) + r'" data-cifra="([^"]+)">.*?<p class="erro" aria-live="polite"></p>\s*</div>', h, re.S)
        if m:
            h = h[:m.start()] + dec(base64.b64decode(m.group(1))).decode("utf-8") + h[m.end():]
        # 2. gabarito .docx
        for b in set(re.findall(r'<button type="button" class="btn sec peq baixar-protegido" data-secao="' + re.escape(secao) + r'"[^>]*>.*?</button>', h)):
            enc = re.search(r'data-enc="([^"]+)"', b).group(1); nome = re.search(r'data-nome="([^"]+)"', b).group(1)
            texto = "Baixar gabarito (.docx)" if "gabarito" in b else "Baixar .docx"
            caminho = os.path.join(RAIZ, enc)
            if os.path.exists(caminho):
                open(os.path.join(PASTA, nome), "wb").write(dec(open(caminho, "rb").read()))
                os.remove(caminho)
            h = h.replace(b, f'<a class="btn sec peq" href="arquivos/{nome}" download>{texto}</a>')
        # 3. dados do simulador e da calculadora
        if "dados" in p:
            modelo[secao] = json.loads(dec(base64.b64decode(p["dados"])).decode("utf-8"))
        del prot["secoes"][secao]
        print(f"{secao}: liberado")
    h = h.replace(mp.group(0), mp.group(1) + json.dumps(prot) + mp.group(3), 1)
    md2 = re.search(r'(<script type="application/json" id="dados-modelo">)(.*?)(</script>)', h, re.S)
    h = h[:md2.start()] + md2.group(1) + json.dumps(modelo, ensure_ascii=False) + md2.group(3) + h[md2.end():]
    open(INDEX, "w", encoding="utf-8").write(h)


if __name__ == "__main__":
    main()
