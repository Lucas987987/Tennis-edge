# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-01T17:30:16` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4027 | 432285 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 3956 | 1056505 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 333 | 181847 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 128 | 63453 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 42 | 7522 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3673 | 622241 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 829 | 134608 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 788 | 408497 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 3266 | 23326228 | ✅ OK |


**Closings exploitables** : 96 % sur 3 jours (fenêtre t3 : 82 %, n=159) — référence 30 jours 92 % (t3 83 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 114 fichiers, 965.5 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 7.6 % d'écarts > 3 % (214/2833), seuil 30.0 %
**CLV décomposé** : prime +2.17 % · dérive +2.42 % · part de la sélection 43.0 % (n=3170)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 25.6h)
✅ **Taille du dépôt** : 0.69 Go (marge 3.31 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
