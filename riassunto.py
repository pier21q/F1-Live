"""Il riepilogo di una stagione finita: campioni, momento in cui il titolo si è deciso, gare chiave, duelli tra
compagni, chi è andato meglio o peggio del pronostico, pronostici presi e mancati.

Le frasi sono composte dai numeri, senza commenti inventati: ogni affermazione si può ricontrollare nei dati.
"""
from collections import Counter

PUNTI_MAX = {"piloti": (25, 8), "squadre": (43, 15)}   # il massimo di una gara e di una sprint, per un pilota e una squadra


def deciso_al_round(prog, wk, chi, campione):
    """Il round dopo il quale nessuno poteva più raggiungere il campione, nemmeno vincendo tutto. Con zero punti in palio
    basta essere davanti."""
    serie = prog[chi]
    if campione not in serie or len(serie) < 2:
        return None
    gara, sprint = PUNTI_MAX[chi]
    for i, rd in enumerate(prog["round"]):
        resta = sum(gara + (sprint if w["sprint"] else 0) for w in wk if w["round"] > rd)
        secondo = max(v[i] for s, v in serie.items() if s != campione)
        if serie[campione][i] - secondo > resta or (not resta and serie[campione][i] >= secondo):
            return rd
    return None


def leader(prog):
    """Chi era in testa al mondiale dopo ogni round: [(sigla, round da, round a)]."""
    out = []
    for i, rd in enumerate(prog["round"]):
        top = max(v[i] for v in prog["piloti"].values())
        primi = [s for s, v in prog["piloti"].items() if v[i] == top]
        s = out[-1][0] if out and out[-1][0] in primi else sorted(primi)[0]
        if out and out[-1][0] == s:
            out[-1][2] = rd
        else:
            out.append([s, rd, rd])
    return out


def _probabilita(voci):
    """(round, evento) -> (probabilità data al vincitore, favorito, probabilità del favorito, voce)."""
    out = {}
    for v in voci:
        if not v.get("ordine") or v["ordine"][0] in (v.get("fuori") or []):
            continue
        fav = max(v["prev"], key=lambda s: v["prev"][s][0])
        out[(v["round"], v["evento"])] = (v["prev"].get(v["ordine"][0], [0])[0], fav, v["prev"][fav][0], v)
    return out


def gare_chiave(prog, gare, prob, campione, secondo, deciso, comando):
    """Le gare da ricordare, ognuna con i motivi. Una gara può averne più di uno."""
    motivi = {}

    def segna(rd, tipo, **dati):
        motivi.setdefault(rd, []).append(dict(tipo=tipo, **dati))

    a, b = prog["piloti"].get(campione), prog["piloti"].get(secondo)
    if a and b:
        gap = [x - y for x, y in zip(a, b)]
        salto = [g - p for g, p in zip(gap, [0] + gap)]
        i = max(range(len(salto)), key=salto.__getitem__)
        if salto[i] > 0:
            segna(prog["round"][i], "svolta", punti=salto[i], prima=gap[i] - salto[i], dopo=gap[i])
        j = min(range(len(salto)), key=salto.__getitem__)
        if salto[j] < 0:
            segna(prog["round"][j], "colpo", punti=-salto[j], prima=gap[j] - salto[j], dopo=gap[j])
    if len(comando) > 1 and comando[-1][0] == campione:
        segna(comando[-1][1], "comando", prima=comando[-2][0])
    if deciso:
        segna(deciso, "titolo")
    corse = [(p, rd) for (rd, ev), (p, _, _, _) in prob.items() if ev == "Race"]
    if corse:
        p, rd = min(corse)
        segna(rd, "sorpresa", probabilita=round(p, 3))
    partenze = [(g["righe"][0]["griglia"], rd) for rd, g in gare.items() if g["righe"] and g["righe"][0].get("griglia")]
    if partenze and max(partenze)[0] >= 4:
        segna(max(partenze)[1], "rimonta", griglia=max(partenze)[0])
    vicini = [(g["righe"][1]["distacco"], rd) for rd, g in gare.items()
              if len(g["righe"]) > 1 and isinstance(g["righe"][1].get("distacco"), (int, float))]
    if vicini:
        segna(min(vicini)[1], "fotofinish", distacco=min(vicini)[0])
    return [{"round": rd, "vince": gare[rd]["righe"][0]["sigla"], "motivi": m} for rd, m in sorted(motivi.items()) if rd in gare]


def duelli(tutte, piloti):
    """I due piloti di ogni squadra a confronto: chi è stato davanti in qualifica e in gara (solo quando hanno finito
    entrambi) e chi ha fatto più punti."""
    per_sq = {}
    for p in piloti:
        if p.get("squadra") and p.get("gare"):
            per_sq.setdefault(p["squadra"], []).append(p)
    out = []
    for sq, ps in per_sq.items():
        ps = sorted(ps, key=lambda p: -p["gare"])[:2]
        if len(ps) < 2:
            continue
        a, b = sorted((p["sigla"] for p in ps), key=lambda s: -next(p["punti"] or 0 for p in ps if p["sigla"] == s))
        punti = {p["sigla"]: p["punti"] or 0 for p in ps}
        q, g = [0, 0], [0, 0]
        for t in tutte:
            pq = {r["sigla"]: r["pos"] for r in (t.get("qualifica") or {}).get("righe", []) if r.get("pos")}
            pg = {r["sigla"]: r["pos"] for r in (t.get("gara") or {}).get("righe", []) if r["arrivato"] and r.get("pos")}
            for pos, conto in ((pq, q), (pg, g)):
                if a in pos and b in pos:
                    conto[0 if pos[a] < pos[b] else 1] += 1
        out.append({"squadra": sq, "a": a, "b": b, "punti": [punti[a], punti[b]], "qualifica": q, "gara": g})
    return sorted(out, key=lambda d: -sum(d["punti"]))


def sorprese(voci, minimo=8):
    """Di quante posizioni, in media, ogni pilota è arrivato davanti (+) o dietro (−) a dove lo metteva il pronostico."""
    per = {}
    for v in voci:
        for i, s in enumerate(v.get("ordine") or []):
            if s in v["prev"]:
                per.setdefault(s, []).append(v["prev"][s][3] - (i + 1))
    medie = sorted(((round(sum(x) / len(x), 2), s, len(x)) for s, x in per.items() if len(x) >= minimo), reverse=True)
    return {"meglio": [[s, m, n] for m, s, n in medie[:4] if m > 0], "peggio": [[s, m, n] for m, s, n in medie[::-1][:4] if m < 0]}


def pronostici(prob):
    """I pronostici più riusciti e quelli più sbagliati."""
    voce = lambda k, x: {"round": k[0], "evento": k[1], "gp": x[3]["gp"], "favorito": x[1], "p_favorito": x[2],
                         "vince": x[3]["ordine"][0], "p_vince": x[0], "ricostruita": bool(x[3].get("ricostruita"))}
    presi = sorted((x[0], k) for k, x in prob.items() if x[1] == x[3]["ordine"][0])
    persi = sorted((x[0], k) for k, x in prob.items() if x[1] != x[3]["ordine"][0])
    return {"presi": [voce(k, prob[k]) for _, k in presi[::-1][:3]], "mancati": [voce(k, prob[k]) for _, k in persi[:3]]}


def stagione(st, wk, tutte, stat, titolo, voci, prog):
    if not titolo or not prog["round"]:
        return None
    gare = {a["round"]: a["gara"] for a in tutte if a.get("gara")}
    classifica = [p["sigla"] for p in sorted(titolo["piloti"], key=lambda x: -x["punti"])]
    campione = titolo.get("campione") or classifica[0]
    secondo = next(s for s in classifica if s != campione)
    cs = titolo.get("campione_costruttori") or titolo["costruttori"][0]["squadra"]
    prob = _probabilita(voci)
    deciso = deciso_al_round(prog, wk, "piloti", campione)
    vincitori = Counter(g["righe"][0]["sigla"] for g in gare.values())
    neutr = Counter(n["tipo"] for g in gare.values() for n in g["neutralizzazioni"])
    nomi = {w["round"]: w["nome"] for w in wk}
    return {
        "campione": campione, "secondo": secondo, "campione_costruttori": cs,
        "deciso": deciso, "deciso_costruttori": deciso_al_round(prog, wk, "squadre", cs),
        "leader": leader(prog), "nomi": nomi,
        "gare": gare_chiave(prog, gare, prob, campione, secondo, deciso, leader(prog)),
        "duelli": duelli(tutte, stat["piloti"]), "sorprese": sorprese(voci), "pronostici": pronostici(prob),
        "vincitori": vincitori.most_common(),
        "numeri": {"gare": len(gare), "sorpassi": sum(g["sorpassi_totali"] for g in gare.values()),
                   "ritiri": sum(1 for g in gare.values() for r in g["righe"] if not r["arrivato"]),
                   "sc": neutr.get("SC", 0), "vsc": neutr.get("VSC", 0), "rosse": neutr.get("Rossa", 0),
                   "bagnate": sum(1 for g in gare.values() if (g.get("meteo") or {}).get("pioggia"))},
    }
